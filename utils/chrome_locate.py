"""Lokasi Chrome asli - dipakai core/browser.py (jalankan Chrome) DAN
gui/bootstrap.py (cek perlu auto-install atau tidak), biar daftar lokasi
yang dicek selalu konsisten di 1 tempat."""
import os

from config import Settings

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/opt/google/chrome/google-chrome",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_chrome_path() -> str | None:
    """Return path chrome.exe kalau ketemu, None kalau tidak. TIDAK raise -
    beda dari versi di core/browser.py yang raise FileNotFoundError (itu
    dipakai pas beneran mau jalankan Chrome; ini dipakai cuma buat CEK
    ada/tidaknya, mis. oleh gui/bootstrap.py)."""
    if Settings.CHROME_PATH and os.path.isfile(Settings.CHROME_PATH):
        return Settings.CHROME_PATH
    for path in CHROME_CANDIDATES:
        if path and os.path.isfile(path):
            return path
    return None
