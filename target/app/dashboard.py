"""Deteksi dashboard & stat Services/Domains - implementasi canonical
sudah pindah ke shared/dashboard.py (dipakai bersama random/, lihat
PROSES.md). File ini cuma re-export supaya `from app.dashboard import
...` yang sudah ada di checker.py tidak perlu diubah."""

from shared.dashboard import (  # noqa: F401
    DashboardStats,
    detect_dashboard_stats,
    has_generic_dashboard_stats,
)
