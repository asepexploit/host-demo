"""Proses TERPUSAT buat fitur Banned Hosting - jalankan ini di SATU
tempat saja (bukan di tiap RDP), terpisah dari main.py/worker.py.

Kenapa dipisah: fitur "Tabel Data Host" MDCP (endpoint claim) itu
ANTRIAN SEKALI-AMBIL - begitu 1 baris di-claim, status-nya permanen
jadi "taken" dan TIDAK BISA diambil ulang oleh proses mana pun,
termasuk proses yang sama. Kalau tiap RDP (bisa ratusan) ikut claim
sendiri-sendiri, cuma RDP yang paling cepat dapat datanya - RDP lain
kehabisan karena baris itu sudah "taken" duluan.

Jadi di sini HANYA proses INI yang claim dari tabel MDCP (pakai
MDCP_TABLE_API_KEY_BANNED_HOSTING). Hasilnya diakumulasi ke
data/banned_hosting_master.txt (lokal, menumpuk permanen), lalu
di-upload sebagai 1 file .txt ke sistem Files MDCP (folder
Settings.MDCP_BANNED_HOSTING_FOLDER, pakai MDCP_API_KEY yang sama
dengan extract_random) - supaya SEMUA RDP (lewat
core/banned_hosting.py::BannedHostingList.sync(), yang CUMA
download/baca, tidak pernah claim) bisa dapat daftar yang sama,
seberapa pun banyak RDP-nya, tanpa race sama sekali."""

import asyncio
import os
import signal

import httpx

from config import Settings
from core.mdcp_client import MdcpClient
from utils import setup_logger
from utils.paths import DATA_DIR

log = setup_logger()

_MASTER_FILE = os.path.join(DATA_DIR, "banned_hosting_master.txt")
_CLAIM_LIMIT = 200
_BROADCAST_FILENAME = "banned_hosting.txt"


def _load_master() -> set[str]:
    if not os.path.isfile(_MASTER_FILE):
        return set()
    with open(_MASTER_FILE, encoding="utf-8") as f:
        return {line.strip().lower() for line in f if line.strip()}


def _extract_domain(data: dict) -> str | None:
    """Isi baris MDCP itu generik (key-value bebas) - coba nama kolom
    yang umum dulu, kalau tidak ada DAN tabelnya cuma punya 1 kolom
    (sesuai desain: "cuma url doang"), ambil saja nilainya apa adanya."""
    for key in ("url", "domain", "host", "hostname"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    if len(data) == 1:
        value = next(iter(data.values()))
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


async def _claim_new_domains(claim_client: httpx.AsyncClient, known: set[str]) -> set[str]:
    try:
        response = await claim_client.post("/tables/rows/claim", json={"limit": _CLAIM_LIMIT})
        if response.status_code >= 400:
            log.warning("Gagal claim banned_hosting: status %d - %s", response.status_code, response.text[:200])
            return set()
        rows = response.json()
    except Exception as e:
        log.warning("Gagal claim banned_hosting: %s", e)
        return set()

    new_domains: set[str] = set()
    for row in rows:
        domain = _extract_domain(row.get("data", {}))
        if not domain:
            log.warning("Baris banned_hosting tidak dikenali formatnya (dilewati): %s", row.get("data"))
            continue
        domain = domain.lower()
        if domain not in known:
            new_domains.add(domain)
    return new_domains


async def _broadcast(mdcp: MdcpClient, domains: set[str]) -> None:
    """Upload daftar GABUNGAN LENGKAP (bukan cuma yang baru) sebagai 1
    file .txt baru, lalu hapus file broadcast lama di folder itu -
    supaya folder-nya selalu cuma berisi 1 file, versi paling baru."""
    content = ("\n".join(sorted(domains)) + "\n").encode("utf-8")
    try:
        old_items = await mdcp.list_files(
            Settings.MDCP_CATEGORY, Settings.MDCP_BANNED_HOSTING_FOLDER, page_size=50,
        )
        await mdcp.upload_file(content, _BROADCAST_FILENAME, Settings.MDCP_CATEGORY, Settings.MDCP_BANNED_HOSTING_FOLDER)
        for item in old_items:
            try:
                await mdcp.delete_file(item["id"])
            except Exception as e:
                log.debug("Gagal hapus file broadcast lama %s: %s", item.get("id"), e)
        log.info("Banned hosting: broadcast %d domain ke MDCP (folder '%s').", len(domains), Settings.MDCP_BANNED_HOSTING_FOLDER)
    except Exception as e:
        log.warning("Gagal broadcast banned_hosting ke MDCP: %s", e)


async def run_sync() -> None:
    if not Settings.MDCP_URL or not Settings.MDCP_TABLE_API_KEY_BANNED_HOSTING:
        log.error("MDCP_URL / MDCP_TABLE_API_KEY_BANNED_HOSTING belum diisi di .env - tidak ada yang bisa di-sync.")
        return
    if not Settings.MDCP_API_KEY:
        log.error("MDCP_API_KEY belum diisi di .env - butuh ini buat upload file broadcast.")
        return

    domains = _load_master()
    if domains:
        log.info("Banned hosting: %d domain dimuat dari %s", len(domains), _MASTER_FILE)

    claim_client = httpx.AsyncClient(
        base_url=Settings.MDCP_URL.rstrip("/") + "/api/v1",
        headers={"X-API-Key": Settings.MDCP_TABLE_API_KEY_BANNED_HOSTING},
        timeout=httpx.Timeout(15.0, read=30.0),
    )
    mdcp = MdcpClient()

    log.info("Banned hosting sync aktif - claim+broadcast tiap %ds.", Settings.MDCP_BANNED_HOSTING_POLL_INTERVAL)
    try:
        while True:
            new_domains = await _claim_new_domains(claim_client, domains)
            if new_domains:
                domains |= new_domains
                os.makedirs(os.path.dirname(_MASTER_FILE), exist_ok=True)
                with open(_MASTER_FILE, "a", encoding="utf-8") as f:
                    for domain in sorted(new_domains):
                        f.write(domain + "\n")
                log.info("Banned hosting: %d domain baru di-claim (total %d).", len(new_domains), len(domains))
                await _broadcast(mdcp, domains)
            await asyncio.sleep(Settings.MDCP_BANNED_HOSTING_POLL_INTERVAL)
    finally:
        await claim_client.aclose()
        await mdcp.close()


def main():
    log.info("=" * 50)
    log.info("HOST-RANDOM - Banned Hosting Sync (proses terpusat) - Mulai")
    log.info("=" * 50)

    loop = asyncio.new_event_loop()

    def _shutdown_signal():
        log.info("Sinyal shutdown diterima, membersihkan...")
        for task in asyncio.all_tasks(loop):
            task.cancel()

    sigs = [signal.SIGINT, signal.SIGTERM]
    if hasattr(signal, "SIGBREAK"):
        sigs.append(signal.SIGBREAK)
    for sig in sigs:
        try:
            loop.add_signal_handler(sig, _shutdown_signal)
        except NotImplementedError:
            signal.signal(sig, lambda *_: _shutdown_signal())

    try:
        loop.run_until_complete(run_sync())
    except (asyncio.CancelledError, KeyboardInterrupt):
        log.info("Banned hosting sync dihentikan.")
    except Exception as e:
        log.error("Error tidak terduga, banned hosting sync berhenti: %s", e, exc_info=True)
    finally:
        try:
            pending = asyncio.all_tasks(loop)
            if pending:
                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        except Exception:
            pass
        loop.close()

    log.info("=" * 50)
    log.info("Banned hosting sync berhenti.")
    log.info("=" * 50)


if __name__ == "__main__":
    main()
