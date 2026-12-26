"""Sinkronisasi host_formatted.txt dari Tabel Data Host MDCP (opsional) -
sama persis polanya seperti BannedHostingList punya random/, tapi 2 kolom
(domain + url), bukan 1 kolom domain polos.

Tabelnya BIASANYA sama persis dengan tabel "url_random" milik random/
(MDCP_TABLE_API_KEY_URL_RANDOM di host-random/.env) - itu tabel yang
diisi random/ tiap akun lolos verifikasi dashboard (domain+url TERBUKTI
cocok selector, lihat random/config/accounts.py::UrlRandomRecorder),
skema kolomnya PERSIS sama ({"domain":..., "url":...}) - jadi modul ini
tinggal BACA tabel yang sama, bukan tabel baru terpisah.

MURNI BACA (GET /tables/rows, SELECT doang di sisi server) - TIDAK PERNAH
mengklaim/mengubah baris apa pun, aman dipanggil berkali-kali oleh berapa
pun banyak instance checker sekaligus. Baris baru (domain belum ada di
host_formatted.txt) DITAMBAHKAN (menumpuk) ke file lokal yang sudah ada,
BUKAN menimpa - file lokal manual tetap bisa dipakai bareng. Kosongkan
MDCP_TABLE_KEY_HOST_FORMATTED (.env) untuk nonaktifkan total - host_formatted.txt
murni manual seperti sebelumnya, modul ini tidak dipanggil sama sekali
(lihat app/runner.py)."""

import os

from colorama import Fore

from app.config import HOST_FILE, MDCP_TABLE_KEY_HOST_FORMATTED, MDCP_URL
from app.mdcp_client import MdcpClient

_client: MdcpClient | None = None
_known_domains: set[str] | None = None


def _get_client() -> MdcpClient:
    global _client
    if _client is None:
        _client = MdcpClient(MDCP_URL, MDCP_TABLE_KEY_HOST_FORMATTED, timeout=15)
    return _client


def _load_known_domains() -> set[str]:
    """Domain yang SUDAH ada di host_formatted.txt (baik dari sync MDCP
    sebelumnya maupun ditaruh manual) - dibaca ulang dari disk tiap kali
    sync() dipanggil (BUKAN cache in-memory permanen), supaya domain yang
    ditambahkan manual ke file saat checker sedang jalan tetap kehitung,
    tidak ditulis dobel oleh sync berikutnya."""
    domains: set[str] = set()
    if not os.path.isfile(HOST_FILE):
        return domains
    with open(HOST_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "->" not in line:
                continue
            domain = line.split("->", 1)[0].strip().lower()
            if domain:
                domains.add(domain)
    return domains


def _extract_domain_url(data: dict) -> tuple[str, str] | None:
    domain = data.get("domain")
    url = data.get("url")
    if isinstance(domain, str) and domain.strip() and isinstance(url, str) and url.strip():
        return domain.strip(), url.strip()
    return None


def sync_host_formatted() -> int:
    """Baca ulang Tabel Data Host MDCP (kategori host_formatted), tambahkan
    pasangan domain->url BARU (domain belum ada di host_formatted.txt) ke
    file lokal. Return jumlah baris baru yang ditambahkan (0 kalau tidak
    ada baris baru/nonaktif/gagal - TIDAK PERNAH raise, supaya kegagalan
    sync ini tidak pernah menggagalkan loop utama checker)."""
    try:
        rows = _get_client().list_rows()
    except Exception as exc:
        print(Fore.YELLOW + f"[!] MDCP: gagal baca host_formatted dari Tabel Data Host: {exc}")
        return 0

    known = _load_known_domains()
    new_lines: list[str] = []
    for row in rows:
        pair = _extract_domain_url(row.get("data", {}))
        if not pair:
            print(
                Fore.YELLOW
                + f"[!] MDCP: baris host_formatted tidak dikenali formatnya (dilewati): {row.get('data')}"
            )
            continue
        domain, url = pair
        key = domain.lower()
        if key in known:
            continue
        known.add(key)
        new_lines.append(f"{domain} -> {url}")

    if new_lines:
        os.makedirs(os.path.dirname(HOST_FILE) or ".", exist_ok=True)
        with open(HOST_FILE, "a", encoding="utf-8") as f:
            for line in new_lines:
                f.write(line + "\n")
        print(
            Fore.CYAN
            + f"[*] MDCP: {len(new_lines)} target baru ditambahkan ke {HOST_FILE} dari Tabel Data Host."
        )

    return len(new_lines)
