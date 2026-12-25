import atexit
import logging
import os
import re
import sys
from datetime import datetime

from utils.paths import LOGS_DIR

_logger: logging.Logger | None = None

_COLORS = {
    logging.DEBUG: "\033[90m",     # abu-abu
    logging.INFO: "\033[36m",      # cyan
    logging.WARNING: "\033[33m",   # kuning
    logging.ERROR: "\033[31m",     # merah
    logging.CRITICAL: "\033[41m",  # background merah
}
_RESET = "\033[0m"
_ANSI_RE = re.compile(r"\033\[[0-9;]*m")


class ColorFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        color = _COLORS.get(record.levelno, "")
        message = super().format(record)
        return f"{color}{message}{_RESET}" if color else message


class PlainFormatter(logging.Formatter):
    """Sama seperti Formatter biasa, tapi buang kode warna ANSI yang
    kadang sudah ditempel langsung di teks pesan (mis. status per akun
    di core/pipeline.py::Progress) - supaya file log tetap teks bersih,
    bukan cuma console yang berwarna."""

    def format(self, record: logging.LogRecord) -> str:
        return _ANSI_RE.sub("", super().format(record))


def _enable_ansi_on_windows():
    if os.name == "nt":
        os.system("")  # trik: mengaktifkan ANSI/VT100 di cmd.exe & PowerShell lama


def _force_line_buffered_stdout():
    """Begitu main.py/worker.py dijalankan lewat GUI (gui/process_runner.py,
    output-nya dialirkan lewat pipe, bukan terminal asli), Python otomatis
    pakai mode 'full buffering' buat stdout - semua baris log ditahan dan
    baru benar2 terkirim sekaligus saat buffer penuh ATAU proses keluar.
    Akibatnya panel 'Log Aktivitas' di GUI kelihatan kosong sepanjang
    proses jalan, baru muncul semua sekaligus di akhir.

    reconfigure(line_buffering=True) paksa flush tiap baris baru
    (newline), sama seperti kalau jalan di terminal asli."""
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(line_buffering=True)
        except (ValueError, OSError):
            pass


def setup_logger(name: str = "host-random") -> logging.Logger:
    global _logger
    if _logger is not None:
        return _logger

    from config.settings import Settings

    _enable_ansi_on_windows()
    _force_line_buffered_stdout()

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG if Settings.DEBUG else logging.INFO)

    plain_formatter = PlainFormatter(
        "[%(asctime)s] %(levelname)-8s %(message)s",
        datefmt="%H:%M:%S",
    )
    color_formatter = ColorFormatter(
        "[%(asctime)s] %(levelname)-8s %(message)s",
        datefmt="%H:%M:%S",
    )

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.DEBUG if Settings.DEBUG else logging.INFO)
    console.setFormatter(color_formatter)
    logger.addHandler(console)

    os.makedirs(LOGS_DIR, exist_ok=True)
    log_file = os.path.join(LOGS_DIR, f"{datetime.now():%Y-%m-%d}.log")

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG if Settings.DEBUG else logging.INFO)
    file_handler.setFormatter(plain_formatter)
    logger.addHandler(file_handler)

    # File KHUSUS error - cuma level WARNING ke atas (gagal buka tab, error
    # tak terduga, timeout total, dll), BUKAN baris INFO rutin. Supaya
    # setelah run selesai, bisa langsung buka 1 file pendek ini buat lihat
    # SEMUA yang bermasalah, tanpa harus nyaring dari ratusan baris log biasa.
    error_log_file = os.path.join(LOGS_DIR, f"error-{datetime.now():%Y-%m-%d}.txt")
    error_handler = logging.FileHandler(error_log_file, encoding="utf-8")
    error_handler.setLevel(logging.WARNING)
    error_handler.setFormatter(plain_formatter)
    logger.addHandler(error_handler)

    # Logger internal "asyncio" bawaan Python TIDAK dikonfigurasi sendiri -
    # begitu Chrome ditutup paksa sementara koneksi CDP masih ada sisa data
    # yang lagi ditulis, asyncio nyoba kirim ke socket yang sudah putus dan
    # nge-warning "socket.send() raised exception." berkali-kali. Noise
    # kosmetik murni (koneksi SUDAH putus itu memang disengaja saat taskkill
    # Chrome) - bukan indikasi ada yang rusak, jadi disenyapkan di level WARNING.
    logging.getLogger("asyncio").setLevel(logging.ERROR)

    atexit.register(_shutdown, logger)
    _logger = logger
    return logger


def _shutdown(logger: logging.Logger):
    for handler in logger.handlers[:]:
        handler.close()
        logger.removeHandler(handler)
