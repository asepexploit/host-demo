import asyncio
import os
import signal
import sys
import time

# shared/ ada di root host-demo/ (sejajar dengan target/ dan random/) -
# tambahkan ke sys.path supaya "from shared.xxx import yyy" (dipakai
# modules/dashboard.py) bisa di-resolve walau script ini dijalankan
# dengan cwd di dalam random/. Lihat PROSES.md.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Settings, Account, UrlRandomRecorder
from config.accounts import _parse_line
from core import BrowserManager
from core.banned_hosting import BannedHostingList
from core.dedup import ProcessedLedger
from core.mdcp_client import MdcpClient
from core.pipeline import ResultWriter, Progress, process_accounts, cleanup_screenshot_tmp
from utils import setup_logger
from utils.paths import DATA_DIR

log = setup_logger()

_ACCOUNTS_DIR = os.path.join(DATA_DIR, "accounts-random")
# Daftar file lokal yang SUDAH didownload+disimpan dari MDCP tapi BELUM
# tuntas diproses - dicatat di sini (bukan ditebak dari nama file), supaya
# fitur "lanjutin kalau worker mati di tengah jalan" tidak pernah salah
# nyomot file akun kamu sendiri yang kebetulan nama/isinya mirip (nama
# file dari MDCP dipakai apa adanya, bisa bentrok nama dengan file lokal
# manapun).
_PENDING_PATH = os.path.join(DATA_DIR, "mdcp_pending.txt")


def _add_pending(path: str) -> None:
    os.makedirs(os.path.dirname(_PENDING_PATH), exist_ok=True)
    with open(_PENDING_PATH, "a", encoding="utf-8") as f:
        f.write(path + "\n")


def _remove_pending(path: str) -> None:
    if not os.path.isfile(_PENDING_PATH):
        return
    with open(_PENDING_PATH, encoding="utf-8") as f:
        lines = [line.rstrip("\n") for line in f]
    lines = [line for line in lines if line != path]
    with open(_PENDING_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))


