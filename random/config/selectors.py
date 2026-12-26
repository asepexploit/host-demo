import json
import os

from utils.paths import CONFIG_DIR


def _load(name: str) -> dict:
    with open(os.path.join(CONFIG_DIR, name), encoding="utf-8") as f:
        return json.load(f)


_LOGIN = _load("login.json")
_DASHBOARD = _load("dashboard.json")


class Selectors:
    LOGIN = _LOGIN
    DASHBOARD = _DASHBOARD

    USERNAME_INPUT = ", ".join(LOGIN["username"])
    PASSWORD_INPUT = ", ".join(LOGIN["password"])
    LOGIN_BUTTON = ", ".join(LOGIN["submit"])
    DASHBOARD_STATS: list[str] = DASHBOARD["stats"]
    # Gabungan indicators + stats, dedup, urutan dipertahankan.
    DASHBOARD_INDICATORS: list[str] = list(dict.fromkeys(
        DASHBOARD["indicators"] + DASHBOARD["stats"]
    ))
    # List, BUKAN digabung jadi 1 string koma seperti USERNAME_INPUT/dst -
    # lihat core/pipeline.py::_login_error_visible() kenapa ini WAJIB dicek
    # satu-satu per selector, bukan .first dari gabungan semuanya.
    LOGIN_ERROR: list[str] = LOGIN["login_error"]
    TWO_FA_SELECTORS: list[str] = LOGIN["two_fa"]
    CLOUDFLARE_CHALLENGE_SELECTORS: list[str] = LOGIN["cloudflare_challenge"]
