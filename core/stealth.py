from functools import lru_cache

from playwright_stealth import Stealth

from config import Fingerprint
from utils import setup_logger

log = setup_logger()


@lru_cache(maxsize=1)
def build_stealth() -> Stealth:
    kwargs = {}
    kwargs.update(Fingerprint.STEALTH_EVASIONS)
    kwargs.update(Fingerprint.STEALTH_OVERRIDES)

    stealth = Stealth(**kwargs)

    enabled = [k for k, v in Fingerprint.STEALTH_EVASIONS.items() if v]
    overrides = list(Fingerprint.STEALTH_OVERRIDES.keys())
    log.info("Stealth: %d evasion aktif, %d override", len(enabled), len(overrides))

    return stealth
