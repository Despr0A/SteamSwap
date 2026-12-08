import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def test_task_queue_has_spare_capacity_for_startup_workers(monkeypatch):
    from app.services import task_queue

    monkeypatch.setattr(task_queue, "_queue", None)
    q = task_queue.get_task_queue()

    assert q._executor._max_workers >= 8


def test_region_sync_is_submitted_before_long_running_workers(monkeypatch):
    from app import api

    submitted = []
    cleaned = []

    class FakeQueue:
        def submit(self, fn, *args, name="", max_retries=0, retry_base_delay=0, **kwargs):
            submitted.append(name or fn.__name__)
            return name or fn.__name__

    monkeypatch.setattr(api, "_bg_started", False)
    monkeypatch.setattr(api, "get_task_queue", lambda: FakeQueue())
    monkeypatch.setattr(api, "cleanup_runtime_logs", lambda **kwargs: cleaned.append(kwargs))
    monkeypatch.setattr(
        api,
        "load_app_config_validated",
        lambda: {"system": {"runtime_log_retention_days": 7}},
    )

    api._start_background_workers()

    assert cleaned == [{"retention_days": 7}]
    assert submitted[0] == "sync_account_region"
    assert "session_keepalive_worker" in submitted
    assert "receive_worker" not in submitted
    assert "listing_check_worker" not in submitted
    assert "runtime_log_maintenance_worker" in submitted


def test_startup_cleanup_failure_does_not_block_worker_registration(monkeypatch):
    from app import api

    submitted = []

    class FakeQueue:
        def submit(self, fn, *args, name="", max_retries=0, retry_base_delay=0, **kwargs):
            submitted.append(name or fn.__name__)

    monkeypatch.setattr(api, "_bg_started", False)
    monkeypatch.setattr(api, "get_task_queue", lambda: FakeQueue())
    monkeypatch.setattr(api, "load_app_config_validated", lambda: {})

    def fail_cleanup(**kwargs):
        raise OSError("log directory unavailable")

    monkeypatch.setattr(api, "cleanup_runtime_logs", fail_cleanup)

    api._start_background_workers()

    assert "runtime_log_maintenance_worker" in submitted


def test_wait_for_server_ready_probes_localhost_for_wildcard_host(monkeypatch):
    from app import main

    calls = []

    class FakeThread:
        def is_alive(self):
            return True

    class FakeSocket:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

    def fake_create_connection(address, timeout=0):
        calls.append((address, timeout))
        return FakeSocket()

    monkeypatch.setattr(main.socket, "create_connection", fake_create_connection)

    assert main._wait_for_server_ready(FakeThread(), "0.0.0.0", 28472, timeout=0.1) is True
    assert calls[0][0] == ("127.0.0.1", 28472)


def test_wait_for_server_ready_stops_when_server_thread_exits(monkeypatch):
    from app import main

    class DeadThread:
        def is_alive(self):
            return False

    def fail_if_called(*args, **kwargs):
        raise AssertionError("should not probe a stopped server thread")

    monkeypatch.setattr(main.socket, "create_connection", fail_if_called)

    assert main._wait_for_server_ready(DeadThread(), "127.0.0.1", 28472, timeout=0.1) is False


def test_region_sync_worker_does_not_sleep_before_missing_account_skip(monkeypatch):
    from app.services import workers

    monkeypatch.setattr(workers, "get_current_account", lambda: None)
    monkeypatch.setattr(workers, "log", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        workers.time,
        "sleep",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("startup sync should not pre-sleep")),
    )

    workers.sync_account_region_worker()


def test_region_sync_worker_does_not_read_wallet_for_startup_profile_sync(monkeypatch):
    from app.services import workers
    from app.services import account_region, steam_wallet

    monkeypatch.setattr(
        workers,
        "get_current_account",
        lambda: {"id": "walletless", "steam_id": "1"},
    )
    monkeypatch.setattr(workers, "_sync_account_profile_and_region", lambda acc: None)
    monkeypatch.setattr(
        account_region,
        "get_account",
        lambda account_id: {"id": account_id, "currency_code": ""},
    )
    monkeypatch.setattr(
        account_region,
        "update_account",
        lambda account_id, **kwargs: {"id": account_id, **kwargs},
    )
    monkeypatch.setattr(
        steam_wallet,
        "get_wallet_balance",
        lambda cookies: (_ for _ in ()).throw(AssertionError("startup sync must not read Steam wallet")),
    )

    workers.sync_account_region_worker()
