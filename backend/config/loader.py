"""Config loader — reads settings.yaml and validates required keys.

Usage:
    from config.loader import load_config
    cfg = load_config()          # loads from default path
    cfg = load_config("path/to/settings.yaml")
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

# Keys that MUST be present (dot-notation paths).
_REQUIRED_KEYS: list[str] = [
    "thresholds.fuel.warning",
    "thresholds.fuel.critical",
    "thresholds.fuel.hysteresis",
    "thresholds.battery_low.warning",
    "thresholds.battery_low.critical",
    "thresholds.battery_low.hysteresis",
    "thresholds.battery_high.warning",
    "thresholds.battery_high.critical",
    "thresholds.battery_high.hysteresis",
    "thresholds.engine_temp.warning",
    "thresholds.engine_temp.critical",
    "thresholds.engine_temp.hysteresis",
    "thresholds.overspeed.limit",
    "thresholds.overspeed.hysteresis",
    "calibration.fuel.code_min",
    "calibration.fuel.code_max",
    "calibration.fuel.v_min",
    "calibration.fuel.v_max",
    "calibration.battery.code_min",
    "calibration.battery.code_max",
    "calibration.battery.v_min",
    "calibration.battery.v_max",
    "timeouts.adc_freshness_ms",
    "timeouts.sim_freshness_ms",
    "timeouts.nav_freshness_ms",
    "timeouts.ws_stale_ms",
    "rates.adc_hz",
    "rates.sim_hz",
    "rates.freshness_hz",
    "rates.ws_publish_hz",
    "rates.ble_notify_hz",
    "rates.log_hz",
    "ble.device_name",
    "ble.base_uuid",
    "server.host",
    "server.port",
]

_DEFAULT_PATH = Path(__file__).parent / "settings.yaml"


def _get_nested(data: dict[str, Any], dotted_key: str) -> Any:
    """Traverse nested dict by dotted key; raise KeyError if any level missing."""
    parts = dotted_key.split(".")
    node: Any = data
    for part in parts:
        if not isinstance(node, dict) or part not in node:
            raise KeyError(dotted_key)
        node = node[part]
    return node


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load and validate settings.yaml.  Raises SystemExit on any error."""
    cfg_path = Path(path) if path else _DEFAULT_PATH

    if not cfg_path.exists():
        raise SystemExit(f"[config] settings.yaml not found at {cfg_path}")

    with open(cfg_path, encoding="utf-8") as fh:
        data: dict[str, Any] = yaml.safe_load(fh)

    missing: list[str] = []
    for key in _REQUIRED_KEYS:
        try:
            _get_nested(data, key)
        except KeyError:
            missing.append(key)

    if missing:
        raise SystemExit(
            "[config] Missing required keys in settings.yaml:\n  "
            + "\n  ".join(missing)
        )

    return data


if __name__ == "__main__":
    cfg = load_config()
    import pprint
    print("[config] Loaded OK:")
    pprint.pprint(cfg)
