"""Daftar domain hosting yang di-skip TOTAL - tidak pernah dicoba login
sama sekali (bukan diproses lalu hasilnya "failed"). Sumbernya fitur
"Tabel Data Host" MDCP, lewat GET /tables/rows - MURNI BACA (SELECT doang
di sisi server, TIDAK PERNAH mengklaim/mengubah baris apa pun). Aman
dipanggil berkali-kali oleh berapa pun banyak instance checker sekaligus
- semua selalu lihat daftar yang sama persis, tidak ada yang "kehabisan"
karena tidak ada yang pernah diklaim dari siapa pun.

Port dari random/core/banned_hosting.py, dipangkas ke gaya target/
(requests sync + MdcpClient, bukan httpx async) - lihat PROSES.md.
Domain yang didownload disimpan PERMANEN ke logs/banned_hosting.txt
(menumpuk, tidak pernah dihapus) - supaya tetap kebaca walau MDCP/
network lagi mati pas start. Kosongkan MDCP_TABLE_KEY_BANNED_HOSTING
(.env) untuk nonaktifkan total - modul ini tidak dipanggil sama sekali
(lihat app/runner.py)."""

import os

from colorama import Fore

from app.config import LOG_DIR, MDCP_TABLE_KEY_BANNED_HOSTING, MDCP_URL
from app.mdcp_client import MdcpClient

_BANNED_FILE = os.path.join(LOG_DIR, "banned_hosting.txt")


class BannedHostingList:
    def __init__(self):
        self._domains: set[str] = set()
        self._client: MdcpClient | None = None
        if MDCP_URL and MDCP_TABLE_KEY_BANNED_HOSTING:
            self._client = MdcpClient(MDCP_URL, MDCP_TABLE_KEY_BANNED_HOSTING, timeout=15)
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
            print(Fore.CYAN + f"[*] Banned hosting: {len(self._domains)} domain dimuat dari {_BANNED_FILE}")

    @staticmethod
    def _extract_domain(data: dict) -> str | None:
        """Isi baris MDCP itu generik (key-value bebas) - coba nama kolom
        umum dulu, kalau tidak ada DAN tabelnya cuma punya 1 kolom (sesuai
        desain: "cuma url doang"), ambil saja nilainya apa adanya."""
        for key in ("url", "domain", "host", "hostname"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        if len(data) == 1:
            value = next(iter(data.values()))
            if isinstance(value, str) and value.strip():
                return value.strip()
        return None

    def sync(self) -> int:
        """Baca ulang tabel banned_hosting dari MDCP (GET, bukan klaim),
        tambahkan domain BARU (belum ada di cache lokal) ke
        logs/banned_hosting.txt. Return jumlah domain baru yang
        ditambahkan (0 kalau tidak ada baris baru/nonaktif/gagal - TIDAK
        PERNAH raise, supaya kegagalan sync ini tidak pernah menggagalkan
        loop utama checker)."""
        if self._client is None:
            return 0
        try:
            rows = self._client.list_rows()
        except Exception as exc:
            print(Fore.YELLOW + f"[!] MDCP: gagal baca banned_hosting dari Tabel Data Host: {exc}")
            return 0

        new_domains = []
        for row in rows:
            domain = self._extract_domain(row.get("data", {}))
            if not domain:
                print(
                    Fore.YELLOW
                    + f"[!] MDCP: baris banned_hosting tidak dikenali formatnya (dilewati): {row.get('data')}"
                )
                continue
            domain = domain.lower()
            if domain not in self._domains:
                self._domains.add(domain)
                new_domains.append(domain)

        if new_domains:
            os.makedirs(os.path.dirname(_BANNED_FILE) or ".", exist_ok=True)
            with open(_BANNED_FILE, "a", encoding="utf-8") as f:
                for domain in new_domains:
                    f.write(domain + "\n")
            print(
                Fore.CYAN
                + f"[*] Banned hosting: {len(new_domains)} domain baru ditambahkan (total {len(self._domains)})."
            )

        return len(new_domains)

    def is_banned(self, url: str) -> bool:
        """True kalau URL akun mengandung salah satu domain banned
        (SUBSTRING match, bukan exact match - sama seperti random/)."""
        if not self._domains:
            return False
        lowered = url.lower()
        return any(domain in lowered for domain in self._domains)
