"""
Datahost — Hosting Login Checker

Entry point. Jalankan dengan:
    python datahost.py
"""

import os
import sys

# shared/ ada di root host-demo/ (sejajar dengan target/ dan random/) -
# tambahkan ke sys.path supaya "from shared.xxx import yyy" bisa di-resolve
# walau script ini dijalankan dengan cwd di dalam target/. Lihat PROSES.md.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.runner import run

if __name__ == "__main__":
    run()
