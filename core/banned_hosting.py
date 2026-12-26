import os

import httpx

from config import Settings
from utils import setup_logger
from utils.paths import DATA_DIR

log = setup_logger()

_BANNED_FILE = os.path.join(DATA_DIR, "banned_hosting.txt")
_PAGE_SIZE = 200


class BannedHostingList:
    """Daftar domain hosting yang di-skip TOTAL - tidak pernah dicoba
    login sama sekali (bukan diproses lalu hasilnya 'failed').

    Sumbernya fitur "Tabel Data Host" MDCP, lewat GET /api/v1/tables/rows
    - ini MURNI BACA (SELECT doang di sisi server, TIDAK PERNAH mengubah
    status baris apa pun, beda total sama POST /tables/rows/claim yang
    menandai baris jadi "taken" permanen). Jadi aman dipanggil berkali-
    kali oleh berapa pun banyak RDP sekaligus (10, 100, ribuan) - semua
    bakal selalu lihat daftar yang SAMA PERSIS, tidak ada yang "kehabisan"
    karena tidak ada yang pernah "diambil" dari siapa pun. TIDAK PERNAH
    claim sama sekali di sini - cukup baca.

    Domain yang didownload disimpan PERMANEN ke data/banned_hosting.txt
    (menumpuk, tidak pernah dihapus) - supaya tetap kebaca walau
    MDCP/network lagi mati pas start. Dedup lokal (domain yang sudah ada
    di cache in-memory di-skip, tidak ditulis dobel ke file)."""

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

    async def _fetch_all_rows(self) -> list[dict]:
        """Baca SEMUA baris di tabel (lintas halaman kalau perlu) lewat
        GET /tables/rows - tidak difilter status, karena baris yang
        sudah 'taken' (oleh proses lain/sebelumnya) TETAP relevan buat
        kita (kita cuma mau TAHU domainnya, bukan reservasi buat
        diproses eksklusif)."""
        rows: list[dict] = []
        page = 1
        while True:
            response = await self._client.get(
                "/tables/rows", params={"page": page, "page_size": _PAGE_SIZE},
            )
            if response.status_code >= 400:
                log.warning(
                    "Gagal baca banned_hosting dari MDCP: status %d - %s",
                    response.status_code, response.text[:200],
                )
                return rows
            body = response.json()
            items = body.get("items", [])
            rows.extend(items)
            total = body.get("total", len(rows))
            if not items or len(rows) >= total:
                break
            page += 1
        return rows

    async def sync(self) -> int:
        """Baca ulang tabel banned_hosting dari MDCP (GET, bukan claim),
        tambahkan domain BARU (belum ada di cache lokal) ke
        data/banned_hosting.txt. Return jumlah domain baru yang
        ditambahkan (0 kalau tidak ada baris baru/nonaktif/gagal - TIDAK
        PERNAH raise, supaya kegagalan sync ini tidak pernah menggagalkan
        proses login yang sedang berjalan)."""
        if self._client is None:
            return 0
        try:
            rows = await self._fetch_all_rows()
        except Exception as e:
            log.warning("Gagal baca banned_hosting dari MDCP: %s", e)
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
                log.error(
                    "Gagal simpan %d domain banned baru ke %s: %s - domain tetap "
                    "aktif dipakai is_banned() buat sisa proses ini, tapi tidak "
                    "tersimpan ke disk: %s",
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
