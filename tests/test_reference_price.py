def test_reference_price_first_observation_is_rejected(tmp_path, monkeypatch):
    from app import reference_price

    monkeypatch.setattr(reference_price, "_DB_PATH", tmp_path / "reference.db")

    result = reference_price.observe_reference_price(
        "AK-47 | Redline", 100, now=1_000
    )

    assert result["first_seen"] is True
    assert result["stable"] is False
    assert result["stable_observations"] == 1


def test_reference_price_nearby_observation_is_allowed(tmp_path, monkeypatch):
    from app import reference_price

    monkeypatch.setattr(reference_price, "_DB_PATH", tmp_path / "reference.db")

    reference_price.observe_reference_price("AK-47 | Redline", 100, now=1_000)
    result = reference_price.observe_reference_price("AK-47 | Redline", 110, now=2_000)

    assert result["stable"] is True
    assert result["stable_observations"] == 2
    assert result["change_ratio"] == 0.1


def test_reference_price_jump_resets_stability_count(tmp_path, monkeypatch):
    from app import reference_price

    monkeypatch.setattr(reference_price, "_DB_PATH", tmp_path / "reference.db")

    reference_price.observe_reference_price("AK-47 | Redline", 100, now=1_000)
    reference_price.observe_reference_price("AK-47 | Redline", 110, now=2_000)
    result = reference_price.observe_reference_price("AK-47 | Redline", 150, now=3_000)

    assert result["stable"] is False
    assert result["stable_observations"] == 1
    assert result["reason"] == "参考价变动过大，重新观望"


def test_reference_price_app_ids_are_isolated(tmp_path, monkeypatch):
    from app import reference_price

    monkeypatch.setattr(reference_price, "_DB_PATH", tmp_path / "reference.db")

    reference_price.observe_reference_price("Same Name", 100, app_id=730, now=1_000)
    result = reference_price.observe_reference_price("Same Name", 100, app_id=570, now=2_000)

    assert result["first_seen"] is True
    assert result["stable"] is False


def test_fast_discount_rejection_breaks_only_that_items_reference_streak(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from app import pipeline_steps as steps, reference_price

    monkeypatch.setattr(reference_price, "_DB_PATH", tmp_path / "reference.db")
    for name in ("Item", "Other"):
        reference_price.observe_reference_price(name, 100)
    monkeypatch.setattr(steps, "set_status", lambda *a, **k: None)
    monkeypatch.setattr(steps, "jittered_sleep", lambda *a: None)
    monkeypatch.setattr(steps, "_fetch_steam_sell_data", lambda *a, **k: ({"smart_price": 150}, None))
    reports = []
    steps.pick_stable_item(
        [{"name": "Item", "goods_id": 1, "min_price": 120}], {"pipeline": {"max_discount": 0.7}},
        SimpleNamespace(), object(), lambda: False, item_report_fn=reports.append,
    )
    assert reports[0]["reason"] == "max_discount"
    assert reference_price.observe_reference_price("Item", 100)["stable"] is False
    assert reference_price.observe_reference_price("Other", 100)["stable"] is True
    assert reference_price.observe_reference_price("Item", 101)["stable"] is True
