import json
import os
import re
from http.client import HTTPException, HTTPResponse
from typing import ClassVar, Final
from urllib.error import URLError
from urllib.request import HTTPErrorProcessor, OpenerDirector, ProxyHandler, Request, build_opener

from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError

from grid_ensemble.llm.config import LLMConfig

_FENCE: Final = re.compile(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n[ \t]*```", re.IGNORECASE | re.DOTALL)
_INSTRUCTION: Final = 'Choose one allowed option. Return only JSON with string keys "choice" and "reason"; keep the reason short.'


class LLMError(RuntimeError):
    """An inference request failed."""


class LLMTimeout(LLMError):
    """The inference request timed out."""


class LLMMalformed(LLMError):
    """The reply did not contain an allowed choice and a text reason."""

    def __init__(self, message: str, *, tokens: int | None = None) -> None:
        super().__init__(message)
        self.tokens: int | None = tokens


class _Answer(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, strict=True)

    choice: str
    reason: str


class LLMDecision(_Answer):
    tokens: int | None = None


class _Message(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, strict=True)
    content: str


class _Choice(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, strict=True)
    message: _Message


class _Envelope(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, strict=True)
    choices: JsonValue = None
    usage: JsonValue = None


class _NoRedirect(HTTPErrorProcessor):
    """Return every HTTP status directly so a POST is never redirected with credentials."""

    def http_response(self, request: Request, response: HTTPResponse) -> HTTPResponse:
        return response

    https_response = http_response


class LLMClient:
    def __init__(self, config: LLMConfig) -> None:
        self._config: LLMConfig = config
        self._opener: OpenerDirector = build_opener(ProxyHandler({}), _NoRedirect())

    def decide(self, prompt: str, options: list[str]) -> LLMDecision:
        """Ask once for a decision, then parse and check it against `options`."""
        body = json.dumps({
            "model": self._config.model,
            "messages": [
                {"role": "system", "content": f"{_INSTRUCTION}\nAllowed options: {json.dumps(options)}"},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0,
        }).encode()
        request = Request(
            f"{self._config.base_url.rstrip('/')}/chat/completions",
            data=body, headers={"Content-Type": "application/json"}, method="POST",
        )
        key = os.getenv(self._config.auth_env)
        if key is not None:
            request.add_unredirected_header("Authorization", f"Bearer {key}")
        try:
            with self._opener.open(request, timeout=self._config.timeout_s) as response:
                if not isinstance(response, HTTPResponse):
                    raise LLMError("inference request did not return an HTTP response")
                if not 200 <= response.status < 300:
                    raise LLMError(f"inference request returned HTTP {response.status}")
                raw: bytes = response.read()
        except TimeoutError:
            raise LLMTimeout("inference request timed out") from None
        except URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise LLMTimeout("inference request timed out") from None
            raise LLMError("inference connection failed") from None
        except (OSError, HTTPException, ValueError):
            raise LLMError("inference request failed") from None

        try:
            envelope = _Envelope.model_validate_json(raw)
        except ValidationError:
            raise LLMMalformed("invalid completion envelope") from None
        tokens: int | None = None
        if isinstance(envelope.usage, dict):
            reported = envelope.usage.get("total_tokens")
            if type(reported) is int and reported >= 0:
                tokens = reported
        try:
            if not isinstance(envelope.choices, list) or not envelope.choices:
                raise LLMMalformed("missing completion choice", tokens=tokens)
            content = _Choice.model_validate(envelope.choices[0]).message.content.strip()
            fenced = _FENCE.fullmatch(content)
            answer = _Answer.model_validate_json(fenced[1] if fenced else content)
        except ValidationError:
            raise LLMMalformed("invalid completion choice or reason", tokens=tokens) from None
        if answer.choice not in options:
            raise LLMMalformed("choice was not among the options", tokens=tokens)
        return LLMDecision(choice=answer.choice, reason=answer.reason, tokens=tokens)
