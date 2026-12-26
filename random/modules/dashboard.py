import asyncio

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from config import Settings
from shared.dashboard import detect_dashboard_stats
from shared.selectors import DASHBOARD_GATE_SELECTORS
from utils import setup_logger

log = setup_logger()


class DashboardVerifier:
    """verify() (gerbang cepat "layak dicoba dibaca atau tidak") dan
    get_stats() (baca angka) DUA-DUANYA sekarang pakai shared/ (canonical,
    dipakai bersama target/, lihat PROSES.md) - sebelumnya verify() pakai
    daftar sendiri dari config/dashboard.json random/, terpisah dari
    shared/, dan bisa ketinggalan sinkron (nyata kejadian: selector baru
    yang ditambah ke shared/ tidak otomatis ikut ke JSON itu). Sekarang
    cuma ada 1 sumber kebenaran, tidak perlu lagi port manual."""

    def __init__(self, page: Page):
        self.page = page

    async def _check_selector(self, selector: str) -> tuple[str, bool, int]:
        # SENGAJA tidak ada try/except di sini - .count() Playwright TIDAK
        # PERNAH raise buat selector yang memang tidak ada di halaman (itu
        # normal, hasilnya count=0). Satu-satunya cara ini bisa raise
        # adalah page/context yang sudah rusak (driver mati, dll) - exception
        # itu WAJIB kelihatan di verify() di bawah, BUKAN ditelan diam-diam
        # jadi "selector tidak ditemukan" biasa.
        count = await self.page.locator(selector).count()
        return selector, count > 0, count

    async def verify(self) -> bool:
        log.debug("Memverifikasi dashboard...")

        # Halaman kemungkinan baru saja redirect setelah submit - kasih
        # kesempatan singkat untuk settle, resolve cepat kalau sudah selesai.
        try:
            await self.page.wait_for_load_state(
                "domcontentloaded", timeout=Settings.FORM_TIMEOUT
            )
        except PlaywrightTimeout:
            pass

        tasks = [
            self._check_selector(sel)
            for sel in DASHBOARD_GATE_SELECTORS
        ]
        # return_exceptions=True - kalau page/context rusak di tengah
        # verifikasi, SEMUA/sebagian _check_selector() bisa raise (lihat
        # komentar di _check_selector). Dideteksi & diteruskan ke atas di
        # bawah, bukan dibiarkan bikin asyncio.gather() mentah-mentah
        # meledak lalu meninggalkan task lain yang masih jalan di belakang.
        results = await asyncio.gather(*tasks, return_exceptions=True)

        errors = [r for r in results if isinstance(r, BaseException)]
        if errors and len(errors) == len(results):
            # SEMUA pengecekan gagal dengan exception (bukan cuma "tidak
            # ketemu" biasa) - ini tanda kuat page/context sudah rusak total,
            # BUKAN dashboard yang memang tidak ada. Lempar balik ke caller
            # (core/pipeline.py) supaya ditangani dengan benar (restart
            # otomatis kalau driver mati, atau ditandai gagal dengan jelas) -
            # BUKAN disangka "dashboard tidak terdeteksi" lalu lolos jadi
            # "success_sepertinya".
            raise errors[0]

        found_count = 0
        for r in results:
            if isinstance(r, BaseException):
                log.warning("Gagal cek selector dashboard (page bermasalah?): %s", r)
                continue
            selector, found, count = r
            if found:
                log.debug("  [OK] '%s' ditemukan (%d elemen)", selector, count)
                found_count += 1
            else:
                log.debug("  [GAGAL] '%s' tidak ditemukan", selector)

        if found_count > 0:
            log.debug(
                "Dashboard terdeteksi (%d/%d indikator).",
                found_count, len(DASHBOARD_GATE_SELECTORS),
            )
            return True

        log.debug("Tidak ada indikator dashboard yang terdeteksi.")
        return False

    async def get_stats(self) -> tuple[int | None, int | None]:
        """Ambil angka Services & Domains sekali jalan - dipakai pipeline.py
        buat log baris 'WHMCS -> S=.. D=..' (gaya otomation-host) SEBELUM
        memutuskan kosong/tidaknya, tanpa query Playwright dobel."""
        result = await detect_dashboard_stats(self.page)
        # shared.dashboard.detect_dashboard_stats() balikin services=0,
        # domains=0 SEBAGAI PLACEHOLDER kalau panel_detected False (nilai
        # itu TIDAK PERNAH dibaca di target/, karena target/ cuma baca
        # .services/.domains saat panel_detected True). Di sini WAJIB
        # diterjemahkan jadi None, None - BUKAN 0, 0 - supaya
        # stats_are_empty() tidak salah anggap akun ini "kosong" padahal
        # cuma genuinely tidak kebaca sama sekali (verify() di atas bisa
        # saja sudah bilang True lewat indikator random/ sendiri, walau
        # 4 lapis shared ini tidak nemu tile Services/Domains-nya).
        if not result.panel_detected:
            return None, None
        return result.services, result.domains

    @staticmethod
    def stats_are_empty(services: int | None, domains: int | None) -> bool:
        """True kalau akun dianggap kosong - tidak perlu disimpan.

        Services WAJIB ketemu (kalau tidak ketemu sama sekali, tidak bisa
        dipastikan apa-apa, anggap TIDAK kosong biar aman).

        Domains OPSIONAL: beberapa panel memang tidak punya tile Domains
        di dashboard-nya. Kalau tile Domains tidak ketemu SAMA SEKALI di
        halaman, cukup Services=0 saja sudah dianggap kosong. Tapi kalau
        tile Domains ADA, dua-duanya (Services DAN Domains) harus 0 -
        supaya panel yang beneran punya domain tidak salah dianggap kosong
        gara-gara cuma lihat Services."""
        if services is None:
            return False
        if domains is None:
            is_empty = services == 0
            if is_empty:
                log.debug("Services=0, tile Domains tidak ada di halaman - akun dianggap kosong.")
            return is_empty

        is_empty = services == 0 and domains == 0
        if is_empty:
            log.debug("Services=0, Domains=0 - akun dianggap kosong.")
        return is_empty

    async def is_empty_account(self) -> bool:
        services, domains = await self.get_stats()
        return self.stats_are_empty(services, domains)
