import copy
from typing import Any, Optional
DEFAULTS = {
    "iflow": {
        "page_num": 1,
        "page_size": 200,
        "platforms": "buff",
        "sort_by": "sell",
        "min_price": 2.0,
        "max_price": 5000.0,
        "min_volume": 200,
        "type": "swap",
        "want_to_get": "STEAM_BALANCE",
        "sale_plan": "STEAM_SELL_PRICE",
        "fetch_timeout": 15,
    },
    "buff": {
        "pay_method": "alipay",
        "game": "csgo",
        "price_tolerance": 0.5,
        # Optional ancillary POSTs add traffic and can themselves have an
        # unknown result. Keep seller reminders manual unless explicitly opted
        # in by an advanced user.
        "auto_ask_seller_to_send": False,
    },
    "stability": {
        "days": 30,
        "cv_threshold": 0.05,
        "r2_threshold": 0.6,
        "min_daily_trades": 5,
        "price_percentile_ceil": 0.8,
        "r2_rising_threshold": 0.8,
        "slope_pct_ceil": 0.01,
        "ma_deviation_ceil": 1.1,
        "last_price_ma30_ceil": 1.05,
        "slope_stable_floor": -0.005,
        "price_percentile_ceil_rising": 0.5,
        "use_vwap": True,
        "request_interval_seconds": 2.5,
        "request_failure_delay_seconds": 5,
    },
    "pipeline": {
        "target_balance": 100,
        "max_discount": 0.9,
        # Sell-snapshot freshness is reported for inspection only.
        # The history cache independently controls refreshes before checks.
        "steam_reference_price_ttl_seconds": 300,
        "huge_profit_offset": 0.05,
        "iflow_top_n": 50,
        "exclude_keywords": ["印花"],
        "sell_price_ratio": 1.0,
        "verbose_debug": False,
        "sell_price_offset": 0,
        "sell_price_wall_volume": 20,
        "sell_price_max_ignore_volume": 4,
        # A newly observed Steam reference price must be confirmed by a
        # subsequent nearby observation before the item can be purchased.
        "reference_price_guard_enabled": True,
        "reference_price_max_change_ratio": 0.15,
        "reference_price_required_observations": 2,
        # Fetch and persist reference prices without ever creating a BUFF
        # order. This is useful for warming the first-observation guard.
        "reference_price_observation_only": False,
        "retry_interval_seconds": 300,
        "buff_retry_delay_seconds": 5,
        # 单品采购数量限制：只限制单个饰品本轮采购量，不代表账户库存总量。
        "safe_purchase_hard_qty_cap": 50,
        "safe_purchase_liquidity_ratio": 0.05,
        "safe_purchase_low_price_threshold": 5.0,
        "safe_purchase_low_price_penalty": 0.5,
        "safe_purchase_low_price_hard_cap": 30,
        # Historical purchase rows temporarily reduce the same-item cap.
        # They expire automatically because sale status is not maintained here.
        "held_same_item_ttl_days": 7,
        "sell_pressure_orders_n": 5,
        "sell_pressure_threshold": 2.0,
        "receive_poll_interval_seconds": 30,
        "start_time_limit_enabled": False,
        "start_time_hour": 8,
        "end_time_hour": 22,
    },
    "notify": {
        "pushplus_token": "",
        "windows_toast_enabled": True,
        "email_user": "",
        "email_pass": "",
        "imap_server": "imap.qq.com",
        "target_sender": "",
        "subject_success": "已确认成功付款",
        "subject_fail": "已确认付款失败",
        "allowed_sender": "",
        "email_timeout_seconds": 300,
    },
    "steam_guard": {
        "shared_secret": "",
    },
    "system": {
        "exchange_rate_refresh_hours": 24,
        "buff_session_keepalive_enabled": False,
        "session_keepalive_hours": 4.0,
        # The web UI records the browser clock zone here.  Keeping both an
        # IANA name and an offset lets containers/Windows hosts without a
        # matching zone database still evaluate schedule windows correctly.
        "timezone": "Asia/Shanghai",
        "timezone_offset_minutes": 480,
        "ui_scale": "0.7",
        "runtime_log_retention_days": 7,
    },
    "proxy_pool": {
        "enabled": False,
        "strategy": 3,
        "test_url": "https://ipv4.webshare.io/",
        "timeout_seconds": 10,
        "webshare_api_key": "",
        "proxies": [],
    },
    "strategies": {
        "active_buy_strategy_id": "system.buy.default",
    },
}
def merge(default: dict, overrides: dict) -> dict:
    out = copy.deepcopy(default)
    for k, v in overrides.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _coerce_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"1", "true", "yes", "y", "on"}:
            return True
        if text in {"0", "false", "no", "n", "off"}:
            return False
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    return default
def _validate_ranges(cfg: dict) -> dict:
    # 简单校验一下，防止用户乱填配置搞崩程序
    import warnings
    pipe = cfg.get("pipeline") or {}
    stab = cfg.get("stability") or {}
    buff = cfg.get("buff") or {}
    system = cfg.get("system") or {}

    if isinstance(pipe.get("max_discount"), (int, float)):
        v = pipe["max_discount"]
        if not (0 < v <= 1):
            warnings.warn(f"[config] pipeline.max_discount={v} 超出范围(0,1]，已修正为 {min(max(v, 0.001), 1.0):.4g}")
            pipe["max_discount"] = min(max(v, 0.001), 1.0)

    if isinstance(stab.get("cv_threshold"), (int, float)):
        v = stab["cv_threshold"]
        if not (0 < v < 1):
            warnings.warn(f"[config] stability.cv_threshold={v} 超出范围(0,1)，已修正")
            stab["cv_threshold"] = max(0.001, min(v, 0.999))

    if isinstance(stab.get("r2_threshold"), (int, float)):
        v = stab["r2_threshold"]
        if not (0 < v < 1):
            warnings.warn(f"[config] stability.r2_threshold={v} 超出范围(0,1)，已修正")
            stab["r2_threshold"] = max(0.001, min(v, 0.999))

    if isinstance(stab.get("price_percentile_ceil"), (int, float)):
        v = stab["price_percentile_ceil"]
        if not (0 < v <= 1):
            warnings.warn(f"[config] stability.price_percentile_ceil={v} 超出范围(0,1]，已修正")
            stab["price_percentile_ceil"] = max(0.001, min(v, 1.0))

    # price_percentile_ceil_rising 同上
    if isinstance(stab.get("price_percentile_ceil_rising"), (int, float)):
        v = stab["price_percentile_ceil_rising"]
        if not (0 < v <= 1):
            stab["price_percentile_ceil_rising"] = max(0.001, min(v, 1.0))

    if isinstance(buff.get("price_tolerance"), (int, float)):
        v = buff["price_tolerance"]
        if v < 0:
            warnings.warn(f"[config] buff.price_tolerance={v} 不能为负数，已修正为0")
            buff["price_tolerance"] = 0.0

    if isinstance(pipe.get("reference_price_max_change_ratio"), (int, float)):
        v = float(pipe["reference_price_max_change_ratio"])
        if not 0 <= v <= 1:
            warnings.warn(
                f"[config] pipeline.reference_price_max_change_ratio={v} 超出范围[0,1]，已修正"
            )
            pipe["reference_price_max_change_ratio"] = max(0.0, min(v, 1.0))
    if isinstance(pipe.get("reference_price_required_observations"), (int, float)):
        v = int(pipe["reference_price_required_observations"])
        if v < 2:
            warnings.warn(
                "[config] pipeline.reference_price_required_observations 不能小于2，已修正为2"
            )
            pipe["reference_price_required_observations"] = 2

    if isinstance(pipe.get("steam_reference_price_ttl_seconds"), (int, float)):
        v = float(pipe["steam_reference_price_ttl_seconds"])
        if not 1 <= v <= 7 * 24 * 60 * 60:
            warnings.warn(
                f"[config] pipeline.steam_reference_price_ttl_seconds={v} 超出范围[1,604800]，已修正"
            )
            pipe["steam_reference_price_ttl_seconds"] = max(1.0, min(v, 7 * 24 * 60 * 60))

    timezone_name = system.get("timezone")
    system["timezone"] = (
        timezone_name.strip()[:128]
        if isinstance(timezone_name, str)
        else ""
    )
    offset = system.get("timezone_offset_minutes")
    if isinstance(offset, bool):
        offset = None
    if offset is not None:
        try:
            parsed_offset = float(offset)
            if not parsed_offset.is_integer() or not -840 <= parsed_offset <= 840:
                raise ValueError("timezone offset out of range")
            system["timezone_offset_minutes"] = int(parsed_offset)
        except (TypeError, ValueError, OverflowError):
            system["timezone_offset_minutes"] = None

    retention = system.get("runtime_log_retention_days", 7)
    try:
        if isinstance(retention, bool):
            raise ValueError("boolean retention")
        parsed_retention = int(float(retention))
        if float(retention) != parsed_retention:
            warnings.warn(
                "[config] system.runtime_log_retention_days 必须为整数，已截取小数部分"
            )
        if parsed_retention < 0:
            warnings.warn(
                "[config] system.runtime_log_retention_days 不能为负数，已修正为0"
            )
            parsed_retention = 0
        system["runtime_log_retention_days"] = parsed_retention
    except (TypeError, ValueError, OverflowError):
        system["runtime_log_retention_days"] = 7

    return cfg


