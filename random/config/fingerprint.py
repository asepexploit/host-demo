import json
import os

from utils.paths import CONFIG_DIR

with open(os.path.join(CONFIG_DIR, "fingerprint.json"), encoding="utf-8") as f:
    _DATA = json.load(f)

_PROFILE = _DATA["profiles"][_DATA["active_profile"]]
_STEALTH = _DATA["stealth"]


class Fingerprint:
    VIEWPORT: dict = _PROFILE["viewport"]
    SCREEN: dict = _PROFILE["screen"]
    DEVICE_SCALE_FACTOR: float = _PROFILE["device_scale_factor"]
    LOCALE: str = _PROFILE["locale"]
    TIMEZONE: str = _PROFILE["timezone"]
    COLOR_SCHEME: str = _PROFILE.get("color_scheme", "light")
    LAUNCH_ARGS: list[str] = _PROFILE["args"]

    STEALTH_EVASIONS: dict = _STEALTH["evasions"]
    STEALTH_OVERRIDES: dict = {
        k: v for k, v in _STEALTH["overrides"].items()
        if not k.startswith("_") and v is not None
    }
