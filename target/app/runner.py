"""Orkestrasi utama: continuous mode checker."""

import asyncio
import os
import random
import subprocess
import sys
import time

from colorama import Fore, Style, init
from playwright.async_api import async_playwright

from app.banned_hosting import BannedHostingList
from app.checker import process_target
from app.config import (
    BROWSER_ARGS,
    DATA_TELE_DIR,
    HEADLESS,
    HOST_FILE,
    IDLE_SLEEP_SECONDS,
    MDCP_BANNED_HOSTING_POLL_INTERVAL,
    MDCP_HOST_FORMATTED_POLL_INTERVAL,
    MDCP_POLL_INTERVAL,
    SEMAPHORE_LIMIT,
    TIMEOUT_MS,
    load_whmcs_keywords,
    mdcp_configured,
    mdcp_host_formatted_configured,
)
from app.host_formatted_sync import sync_host_formatted
from app.loaders import (
    collect_tasks,
    ensure_log_dir,
    load_checked_accounts,
    load_targets,
)
from app.mdcp_runner import cleanup_local_batch, pull_mdcp_batch
from app import state
from app.state import init_whmcs_saved_urls, reset_round_counters
from app.whmcs import check_whmcs_admin

init(autoreset=True)


def _cleanup_stray_chromium() -> None:
    """Kill leftover Chromium processes yang bisa bikin hang."""
    if sys.platform == "win32":
        try:
            # Windows: taskkill chrome/chromium processes
            subprocess.run(
                ["taskkill", "/F", "/IM", "chrome.exe"],
                capture_output=True,
                timeout=5
            )
            subprocess.run(
                ["taskkill", "/F", "/IM", "chromium.exe"],
                capture_output=True,
                timeout=5
            )
        except Exception as e:
            # Silent fail - tidak critical
            pass
    else:
        try:
            # Unix: pkill chrome/chromium
            subprocess.run(["pkill", "-9", "chrome"], capture_output=True, timeout=5)
            subprocess.run(["pkill", "-9", "chromium"], capture_output=True, timeout=5)
        except Exception:
            pass


