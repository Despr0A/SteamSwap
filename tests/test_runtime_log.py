import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from app.runtime_log import append_runtime_log, cleanup_runtime_logs


def test_state_log_persists_the_redacted_entry(monkeypatch):
    from app.state import State

    persisted = []
    monkeypatch.setattr("app.state.append_runtime_log", persisted.append)
    state = State()

    state.log(
        "sessionid=secret-value",
        diagnostic={"token": "secret-token", "stage": "candidate"},
    )

    entry = state.get_log()[0]
    assert persisted == [entry]
    assert "secret-value" not in json.dumps(entry)
    assert "secret-token" not in json.dumps(entry)


def test_state_log_survives_persistence_failure(monkeypatch):
    from app.state import State

    def fail_to_persist(_entry):
        raise OSError("log directory unavailable")

    monkeypatch.setattr("app.state.append_runtime_log", fail_to_persist)
    state = State()

    state.log("still available")

    assert state.get_log()[0]["msg"] == "still available"


def test_append_runtime_log_writes_daily_jsonl(tmp_path):
    now = datetime(2026, 11, 30, 2, 3, tzinfo=timezone.utc).timestamp()

    path = append_runtime_log(
        {"id": 1, "msg": "candidate rejected", "diagnostic": {"token": "redacted"}},
        log_dir=tmp_path,
        now=now,
    )

    assert path == tmp_path / "runtime_20261130.jsonl"
    assert [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] == [
        {"id": 1, "msg": "candidate rejected", "diagnostic": {"token": "redacted"}}
    ]


def test_append_runtime_log_isolates_unserializable_entries(tmp_path):
    assert append_runtime_log(
        {"id": 1, "value": object()},
        log_dir=tmp_path,
        now=1_800_000_000,
    ) is None
    assert list(tmp_path.glob("runtime_*.jsonl")) == []


def test_append_runtime_log_keeps_concurrent_lines_complete(tmp_path):
    now = datetime(2026, 11, 30, tzinfo=timezone.utc).timestamp()

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(
            pool.map(
                lambda index: append_runtime_log(
                    {"id": index, "message": "complete"},
                    log_dir=tmp_path,
                    now=now,
                ),
                range(40),
            )
        )

    lines = (tmp_path / "runtime_20261130.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 40
    assert {json.loads(line)["id"] for line in lines} == set(range(40))


def test_cleanup_runtime_logs_removes_only_expired_runtime_files(tmp_path):
    now = datetime(2026, 11, 30, tzinfo=timezone.utc).timestamp()
    expired = tmp_path / "runtime_20261122.jsonl"
    recent = tmp_path / "runtime_20261129.jsonl"
    boundary = tmp_path / "runtime_20261123.jsonl"
    manual = tmp_path / "debug_20261101.txt"
    for path in (expired, recent, boundary, manual):
        path.write_text("{}\n", encoding="utf-8")
    os.utime(expired, (now - 8 * 86400, now - 8 * 86400))
    os.utime(recent, (now - 1 * 86400, now - 1 * 86400))
    os.utime(boundary, (now - 7 * 86400, now - 7 * 86400))
    os.utime(manual, (now - 30 * 86400, now - 30 * 86400))

    removed = cleanup_runtime_logs(log_dir=tmp_path, retention_days=7, now=now)

    assert removed == 1
    assert not expired.exists()
    assert recent.exists()
    assert boundary.exists()
    assert manual.exists()


def test_runtime_log_maintenance_worker_uses_configured_retention(monkeypatch):
    from app.services import workers

    cleaned = []
    monkeypatch.setattr(
        workers,
        "load_app_config_validated",
        lambda: {"system": {"runtime_log_retention_days": 3}},
    )
    monkeypatch.setattr(
        workers,
        "cleanup_runtime_logs",
        lambda **kwargs: cleaned.append(kwargs),
    )

    class StopWorker(Exception):
        pass

    def stop_after_first_sleep(_seconds):
        raise StopWorker

    monkeypatch.setattr(workers.time, "sleep", stop_after_first_sleep)
    try:
        workers.runtime_log_maintenance_worker()
    except StopWorker:
        pass

    assert cleaned == [{"retention_days": 3}]
