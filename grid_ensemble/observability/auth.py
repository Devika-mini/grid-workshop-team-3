"""Bearer-token policy for the collector: per-team tokens plus one instructor token."""

from collections.abc import Mapping
from dataclasses import dataclass
from hmac import compare_digest
from http import HTTPStatus


def bearer(header: str | None) -> str | None:
    """The token of an `Authorization: Bearer <token>` header, or None."""
    if not header:
        return None
    scheme, _, token = header.partition(" ")
    stripped = token.strip()
    if scheme.lower() != "bearer" or not stripped:
        return None
    return stripped


def same_token(left: str, right: str) -> bool:
    """Constant-time comparison of two non-empty token strings."""
    return compare_digest(left, right)


@dataclass(frozen=True, slots=True)
class TokenPolicy:
    """Which token may act for which team; the instructor token may act for all."""

    teams: Mapping[str, str]
    instructor: str

    @classmethod
    def from_env(cls, team_tokens: str, instructor_token: str) -> "TokenPolicy":
        """Parse `team=token,team=token` and the instructor token from their environment values."""
        teams: dict[str, str] = {}
        for pair in team_tokens.split(","):
            team, separator, token = pair.partition("=")
            if separator and team.strip() and token.strip():
                teams[team.strip()] = token.strip()
        return cls(teams=teams, instructor=instructor_token.strip())

    def status(
        self, authorization: str | None, team: str | None, *, instructor_only: bool
    ) -> HTTPStatus | None:
        """None when the request is allowed, else the refusal status."""
        token = bearer(authorization)
        if token is None:
            return HTTPStatus.UNAUTHORIZED
        if self.instructor and same_token(token, self.instructor):
            return None
        owner = next(
            (name for name, value in self.teams.items() if same_token(token, value)), None
        )
        if owner is None:
            return HTTPStatus.UNAUTHORIZED
        if instructor_only or (team is not None and owner != team):
            return HTTPStatus.FORBIDDEN
        return None

    def team(self, authorization: str | None) -> str | None:
        """The team a valid non-instructor token acts for; `None` for the instructor."""
        token = bearer(authorization)
        if token is None or (self.instructor and same_token(token, self.instructor)):
            return None
        return next((name for name, value in self.teams.items() if same_token(token, value)), None)
