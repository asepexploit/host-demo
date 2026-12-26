import os

from config import Settings
from core.mdcp_client import MdcpClient
from utils import setup_logger
from utils.paths import DATA_DIR

log = setup_logger()

_BANNED_FILE = os.path.join(DATA_DIR, "banned_hosting.txt")


class BannedHostingList:
    """Daftar domain hosting yang di-skip TOTAL - tidak pernah dicoba
    login sama sekali (bukan diproses lalu hasilnya 'failed').

    PENTING: class ini CUMA BACA (download file broadcast dari sistem
    Files MDCP, folder Settings.MDCP_BANNED_HOSTING_FOLDER) - TIDAK
    PERNAH claim langsung dari tabel MDCP. Yang tugasnya claim+upload
    file broadcast itu adalah banned_hosting_sync.py, SATU proses
    terpisah yang jalan di 1 tempat terpusat saja (bukan di tiap RDP).

    Kenapa dipisah begini: fitur "Tabel Data Host" MDCP (claim) itu
    ANTRIAN SEKALI-AMBIL - baris yang sudah di-claim permanen hilang
    dari antrian buat SIAPA PUN, tidak bisa diambil ulang. Kalau tiap
    RDP (bisa ratusan) ikut claim sendiri-sendiri, cuma RDP yang paling
    cepat dapat datanya - RDP lain kehabisan (lihat diskusi). Makanya
    claim HARUS cuma di 1 tempat, lalu hasilnya di-broadcast lewat file
    biasa (download = baca doang, aman diulang ribuan kali tanpa efek
    samping apa pun, beda total sama claim).

    Domain yang didownload disimpan PERMANEN ke data/banned_hosting.txt
    (menumpuk, tidak pernah dihapus) - supaya tetap kebaca walau
    MDCP/network lagi mati pas start."""

    def __init__(self):
        self._domains: set[str] = set()
        self._client: MdcpClient | None = None
        if Settings.MDCP_URL and Settings.MDCP_API_KEY:
            self._client = MdcpClient()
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

    async def sync(self) -> int:
        """Download file broadcast terbaru dari sistem Files MDCP
        (folder Settings.MDCP_BANNED_HOSTING_FOLDER), merge domain BARU
        (belum ada di cache lokal) ke data/banned_hosting.txt. Return
        jumlah domain baru (0 kalau tidak ada file/nonaktif/gagal -
        TIDAK PERNAH raise, supaya gagal sync ini tidak pernah
        menggagalkan proses login yang sedang berjalan).

        CUMA BACA - tidak pernah delete_file() filenya (file itu harus
        tetap ada buat RDP lain yang belum sempat download)."""
        if self._client is None:
            return 0
        try:
            items = await self._client.list_files(
                Settings.MDCP_CATEGORY, Settings.MDCP_BANNED_HOSTING_FOLDER,
                page_size=5, order="newest",
            )
            if not items:
                return 0
            new_domains: set[str] = set()
            for item in items:
                content, transfer_id = await self._client.download_file(item["id"])
                try:
                    await self._client.confirm_transfer(transfer_id, content)
                except Exception as e:
                    log.debug("Gagal confirm transfer banned_hosting broadcast: %s", e)
                for line in content.decode("utf-8", errors="replace").splitlines():
                    domain = line.strip().lower()
                    if domain and domain not in self._domains:
                        new_domains.add(domain)
        except Exception as e:
            log.warning("Gagal sync banned_hosting dari MDCP: %s", e)
            return 0

        if new_domains:
            self._domains |= new_domains
            with open(_BANNED_FILE, "a", encoding="utf-8") as f:
                for domain in sorted(new_domains):
                    f.write(domain + "\n")
            log.info(
                "Banned hosting: %d domain baru ditambahkan (total %d).",
                len(new_domains), len(self._domains),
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
                await self._client.close()
            except Exception:
                pass
