import os
import tomllib
from pathlib import Path
from typing import ClassVar, Final, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

CONFIG_ENV: Final = "GRID_ENSEMBLE_LLM_CONFIG"


class LLMConfigError(ValueError):
    """The inference client configuration could not be loaded."""


class LLMConfig(BaseModel):
    """Inference settings. `auth_env` holds an environment variable name, not its value."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, strict=True, extra="forbid", hide_input_in_errors=True)

    base_url: str
    model: str = Field(min_length=1)
    auth_env: str = Field(default="", pattern=r"^(?:[A-Za-z_][A-Za-z0-9_]*)?$")
    timeout_s: float = Field(default=5.0, gt=0, allow_inf_nan=False)

    @field_validator("base_url")
    @classmethod
    def check_base_url(cls, value: str) -> str:
        parts = urlsplit(value)
        if (parts.scheme not in {"http", "https"} or not parts.hostname
                or parts.username is not None or parts.query or parts.fragment):
            raise LLMConfigError("base_url must be an HTTP(S) base without credentials, query or fragment")
        _ = parts.port
        return value

    @classmethod
    def load(cls, path: str | Path | None = None) -> Self:
        """Load TOML from an explicit path or the path in GRID_ENSEMBLE_LLM_CONFIG."""
        source = path if path is not None else os.getenv(CONFIG_ENV)
        if not source:
            raise LLMConfigError(f"set {CONFIG_ENV} or pass an explicit TOML path")
        try:
            with Path(source).open("rb") as stream:
                return cls.model_validate(tomllib.load(stream))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            raise LLMConfigError("could not read LLM configuration TOML") from None
