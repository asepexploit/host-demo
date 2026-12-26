import asyncio
import os
import signal
import sys

# shared/ ada di root host-demo/ (sejajar dengan target/ dan random/) -
# tambahkan ke sys.path supaya "from shared.xxx import yyy" (dipakai
# modules/dashboard.py) bisa di-resolve walau script ini dijalankan
# dengan cwd di dalam random/. Lihat PROSES.md.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    Settings,
    list_account_files,
    load_account_file,
    delete_account_file,
    UrlRandomRecorder,
)
from core import BrowserManager
from core.banned_hosting import BannedHostingList
from core.pipeline import ResultWriter, Progress, process_accounts, cleanup_screenshot_tmp
from utils import setup_logger

log = setup_logger()


def _collect_results(done, results: dict[str, bool]):
    for item in done:
        if isinstance(item, BaseException):
            log.error("Task error: %s", item)
        else:
            account, status = item
            label = f"{account.username}@{account.url}"
            results[label] = status != "failed"


async def _run_all(
    browser: BrowserManager, writer: ResultWriter, progress: Progress, banned: BannedHostingList,
    recorder: UrlRandomRecorder,
) -> dict[str, bool]:
    """Proses SATU FILE .txt PENUH dulu (semua akunnya), baru kalau sudah
    selesai semua file itu DIHAPUS, lanjut ke file berikutnya - bukan
    digabung-acak semua file sekaligus. Supaya run berikutnya tidak
    mengulang akun yang sudah pernah dicoba."""
    files = list_account_files()
    if not files:
        log.error("Tidak ada akun (cek data/accounts-random/*.txt)")
        return {}

    results: dict[str, bool] = {}
    for path in files:
        accounts = load_account_file(path)
        if not accounts:
            log.warning("%s tidak ada akun valid, dilewati (tidak dihapus).", path)
            continue

        log.info("Proses %s (%d akun)...", path, len(accounts))
        done = await process_accounts(browser, accounts, writer, progress, banned=banned, recorder=recorder)
        _collect_results(done, results)
        delete_account_file(path)
        # Claim lagi daftar banned begitu 1 file SELESAI - bukan cuma
        # sekali di awal run(). Supaya domain yang baru masuk ke MDCP
        # (selagi file-file lain masih diproses) langsung ikut berlaku
        # buat file BERIKUTNYA, tanpa perlu tunggu proses ini restart.
        if banned.enabled:
            await banned.sync()
    return results


async def run() -> dict[str, bool]:
    browser = BrowserManager()
    await browser.start()
    writer = None
    banned = BannedHostingList()
    recorder = UrlRandomRecorder()
    try:
        writer = ResultWriter()
        progress = Progress()

        if banned.enabled:
            await banned.sync()

        results = await _run_all(browser, writer, progress, banned, recorder)
        writer.log_summary()
        cleanup_screenshot_tmp()

        if Settings.DEBUG:
            log.info("DEBUG aktif - browser dibiarkan terbuka untuk inspeksi manual.")
            log.info("Tekan ENTER di terminal ini untuk menutup browser dan keluar...")
            await asyncio.get_event_loop().run_in_executor(None, input)

        return results
    finally:
        # WAJIB finally: kalau tidak, exception/cancel (mis. Ctrl+C) di atas
        # bikin koneksi httpx TableResultClient/BannedHostingList/proses
        # Chromium tidak pernah ditutup rapi.
        if writer is not None:
            await writer.close()
        await banned.close()
        await recorder.close()
        await browser.close()


def main():
    log.info("=" * 50)
    log.info("HOST-RANDOM - Auto Login (Mode Random) - Mulai")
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
        results = loop.run_until_complete(run())
    except (asyncio.CancelledError, KeyboardInterrupt):
        log.info("Proses dibatalkan.")
        results = {}
    except Exception as e:
        log.error("Error tidak terduga: %s", e, exc_info=True)
        results = {}
    finally:
        try:
            pending = asyncio.all_tasks(loop)
            if pending:
                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        except Exception:
            pass
        loop.close()

    log.info("=" * 50)
    total = len(results)
    berhasil = sum(1 for v in results.values() if v)
    gagal = total - berhasil
    log.info("HASIL: %d berhasil, %d gagal dari %d akun", berhasil, gagal, total)
    log.info("=" * 50)

    sys.exit(0 if gagal == 0 and total > 0 else 1)


if __name__ == "__main__":
    main()
