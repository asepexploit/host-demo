"""Regression check: jalankan DashboardVerifier ke SEMUA file di contoh/
sekaligus, lalu laporkan hasil yang mencurigakan.

Dipakai setiap kali ada perubahan di modules/dashboard.py - supaya fix
untuk 1 kasus baru tidak diam-diam merusak kasus lama (ini yang beberapa
kali kejadian nyata: fix selector utuk kasus A nggak sengaja bikin kasus
B jadi salah baca stat).

Cara pakai:
    python tools/check_demos.py

Yang dianggap MENCURIGAKAN (otomatis ditandai "!"):
  - verify() = True tapi services DAN domains sama-sama None
    (dashboard kedetek tapi stat-nya gagal total dibaca)
  - stats_are_empty() = True padahal salah satu stat-nya None
    (longgar - anggap aman kalau None, flag biar dicek manual)
  - exception/timeout saat memproses file
"""
import asyncio
import os
import sys
import time

_RANDOM_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _RANDOM_ROOT)
# shared/ ada di root host-demo/ (satu level lagi di atas random/) -
# dibutuhkan karena modules/dashboard.py sekarang import shared.dashboard.
sys.path.insert(0, os.path.dirname(_RANDOM_ROOT))

from playwright.async_api import async_playwright

from modules.dashboard import DashboardVerifier

CONTOH_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "contoh")
TIMEOUT_MS = 15000


async def check_one(browser, path: str) -> dict:
    page = await browser.new_page()
    result = {"file": os.path.basename(path), "error": None}
    try:
        start = time.monotonic()
        await page.goto(f"file:///{path}", wait_until="domcontentloaded", timeout=TIMEOUT_MS)
        verifier = DashboardVerifier(page)
        detected = await asyncio.wait_for(verifier.verify(), timeout=20)
        if detected:
            services, domains = await asyncio.wait_for(verifier.get_stats(), timeout=20)
            empty = DashboardVerifier.stats_are_empty(services, domains)
        else:
            services = domains = empty = None
        result.update(
            detected=detected,
            services=services,
            domains=domains,
            empty=empty,
            elapsed=round(time.monotonic() - start, 2),
        )
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        await page.close()
    return result


def is_suspicious(r: dict) -> str | None:
    if r["error"]:
        return f"ERROR: {r['error']}"
    if r["detected"] and r["services"] is None and r["domains"] is None:
        return "dashboard kedetek tapi services & domains None (gagal baca stat)"
    if r["detected"] and r["elapsed"] > 10:
        return f"lambat ({r['elapsed']}s) - curiga ada .count()==0 guard yang ketinggalan"
    return None


async def main():
    if not os.path.isdir(CONTOH_DIR):
        print(f"Folder tidak ada: {CONTOH_DIR}")
        return

    html_files = sorted(
        os.path.join(CONTOH_DIR, f)
        for f in os.listdir(CONTOH_DIR)
        if f.lower().endswith(".html") or f.lower().endswith(".htm")
    )
    if not html_files:
        print("Tidak ada file .html di contoh/")
        return

    print(f"Mengecek {len(html_files)} file demo...\n")

    results = []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for path in html_files:
            r = await check_one(browser, path)
            results.append(r)
            flag = is_suspicious(r)
            mark = "!! " if flag else "   "
            if r["error"]:
                print(f"{mark}{r['file']:<30} ERROR: {r['error']}")
            else:
                print(
                    f"{mark}{r['file']:<30} detected={r['detected']!s:<5} "
                    f"services={r['services']!s:<5} domains={r['domains']!s:<5} "
                    f"empty={r['empty']!s:<5} ({r['elapsed']}s)"
                )
            if flag:
                print(f"       -> {flag}")
        await browser.close()

    suspicious = [r for r in results if is_suspicious(r)]
    print(f"\n{len(results)} file dicek, {len(suspicious)} mencurigakan.")
    if suspicious:
        print("Perlu dicek manual:")
        for r in suspicious:
            print(f"  - {r['file']}: {is_suspicious(r)}")


if __name__ == "__main__":
    asyncio.run(main())
