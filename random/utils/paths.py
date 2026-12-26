"""Titik pusat semua path proyek - satu sumber kebenaran supaya setiap
modul (logger, settings, accounts, dll) sepakat soal di mana data,
config, dan log sebenarnya berada, tidak peduli dari direktori mana
`python main.py`/`worker.py`/`gui_app.py` itu dijalankan."""
import os

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_DIR = os.path.join(APP_DIR, "data")
LOGS_DIR = os.path.join(APP_DIR, "logs")
ENV_PATH = os.path.join(APP_DIR, ".env")
CONFIG_DIR = os.path.join(APP_DIR, "config")
