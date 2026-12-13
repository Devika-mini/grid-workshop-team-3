"""The client will not send a token over plain HTTP to a remote host."""

import pytest

from grid_ensemble.observability.client import CollectorError, post_announcement


def test_refuses_remote_plain_http(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COLLECTOR_TOKEN", "secret-token")
    monkeypatch.delenv("COLLECTOR_ALLOW_INSECURE", raising=False)
    with pytest.raises(CollectorError, match="plain HTTP"):
        post_announcement("hello", url="http://192.0.2.10:8000")


def test_allows_loopback_plain_http(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COLLECTOR_TOKEN", "secret-token")
    with pytest.raises(CollectorError) as caught:
        post_announcement("hello", url="http://127.0.0.1:9")
    assert "plain HTTP" not in str(caught.value)


def test_allows_remote_plain_http_with_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COLLECTOR_TOKEN", "secret-token")
    monkeypatch.setenv("COLLECTOR_ALLOW_INSECURE", "1")
    with pytest.raises(CollectorError) as caught:
        post_announcement("hello", url="http://192.0.2.10:9")
    assert "plain HTTP" not in str(caught.value)
