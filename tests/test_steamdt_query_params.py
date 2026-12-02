from steamdt import fetcher
from app.services.iflow_client import IflowClient


def test_iflow_client_preserves_decimal_steamdt_price_bounds(monkeypatch):
    captured = {}

    def fake_fetch(params, **kwargs):
        captured["params"] = params
        return []

    monkeypatch.setattr(fetcher, "fetch_steamdt_data", fake_fetch)

    IflowClient().fetch({"min_price": 0.5, "max_price": 2.5})

    params = captured["params"]
    assert params.min_sell_price == "0.5"
    assert params.max_sell_price == 2.5
    assert params.to_payload()["minSellPrice"] == "0.5"
    assert params.to_payload()["maxSellPrice"] == 2.5
