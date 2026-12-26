import os

import httpx

from config import Settings
from utils import setup_logger
from utils.paths import DATA_DIR

log = setup_logger()

_BANNED_FILE = os.path.join(DATA_DIR, "banned_hosting.txt")
_CLAIM_LIMIT = 200


class BannedHostingList:
    """Daftar domain hosting yang di-skip TOTAL - tidak pernah dicoba
    login sama sekali (bukan diproses lalu hasilnya 'failed').

    Sumbernya fitur "Tabel Data Host" MDCP, TAPI itu ANTRIAN SEKALI-AMBIL
    (claim), bukan tabel yang bisa dibaca ulang - lihat
    POST /api/v1/tables/rows/claim di openapi.json MDCP: baris yang sudah
    di-claim status-nya permanen jadi "taken" dan TIDAK AKAN PERNAH
    muncul lagi di claim berikutnya (dari proses mana pun). Jadi di sini:
    tiap kali sync() dipanggil, domain yang BARU ter-claim ditambahkan
    PERMANEN ke data/banned_hosting.txt (menumpuk terus, TIDAK PERNAH
    dihapus) - kalau tidak disimpan lokal begini, datanya hilang
    selamanya begitu diambil dari antrian MDCP (hilang dari "available",
    tidak ada cara ambil ulang).

    Dua lapis anti-duplikat: (1) MDCP sendiri tidak pernah kasih baris
    yang sama dua kali (status "taken" permanen di sisi server), (2)
    sebelum tulis ke file lokal, dicek dulu domain itu sudah ada di cache
    in-memory atau belum - jaga-jaga kalau sumbernya (siapa pun yang push
    data ke MDCP) tidak sengaja masukin domain yang sama sebagai baris
    terpisah."""

    def __init__(self):
        self._domains: set[str] = set()
        self._client: httpx.AsyncClient | None = None
        if Settings.MDCP_URL and Settings.MDCP_TABLE_API_KEY_BANNED_HOSTING:
            base = Settings.MDCP_URL.rstrip("/") + "/api/v1"
            self._client = httpx.AsyncClient(
                base_url=base,
                headers={"X-API-Key": Settings.MDCP_TABLE_API_KEY_BANNED_HOSTING},
                timeout=httpx.Timeout(15.0, read=30.0),
            )
        self._load_local()

    @property
    def enabled(self) -> bool:
        return self._client is not None

    def _load_local(self) -> None:
        if not os.path.isfile(_BANNED_FILE):
            return
        with open(_BANNED_FILE, encoding="utf-8") as f:
            for line in f:
                domain = line.strip().lower()
                if domain:
                    self._domains.add(domain)
        if self._domains:
            log.info("Banned hosting: %d domain dimuat dari %s", len(self._domains), _BANNED_FILE)

    @staticmethod
    def _extract_domain(data: dict) -> str | None:
        """Isi baris MDCP itu generik (key-value bebas) - kita tidak tahu
        pasti nama kolom yang dipakai siapa pun yang push data ke tabel
        ini. Coba nama yang umum dulu, kalau tidak ada DAN tabelnya cuma
        punya 1 kolom (sesuai desain: "cuma url doang"), ambil saja
        nilainya apa adanya - nama kolomnya apa pun tidak masalah selama
        cuma ada 1."""
        for key in ("url", "domain", "host", "hostname"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        if len(data) == 1:
            value = next(iter(data.values()))
            if isinstance(value, str) and value.strip():
                return value.strip()
        return None

    async def sync(self) -> int:
        """Claim baris baru dari MDCP, tambahkan domain BARU (belum ada
        di cache lokal) ke data/banned_hosting.txt. Return jumlah domain
        baru yang ditambahkan (0 kalau tidak ada baris baru/nonaktif/
        gagal - TIDAK PERNAH raise, supaya kegagalan sync ini tidak
        pernah menggagalkan proses login yang sedang berjalan)."""
        if self._client is None:
            return 0
        try:
            response = await self._client.post(
                "/tables/rows/claim", json={"limit": _CLAIM_LIMIT},
            )
            if response.status_code >= 400:
                log.warning(
                    "Gagal claim banned_hosting dari MDCP: status %d - %s",
                    response.status_code, response.text[:200],
                )
                return 0
            rows = response.json()
        except Exception as e:
            log.warning("Gagal claim banned_hosting dari MDCP: %s", e)
            return 0

        new_domains = []
        for row in rows:
            domain = self._extract_domain(row.get("data", {}))
            if not domain:
                log.warning(
                    "Baris banned_hosting tidak dikenali formatnya (dilewati): %s",
                    row.get("data"),
                )
                continue
            domain = domain.lower()
            if domain not in self._domains:
                self._domains.add(domain)
                new_domains.append(domain)

        if new_domains:
            # WAJIB makedirs dulu - domain ini SUDAH TERLANJUR di-claim dari
            # MDCP (permanen hilang dari antrian di sana, tidak bisa diambil
            # ulang). Kalau folder data/ belum ada (instalasi baru) dan ini
            # open() langsung tanpa makedirs, FileNotFoundError bikin domain
            # yang baru di-claim itu GAGAL tersimpan di mana pun - hilang
            # selamanya, bukan cuma gagal nulis biasa yang bisa diulang.
            try:
                os.makedirs(os.path.dirname(_BANNED_FILE), exist_ok=True)
                with open(_BANNED_FILE, "a", encoding="utf-8") as f:
                    for domain in new_domains:
                        f.write(domain + "\n")
                log.info(
                    "Banned hosting: %d domain baru ditambahkan (total %d).",
                    len(new_domains), len(self._domains),
                )
            except OSError as e:
                # self._domains SUDAH kadung ditambahin di atas - domainnya
                # tetap aktif dipakai is_banned() buat sisa proses INI, cuma
                # TIDAK tersimpan ke disk - kalau proses ini restart, domain
                # ini akan ke-claim lagi (baris claim barunya sudah "taken"
                # permanen, mustahil claim ulang) TAPI tidak akan pernah
                # ketahuan lagi. Makanya ini WAJIB diteriakkan sebagai ERROR
                # kencang, bukan warning biasa.
                log.error(
                    "GAGAL SIMPAN %d domain banned yang BARU SAJA DI-CLAIM dari MDCP "
                    "(sudah permanen hilang dari antrian MDCP, TIDAK BISA diambil "
                    "ulang) ke %s: %s - domain: %s",
                    len(new_domains), _BANNED_FILE, e, new_domains,
                )

        return len(new_domains)

    def is_banned(self, url: str) -> bool:
        """True kalau URL akun mengandung salah satu domain banned
        (SUBSTRING match, bukan exact match - sesuai diminta: cocok
        'changeip.com' berarti URL APA PUN yang mengandung teks itu)."""
        if not self._domains:
            return False
        lowered = url.lower()
        return any(domain in lowered for domain in self._domains)

    async def close(self) -> None:
        if self._client is not None:
            try:
                await self._client.aclose()
            except Exception:
                pass
