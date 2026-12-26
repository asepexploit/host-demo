import glob
import os
import random
import re
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from config.settings import Settings
from utils import setup_logger
from utils.paths import DATA_DIR

log = setup_logger()

_ACCOUNTS_DIR = os.path.join(DATA_DIR, "accounts-random")
_URL_RANDOM_PATH = os.path.join(DATA_DIR, "url-random.txt")

_URL_RE = re.compile(
    r"(?:https?://|www\.)"          # http:// https:// www.
    r"[^\s|:]+(?::\d+)?[^\s|:]*"    # domain, optional :port, path
    r"|"
    r"[a-zA-Z0-9](?:[a-zA-Z0-9\-]*[a-zA-Z0-9])?"  # bare domain start
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9\-]*[a-zA-Z0-9])?)*"  # subdomains
    r"\.[a-zA-Z]{2,}"              # TLD (.com, .co.id, etc)
    r"(?::\d+)?"                   # optional :port
    r"(?:/[^\s|:]*)?",             # optional /path
)


def _normalize_url(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return "https://" + url
    return url


@dataclass(frozen=True)
class Account:
    url: str
    username: str
    password: str

    def __repr__(self):
        return f"Account(url='{self.url}', username='{self.username}', password='***')"


def _parse_line(line: str) -> tuple[str, str, str] | None:
    """Terima 3 format baris: 'url|user|pass', 'url:user:pass', atau
    'url user:pass'/'url user pass' (url dipisah spasi/tab dari sisanya)."""
    # 1) Pipe: url|user|pass  url | user | pass
    if "|" in line:
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 3 and all(parts):
            return _normalize_url(parts[0]), parts[1], parts[2]
        return None

    # 2) URL lalu spasi/tab, lalu user:pass atau user pass
    m = _URL_RE.match(line)
    if m:
        url = m.group()
        rest = line[m.end():].strip()
        if rest:
            if ":" in rest:
                parts = [p.strip() for p in rest.split(":")]
                if len(parts) == 2 and all(parts):
                    return _normalize_url(url), parts[0], parts[1]
            else:
                parts = rest.split()
                if len(parts) == 2:
                    return _normalize_url(url), parts[0], parts[1]

    # 3) Colon tanpa spasi: url:user:pass - rsplit dari kanan
    parts = line.rsplit(":", 2)
    if len(parts) == 3:
        url_part, user, passwd = [p.strip() for p in parts]
        if url_part and user and passwd and ("." in url_part or "/" in url_part):
            return _normalize_url(url_part), user, passwd

    return None


def _parse_file(path: str) -> list[Account]:
    """Baca 1 file akun - tiap baris sudah lengkap URL-nya sendiri (format
    url|user|pass atau url:user:pass), dipakai apa adanya."""
    filename = os.path.basename(path)
    accounts: list[Account] = []
    with open(path, encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue

            parsed = _parse_line(line)
            if not parsed:
                log.warning("%s baris %d format tidak dikenali: diabaikan", filename, lineno)
                continue

            url, username, password = parsed
            if not url or not username or not password:
                log.warning("%s baris %d ada kolom kosong: diabaikan", filename, lineno)
                continue

            accounts.append(Account(url=url, username=username, password=password))

    return accounts


def list_account_files() -> list[str]:
    """Daftar semua file .txt di data/accounts-random/, terurut nama -
    dipakai main.py/worker.py buat memproses SATU FILE PENUH dulu (semua
    akunnya), baru lanjut ke file berikutnya - bukan digabung-acak semua
    file sekaligus."""
    return sorted(glob.glob(os.path.join(_ACCOUNTS_DIR, "*.txt")))


def load_account_file(path: str) -> list[Account]:
    """Baca 1 file di accounts-random/ - akunnya diacak urutannya (anti
    deteksi pola, biar request antar akun tidak berurutan 1-1 sama posisi
    di file), TAPI cuma di dalam file ini sendiri, tidak dicampur file lain."""
    accounts = _parse_file(path)
    if len(accounts) > 1:
        random.shuffle(accounts)
    return accounts


def delete_account_file(path: str) -> None:
    """Hapus file di accounts-random/ setelah SEMUA akun di dalamnya
    selesai diproses - supaya run berikutnya tidak mengulang akun yang
    sama lagi."""
    try:
        os.remove(path)
        log.info("%s dihapus (semua akun sudah diproses).", os.path.basename(path))
    except OSError as e:
        log.warning("Gagal hapus %s: %s", path, e)


def _site_key_from_url(url: str) -> str:
    """'https://example.com/login' -> 'example.com' (host saja, port
    dibuang kalau ada)."""
    netloc = urlparse(url).netloc
    return netloc.split(":")[0] if netloc else url


class UrlRandomRecorder:
    """Begitu akun lolos sampai dashboard dan Services/Domains BERHASIL
    dibaca (status 'success' atau 'empty' - keduanya tandanya verifikasi
    dashboard sukses, entah hasil angkanya 0 atau lebih), URL login-nya
    dicatat ke data/url-random.txt (format 'domain -> url'). Berguna buat
    tahu domain mana yang panel/formnya sudah terbukti cocok dengan
    selector proyek ini. Duplikat (domain yang sama sudah pernah tercatat,
    baik dari sesi ini atau run sebelumnya) di-skip - tidak ditulis dobel.

    TAMBAHAN di luar file lokal (BUKAN pengganti): domain BARU yang sama
    juga dititipkan ke Tabel Data Host MDCP (MDCP_TABLE_API_KEY_URL_RANDOM)
    sebagai {"domain": ..., "url": ...} - 2 kolom terpisah, bukan 1 string
    gabungan "domain -> url". Kosong = fitur titip ke MDCP ini nonaktif
    (file lokal tetap jalan seperti biasa)."""

    def __init__(self, path: str = _URL_RANDOM_PATH):
        self._path = path
        self._seen: set[str] = set()
        self._client: httpx.AsyncClient | None = None
        if Settings.MDCP_URL and Settings.MDCP_TABLE_API_KEY_URL_RANDOM:
            self._client = httpx.AsyncClient(
                base_url=Settings.MDCP_URL.rstrip("/") + "/api/v1",
                headers={"X-API-Key": Settings.MDCP_TABLE_API_KEY_URL_RANDOM},
                timeout=httpx.Timeout(15.0, read=30.0),
            )
        self._load()

    def _load(self):
        if not os.path.isfile(self._path):
            return
        with open(self._path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if " -> " in line:
                    key = line.split(" -> ", 1)[0].strip()
                    if key:
                        self._seen.add(key)

    async def record(self, url: str):
        site_key = _site_key_from_url(url)
        if not site_key or site_key in self._seen:
            return
        self._seen.add(site_key)
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        with open(self._path, "a", encoding="utf-8") as f:
            f.write(f"{site_key} -> {url}\n")
        log.info("%s -> %s dicatat ke %s.", site_key, url, os.path.basename(self._path))

        if self._client is not None:
            try:
                response = await self._client.post(
                    "/tables/rows", json={"rows": [{"domain": site_key, "url": url}]},
                )
                if response.status_code >= 400:
                    log.warning(
                        "Gagal titip %s ke Tabel Data Host MDCP (url_random): status %d - %s",
                        site_key, response.status_code, response.text[:200],
                    )
            except Exception as e:
                log.warning("Gagal titip %s ke Tabel Data Host MDCP (url_random): %s", site_key, e)

    async def close(self):
        if self._client is not None:
            try:
                await self._client.aclose()
            except Exception:
                pass
