"""Tests des logs structurés et de l'identifiant de requête."""

import json
import logging

from app.core.logging import (
    JsonFormatter,
    RequestIdFilter,
    configure_logging,
    new_request_id,
    request_id_ctx,
)


def test_response_carries_generated_request_id(client):
    res = client.get("/")
    rid = res.headers["X-Request-ID"]
    assert len(rid) == 32


def test_client_request_id_is_reused_when_valid(client):
    res = client.get("/", headers={"X-Request-ID": "demo-123"})
    assert res.headers["X-Request-ID"] == "demo-123"


def test_malicious_request_id_is_replaced():
    assert new_request_id('x"\n{"level": "CRITICAL"}') != 'x"\n{"level": "CRITICAL"}'
    assert new_request_id("a" * 65) != "a" * 65


def test_access_log_has_structured_fields(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.access"):
        client.get("/", headers={"X-Request-ID": "trace-42"})
    record = next(r for r in caplog.records if r.name == "app.access")
    assert record.status == 200
    assert record.path == "/"
    assert record.duration_ms >= 0


def test_errors_are_logged_as_warning(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.access"):
        client.get("/projects")  # 401 sans token
    record = next(r for r in caplog.records if r.name == "app.access")
    assert record.levelno == logging.WARNING


def test_json_formatter_outputs_one_json_object():
    token = request_id_ctx.set("rid-1")
    record = logging.makeLogRecord(
        {"name": "app.test", "levelname": "INFO", "msg": "hello %s", "args": ("é",)}
    )
    record.path = "/projects"
    RequestIdFilter().filter(record)
    request_id_ctx.reset(token)

    line = JsonFormatter().format(record)
    data = json.loads(line)
    assert "\n" not in line
    assert data["message"] == "hello é"
    assert data["request_id"] == "rid-1"
    assert data["path"] == "/projects"


def test_configure_logging_text_mode():
    configure_logging("DEBUG", "text")
    root = logging.getLogger()
    assert root.level == logging.DEBUG
    assert not isinstance(root.handlers[0].formatter, JsonFormatter)
    configure_logging("INFO", "json")
    assert isinstance(logging.getLogger().handlers[0].formatter, JsonFormatter)
