import asyncio
import os

from config import Account
from config.accounts import _normalize_url
from utils import setup_logger
from utils.paths import DATA_DIR

log = setup_logger()

_LEDGER_PATH = os.path.join(DATA_DIR, "sudah_diproses.txt")


def _key(account: Account) -> str:
    return f"{_normalize_url(account.url)}|{account.username}|{account.password}"


class ProcessedLedger:
    """Daftar akun yang SUDAH PERNAH dicoba login - apapun hasilnya dulu
    (sukses, gagal, kosong, semua tetap dicatat), supaya kalau baris yang
    sama muncul lagi di file ekstraksi lain dari MDCP, tidak diproses
    ulang (hemat waktu - yang mahal itu buka browser & login, bukan cek
    teks). Dimuat ke memory sekali di awal (set, cek O(1)), ditulis
    incremental tiap akun selesai (bukan nunggu batch kelar) supaya aman
    kalau worker mati di tengah jalan."""

    def __init__(self, path: str = _LEDGER_PATH):
        self._path = path
        self._lock = asyncio.Lock()
        self._seen: set[str] = set()
        self._load()

    def _load(self):
        if not os.path.isfile(self._path):
            return
        with open(self._path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    self._seen.add(line)
        log.info("Ledger sudah_diproses.txt dimuat: %d akun sebelumnya.", len(self._seen))

    def is_processed(self, account: Account) -> bool:
        return _key(account) in self._seen

    async def mark_processed(self, account: Account):
        key = _key(account)
        async with self._lock:
            if key in self._seen:
                return
            self._seen.add(key)
            os.makedirs(os.path.dirname(self._path), exist_ok=True)
            with open(self._path, "a", encoding="utf-8") as f:
                f.write(key + "\n")