async def main() -> None:
    print(Fore.CYAN + "[*] Memulai Continuous Mode untuk Checker...")

    init_whmcs_saved_urls()
    whmcs_keywords = load_whmcs_keywords()

    ensure_log_dir()
    checked_accounts = load_checked_accounts()
    sem = asyncio.Semaphore(SEMAPHORE_LIMIT)
    banned = BannedHostingList()
    # Fallback timer saja (bukan jadwal presisi) - 0.0 supaya sync pertama
    # SELALU langsung jalan begitu loop dimulai, tidak nunggu interval
    # penuh dulu. Sama pola dengan random/worker.py::last_banned_sync.
    last_host_formatted_sync = 0.0
    last_banned_sync = 0.0

    while True:
        # Bersihkan Chromium stray processes sebelum run baru
        _cleanup_stray_chromium()

        mdcp_batch_paths: list[str] = []
        if mdcp_configured():
            try:
                mdcp_batch_paths = await asyncio.wait_for(
                    asyncio.to_thread(pull_mdcp_batch),
                    timeout=30.0
                )
            except asyncio.TimeoutError:
                print(Fore.YELLOW + "[!] MDCP: timeout saat pull batch — skip dan lanjut...")
            except Exception as e:
                print(Fore.YELLOW + f"[!] MDCP: error pull batch ({e}) — skip dan lanjut...")

            if not mdcp_batch_paths:
                print(Fore.YELLOW + f"[!] MDCP: antrian kosong — menunggu {MDCP_POLL_INTERVAL}s...")
                await asyncio.sleep(MDCP_POLL_INTERVAL)
                continue

        if mdcp_host_formatted_configured() and (
            time.monotonic() - last_host_formatted_sync >= MDCP_HOST_FORMATTED_POLL_INTERVAL
        ):
            try:
                await asyncio.wait_for(
                    asyncio.to_thread(sync_host_formatted),
                    timeout=30.0
                )
                last_host_formatted_sync = time.monotonic()
            except asyncio.TimeoutError:
                print(Fore.YELLOW + "[!] host_formatted_sync: timeout — skip sampai interval berikutnya...")
            except Exception as e:
                print(Fore.YELLOW + f"[!] host_formatted_sync: error ({e}) — skip...")

        if banned.enabled and (
            time.monotonic() - last_banned_sync >= MDCP_BANNED_HOSTING_POLL_INTERVAL
        ):
            try:
                await asyncio.wait_for(
                    asyncio.to_thread(banned.sync),
                    timeout=30.0
                )
                last_banned_sync = time.monotonic()
            except asyncio.TimeoutError:
                print(Fore.YELLOW + "[!] banned_hosting_sync: timeout — skip sampai interval berikutnya...")
            except Exception as e:
                print(Fore.YELLOW + f"[!] banned_hosting_sync: error ({e}) — skip...")

        try:
            if not os.path.exists(HOST_FILE):
                print(Fore.YELLOW + f"[!] {HOST_FILE} belum ada — menunggu...")
                await asyncio.sleep(IDLE_SLEEP_SECONDS)
                continue

            if not os.path.exists(DATA_TELE_DIR):
                os.makedirs(DATA_TELE_DIR, exist_ok=True)

            targets = load_targets()
            if not targets:
                print(Fore.YELLOW + f"[!] {HOST_FILE} kosong/tidak ada target — menunggu...")
                await asyncio.sleep(IDLE_SLEEP_SECONDS)
                continue

            tasks_to_run, whmcs_check_urls = collect_tasks(
                targets, checked_accounts, whmcs_keywords, banned=banned
            )

            if not tasks_to_run and not whmcs_check_urls:
                print(
                    Fore.YELLOW
                    + f"[!] {len(targets)} target dimuat, tapi 0 kredensial baru cocok di {DATA_TELE_DIR} — menunggu data baru..."
                )
                await asyncio.sleep(IDLE_SLEEP_SECONDS)
                continue

            random.shuffle(tasks_to_run)
            reset_round_counters(len(tasks_to_run))

            if tasks_to_run:
                print(Fore.CYAN + Style.BRIGHT + "\n" + "=" * 60)
                print(Fore.CYAN + Style.BRIGHT + f"  DITEMUKAN {state.total_tasks} DATA LOGIN BARU")
                if whmcs_check_urls:
                    print(
                        Fore.MAGENTA
                        + Style.BRIGHT
                        + f"  + {len(whmcs_check_urls)} URL WHMCS ADMIN UNTUK DICEK"
                    )
                print(
                    Fore.CYAN
                    + Style.BRIGHT
                    + f"  Paralel: {SEMAPHORE_LIMIT} task | Timeout: {TIMEOUT_MS // 1000}s"
                )
                print(Fore.CYAN + Style.BRIGHT + "=" * 60 + "\n")
            elif whmcs_check_urls:
                print(
                    Fore.MAGENTA
                    + Style.BRIGHT
                    + f"\n  {len(whmcs_check_urls)} URL WHMCS ADMIN UNTUK DICEK\n"
                )

            browser = None
            try:
                async with async_playwright() as p:
                    # Timeout untuk launch browser - jika lebih dari 30s, skip
                    browser = await asyncio.wait_for(
                        p.chromium.launch(headless=HEADLESS, args=BROWSER_ARGS),
                        timeout=30.0
                    )

                    tasks = []
                    for domain, admin_url, whmcs_user, whmcs_pass in whmcs_check_urls:
                        tasks.append(
                            check_whmcs_admin(
                                browser, domain, admin_url, whmcs_user, whmcs_pass, sem
                            )
                        )
                    for domain, url, username, password in tasks_to_run:
                        tasks.append(
                            process_target(
                                browser, domain, url, username, password, sem, checked_accounts
                            )
                        )

                    # Timeout untuk seluruh gather - jika task melebihi ini, cancel semuanya
                    num_tasks = len(tasks_to_run) + len(whmcs_check_urls)
                    await asyncio.wait_for(asyncio.gather(*tasks), timeout=TIMEOUT_MS * num_tasks / 1000 + 60)

                    # Timeout untuk close browser
                    await asyncio.wait_for(browser.close(), timeout=10.0)

                print(Fore.CYAN + Style.BRIGHT + "\n" + "=" * 60)
                print(
                    Fore.GREEN
                    + Style.BRIGHT
                    + f"  SELESAI! {state.total_tasks} akun dicek | {state.screenshot_counter} tersimpan"
                )
                print(Fore.CYAN + Style.BRIGHT + "=" * 60 + "\n")
            except asyncio.TimeoutError:
                print(Fore.RED + "[!] ⏱️  Timeout saat menjalankan tasks. Browser ditutup paksa...")
                if browser:
                    try:
                        await asyncio.wait_for(browser.close(), timeout=5.0)
                    except (asyncio.TimeoutError, Exception):
                        pass
            except Exception as e:
                print(Fore.RED + f"[!] Error saat menjalankan browser: {e}")
                if browser:
                    try:
                        await asyncio.wait_for(browser.close(), timeout=5.0)
                    except (asyncio.TimeoutError, Exception):
                        pass
        finally:
            # Batch MDCP (kalau ada) SELALU dibersihkan di sini - baru setelah
            # semua akun di dalamnya selesai diproses (atau dilewati karena
            # HOST_FILE/target belum siap) - supaya tidak ditarik ulang terus-
            # menerus di putaran berikutnya.
            if mdcp_batch_paths:
                try:
                    await asyncio.wait_for(
                        asyncio.to_thread(cleanup_local_batch, mdcp_batch_paths),
                        timeout=15.0
                    )
                except asyncio.TimeoutError:
                    print(Fore.YELLOW + "[!] cleanup_local_batch: timeout — files mungkin tidak terhapus")
                except Exception as e:
                    print(Fore.YELLOW + f"[!] cleanup_local_batch: error ({e}) — files mungkin tidak terhapus")

        await asyncio.sleep(IDLE_SLEEP_SECONDS)


def run() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print(Fore.RED + "\n[!] Script dihentikan secara paksa oleh pengguna.")