def get_app_config(loaded: dict) -> dict:
    return _validate_ranges(merge(DEFAULTS, loaded.get("app", {})))
def validate_and_fill(data: dict, defaults: Optional[dict] = None) -> dict:
    if defaults is None:
        defaults = DEFAULTS
    out = {}
    for k, default in defaults.items():
        if k not in data:
            out[k] = dict(default) if isinstance(default, dict) else default
        elif isinstance(default, dict) and isinstance(data[k], dict):
            out[k] = validate_and_fill(merge(default, data[k]), default)
        else:
            val = data[k]
            if isinstance(default, bool):
                if not isinstance(val, bool):
                    val = _coerce_bool(val, default)
            elif isinstance(default, int):
                if isinstance(val, bool):
                    val = default
                elif not isinstance(val, int):
                    try:
                        val = int(float(val))
                    except (ValueError, TypeError, OverflowError):
                        val = default
            elif isinstance(default, float):
                if isinstance(val, bool):
                    val = default
                elif not isinstance(val, float):
                    try:
                        val = float(val)
                    except (ValueError, TypeError, OverflowError):
                        val = default
            elif isinstance(default, str) and not isinstance(val, str):
                val = default
            elif isinstance(default, list) and not isinstance(val, list):
                val = default
            out[k] = val
    return out