def _load_pending() -> list[str]:
    if not os.path.isfile(_PENDING_PATH):
        return []
    with open(_PENDING_PATH, encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def _local_path(file_id: str, name: str) -> str:
    """Nama file lokal buat 1 file MDCP - pakai nama ASLI dari MDCP apa
    adanya (mis. 'smartweb.txt'). Kalau kebetulan sudah ada file lain
    dengan nama sama persis di data/accounts-random/ (jarang terjadi),
    diselipin file_id biar tidak saling timpa."""
    safe_name = os.path.basename(name) or f"{file_id}.txt"
    path = os.path.join(_ACCOUNTS_DIR, safe_name)
    if os.path.exists(path):
        stem, ext = os.path.splitext(safe_name)
        path = os.path.join(_ACCOUNTS_DIR, f"{stem}_{file_id}{ext}")
    return path


def _parse_extracted_content(text: str, filename: str) -> list[Account]:
    """Isi 1 file dari MDCP formatnya sama kayak file akun biasa -
    url|user|pass atau url:user:pass per baris, url SUDAH ADA di tiap
    baris."""
    accounts: list[Account] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parsed = _parse_line(line)
        if not parsed:
            log.warning("%s baris %d format tidak dikenali: diabaikan", filename, lineno)
            continue
        url, username, password = parsed
        if not username or not password:
            log.warning("%s baris %d ada kolom kosong: diabaikan", filename, lineno)
            continue
        accounts.append(Account(url=url, username=username, password=password))
    return accounts


async def _recover_leftover_files(
    browser: BrowserManager, writer: ResultWriter, progress: Progress, ledger: ProcessedLedger,
    banned: BannedHostingList, recorder: UrlRandomRecorder,
) -> None:
    """Dipanggil sekali di awal run_worker(). Path yang tercatat di
    data/mdcp_pending.txt berarti file itu SUDAH didownload+disimpan dari
    MDCP (dan sudah dihapus dari sana) tapi login-nya belum sempat
    tuntas diproses - run sebelumnya mati di tengah jalan. Satu-satunya
    salinan datanya sekarang cuma ada di file lokal itu, jadi WAJIB
    diproses duluan sebelum ambil batch baru, bukan dibuang."""
    pending = _load_pending()
    if not pending:
        return

    log.info("Ketemu %d file sisa dari run sebelumnya (belum sempat tuntas) - diproses duluan.", len(pending))
    for path in pending:
        name = os.path.basename(path)
        if not os.path.isfile(path):
            log.debug("File sisa %s sudah tidak ada, dilewati.", path)
            _remove_pending(path)
            continue
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except Exception as e:
            log.error("Gagal baca file sisa %s: %s - dibiarkan, dicek manual", path, e)
            continue

        accounts = _parse_extracted_content(text, name)
        fresh = [acc for acc in accounts if not ledger.is_processed(acc)]
        if fresh:
            await process_accounts(browser, fresh, writer, progress, ledger, banned, recorder)
            if banned.enabled:  # tarik lagi begitu 1 file sisa ini selesai
                await banned.sync()
        try:
            os.remove(path)
        except Exception as e:
            log.debug("Gagal hapus file sisa %s: %s", path, e)
        _remove_pending(path)


async def _process_batch(
    client: MdcpClient,
    ledger: ProcessedLedger,
    browser: BrowserManager,
    writer: ResultWriter,
    progress: Progress,
    files: list[dict],
    banned: BannedHostingList,
    recorder: UrlRandomRecorder,
) -> int:
    """Return jumlah akun BARU yang baru saja diproses di batch ini -
    dipakai run_worker() buat hitung kapan Chrome perlu di-restart
    (lihat Settings.MDCP_BROWSER_RESTART_INTERVAL)."""
    # 1) Klaim tiap file - pindah ke folder "processing" SEBELUM didownload,
    # supaya kalau worker mati di tengah jalan, file ini kelihatan "lagi
    # diproses" (bukan antrian baru) saat worker start lagi.
    claimed: list[dict] = []
    for f in files:
        try:
            await client.move_file(f["id"], Settings.MDCP_FOLDER_PROCESSING_RANDOM)
            claimed.append(f)
        except Exception as e:
            # except Exception (bukan cuma MdcpError) - kalau tidak, 1 file
            # yang gagal diklaim karena error koneksi mentah (bukan status
            # HTTP error dari MdcpError) bikin exception ini lolos dari loop
            # for INI SELURUHNYA, membatalkan klaim SISA file lain di batch
            # yang sama (belum sempat dicoba sama sekali) - bukan cuma file
            # ini yang dilewati seperti pesannya bilang.
            log.error(
                "Gagal klaim file %s (%s): %s - dilewati, dicoba lagi putaran berikutnya",
                f["id"], f.get("name"), e,
            )

    # 2) Download tiap file, SIMPAN DULU ke lokal (data/accounts-random/...)
    # - begitu tersimpan di disk lokal, langsung confirm + HAPUS dari MDCP
    # (MDCP cepat bersih, tidak numpuk nunggu proses login kelar). Salinan
    # lokal ini sekaligus JADI sumber buat diproses di langkah 3 - bukan
    # langkah "backup" terpisah.
    local_files: list[str] = []
    all_accounts: list[Account] = []

    for f in claimed:
        file_id, name = f["id"], f.get("name", f["id"])
        try:
            content, transfer_id = await client.download_file(file_id)
        except Exception as e:
            log.error(
                "Gagal download file %s (%s): %s - dibiarkan di folder '%s' buat dicek manual",
                file_id, name, e, Settings.MDCP_FOLDER_PROCESSING_RANDOM,
            )
            continue

        text = content.decode("utf-8", errors="replace")
        local_path = _local_path(file_id, name)
        try:
            os.makedirs(_ACCOUNTS_DIR, exist_ok=True)
            with open(local_path, "w", encoding="utf-8") as fp:
                fp.write(text)
        except OSError as e:
            log.error(
                "Gagal simpan file %s (%s) ke lokal: %s - file DIBIARKAN di MDCP (belum dihapus), dicoba lagi nanti",
                file_id, name, e,
            )
            continue
        _add_pending(local_path)

        # Isinya sudah aman di disk lokal - sekarang baru boleh hapus dari MDCP.
        try:
            await client.confirm_transfer(transfer_id, content)
            await client.delete_file(file_id)
        except Exception as e:
            # except Exception (bukan cuma MdcpError) - sama alasannya
            # seperti di loop klaim di atas: error koneksi mentah di sini
            # dulu bisa lolos dari loop for INI SELURUHNYA, membatalkan
            # proses file-file LAIN di batch yang sama (yang sudah
            # kelanjur didownload & disimpan lokal, tapi belum sempat
            # di-parse jadi akun - lihat lanjutan kode di bawah).
            log.error(
                "Gagal confirm/hapus file %s di MDCP: %s - file tetap ada di folder '%s' "
                "(salinan lokal %s tetap diproses seperti biasa)",
                file_id, e, Settings.MDCP_FOLDER_PROCESSING_RANDOM, local_path,
            )

        accounts = _parse_extracted_content(text, name)
        fresh, skipped = [], 0
        for acc in accounts:
            if ledger.is_processed(acc):
                skipped += 1
            else:
                fresh.append(acc)

        log.info(
            "%s: %d akun baru%s.",
            name, len(fresh),
            f" ({skipped} dilewati, duplikat)" if skipped else "",
        )
        local_files.append(local_path)
        all_accounts.extend(fresh)

    # 3) Proses semua akun baru dari batch ini sekaligus (satu browser
    # dipakai bareng, konkurensi diatur Settings.MAX_PARALLEL).
    if all_accounts:
        await process_accounts(browser, all_accounts, writer, progress, ledger, banned, recorder)
        if banned.enabled:  # tarik lagi begitu batch (gabungan file) ini selesai
            await banned.sync()
    else:
        log.info("Tidak ada akun baru di batch ini (semua duplikat atau file gagal dibaca).")

    # 4) Semua akun di tiap file lokal sudah selesai dicoba (apapun
    # hasilnya, sudah tercatat di ledger) - file lokalnya sudah tidak
    # dibutuhkan lagi, hapus.
    for local_path in local_files:
        try:
            os.remove(local_path)
        except OSError as e:
            log.debug("Gagal hapus file lokal %s: %s", local_path, e)
        _remove_pending(local_path)

    return len(all_accounts)


async def run_worker() -> None:
    client = MdcpClient()
    ledger = ProcessedLedger()
    banned = BannedHostingList()
    recorder = UrlRandomRecorder()
    browser = BrowserManager()
    await browser.start()
    writer = ResultWriter()
    progress = Progress()
    # Hitungan akun KUMULATIF sejak Chrome ini dibuka (reset tiap kali
    # Chrome di-restart) - lihat Settings.MDCP_BROWSER_RESTART_INTERVAL.
    accounts_since_restart = 0
    # Kapan terakhir banned.sync() dipanggil - ini FALLBACK timer saja;
    # trigger UTAMA-nya tiap 1 batch/file selesai diproses (lihat
    # _recover_leftover_files()/_process_batch()). Timer ini jaga-jaga
    # kalau kebetulan lama tidak ada file baru masuk antrian sama sekali
    # (jadi trigger per-batch itu juga lama tidak kepanggil).
    last_banned_sync = 0.0
    try:
        log.info(
            "Worker MDCP Random aktif - antrian '%s', batch %d file, poll %ds.",
            Settings.MDCP_FOLDER_QUEUE_RANDOM, Settings.MDCP_BATCH_SIZE, Settings.MDCP_POLL_INTERVAL,
        )
        if Settings.MDCP_BROWSER_RESTART_INTERVAL > 0:
            log.info(
                "Chrome bakal di-restart otomatis tiap %d akun diproses (safety net anti numpuk proses).",
                Settings.MDCP_BROWSER_RESTART_INTERVAL,
            )
        if banned.enabled:
            await banned.sync()
            last_banned_sync = time.monotonic()
        await _recover_leftover_files(browser, writer, progress, ledger, banned, recorder)
        while True:
            if (
                banned.enabled
                and time.monotonic() - last_banned_sync >= Settings.MDCP_BANNED_HOSTING_POLL_INTERVAL
            ):
                await banned.sync()
                last_banned_sync = time.monotonic()

            try:
                files = await client.list_files(
                    Settings.MDCP_CATEGORY, Settings.MDCP_FOLDER_QUEUE_RANDOM, Settings.MDCP_BATCH_SIZE,
                )
            except Exception as e:
                # SENGAJA except Exception (bukan cuma MdcpError) - MdcpError
                # cuma dibuat buat status HTTP >= 400 (lihat core/mdcp_client.py),
                # TIDAK mencakup error koneksi mentah dari httpx (timeout,
                # connection reset, server tutup koneksi idle di tengah,
                # proxy/server balas body kosong/rusak sehingga .json() gagal
                # parse, dll) - error-error INI justru paling mungkin terjadi
                # kalau worker jalan 24/7 tanpa diawasi. Dulu kalau ini
                # kejadian, worker BERHENTI PERMANEN SELAMANYA (bukan cuma
                # skip 1 putaran) - padahal justru worker 24/7 ini yang
                # PALING butuh tahan banting terhadap gangguan jaringan
                # sesaat.
                log.error("Gagal ambil daftar file dari MDCP: %s", e, exc_info=True)
                await asyncio.sleep(Settings.MDCP_POLL_INTERVAL)
                continue

            if not files:
                log.debug("Antrian '%s' kosong, tidur %ds...", Settings.MDCP_FOLDER_QUEUE_RANDOM, Settings.MDCP_POLL_INTERVAL)
                await asyncio.sleep(Settings.MDCP_POLL_INTERVAL)
                continue

            log.info("Ambil %d file dari antrian '%s'.", len(files), Settings.MDCP_FOLDER_QUEUE_RANDOM)
            try:
                processed = await _process_batch(client, ledger, browser, writer, progress, files, banned, recorder)
            except Exception as e:
                # _process_batch() SEBELUMNYA tidak dibungkus try/except SAMA
                # SEKALI di sini - exception apa pun yang lolos dari dalamnya
                # (termasuk error jaringan MDCP pertengahan batch) langsung
                # mematikan worker 24/7 ini selamanya. Sekarang: dicatat
                # jelas, lanjut ke putaran berikutnya (file yang belum sempat
                # di-download tetap aman di antrian MDCP buat dicoba lagi).
                log.error(
                    "Batch gagal diproses (error tak terduga, worker TETAP lanjut): %s",
                    e, exc_info=True,
                )
                await asyncio.sleep(Settings.MDCP_POLL_INTERVAL)
                continue
            writer.log_summary()
            cleanup_screenshot_tmp()

            accounts_since_restart += processed
            if (
                Settings.MDCP_BROWSER_RESTART_INTERVAL > 0
                and accounts_since_restart >= Settings.MDCP_BROWSER_RESTART_INTERVAL
            ):
                log.info(
                    "Sudah %d akun diproses sejak Chrome terakhir dibuka - restart Chrome dulu...",
                    accounts_since_restart,
                )
                await browser.close()
                browser = BrowserManager()
                await browser.start()
                accounts_since_restart = 0
    finally:
        await writer.close()
        await banned.close()
        await recorder.close()
        await browser.close()
        await client.close()


def main():
    log.info("=" * 50)
    log.info("HOST-RANDOM - Worker MDCP Random (24/7) - Mulai")
    log.info("=" * 50)

    loop = asyncio.new_event_loop()

    def _shutdown_signal():
        log.info("Sinyal shutdown diterima, membersihkan...")
        for task in asyncio.all_tasks(loop):
            task.cancel()

    # SIGBREAK cuma ada di Windows - supaya bisa minta shutdown rapi
    # (sama persis seperti Ctrl+C) dari proses luar yang mengontrol
    # proses ini, bukan terminate() paksa yang bisa ninggalin Chrome
    # jadi proses yatim.
    sigs = [signal.SIGINT, signal.SIGTERM]
    if hasattr(signal, "SIGBREAK"):
        sigs.append(signal.SIGBREAK)

    for sig in sigs:
        try:
            loop.add_signal_handler(sig, _shutdown_signal)
        except NotImplementedError:
            signal.signal(sig, lambda *_: _shutdown_signal())

    try:
        loop.run_until_complete(run_worker())
    except (asyncio.CancelledError, KeyboardInterrupt):
        log.info("Worker dihentikan.")
    except Exception as e:
        log.error("Error tidak terduga, worker berhenti: %s", e, exc_info=True)
    finally:
        try:
            pending = asyncio.all_tasks(loop)
            if pending:
                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        except Exception:
            pass
        loop.close()

    log.info("=" * 50)
    log.info("Worker MDCP Random berhenti.")
    log.info("=" * 50)


if __name__ == "__main__":
    main()
