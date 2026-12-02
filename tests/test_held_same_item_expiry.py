from app.pipeline_steps import _count_active_same_item_holdings


def test_same_item_guard_ignores_purchases_older_than_ttl():
    now = 2_000_000_000.0
    purchases = [
        {"name": "Item", "at": now - 2 * 24 * 60 * 60},
        {"name": "Item", "at": now - 8 * 24 * 60 * 60},
        {"name": "Other", "at": now - 2 * 24 * 60 * 60},
        {"name": "Item", "at": now - 2 * 24 * 60 * 60, "sale_price": 1.0},
    ]

    assert _count_active_same_item_holdings(
        purchases,
        "Item",
        ttl_days=7,
        now=now,
    ) == 1


def test_same_item_guard_does_not_keep_undated_rows_forever():
    assert _count_active_same_item_holdings(
        [{"name": "Item"}],
        "Item",
        ttl_days=7,
        now=2_000_000_000.0,
    ) == 0
