import asyncio

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from config import Settings, Selectors
from utils import setup_logger

log = setup_logger()


class DashboardVerifier:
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
            for sel in Selectors.DASHBOARD_INDICATORS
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

        missing = []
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
                missing.append(selector)

        if found_count > 0:
            log.debug(
                "Dashboard terdeteksi (%d/%d indikator).",
                found_count, len(Selectors.DASHBOARD_INDICATORS),
            )
            return True

        log.debug("Tidak ada indikator dashboard yang terdeteksi.")
        return False

    _TILE_SELECTOR = ".tile, .a1-tile, .service-section, .service-wrap, .mergecolor, .info-box, .statbox, .pt-strip__item, .dashboard-widget, .dashboard-home-stat, .rounded-2xl, .hosting-panal"
    _STAT_SELECTOR = r".stat, .a1-tile-stat, .tile-stat, h3, .pt-strip__value, .boxttl, .dashboard-home-stat__value, .text-\[20px\], .host-user"
    _TITLE_SELECTOR = r".title, .a1-tile-title, .tile-title, h4, h2, .pt-strip__label, .widgetTitle, .dashboard-home-stat__title, .text-\[10px\]"
    # Layout WHMCS lain (judul & angka total digabung di <h4>, angka yang
    # BENERAN dipakai ada di baris "Ativo"/"Aktif" terpisah - <p>Ativo
    # <span class="badge">0</span></p>). Dicoba DULUAN sebelum
    # _STAT_SELECTOR biasa, supaya angka "Ativo" yang dipakai, bukan angka
    # total kepemilikan di <h4>.
    _ACTIVE_STAT_SELECTOR = "p:has-text('Ativo') .badge, p:has-text('Aktif') .badge"

    _SERVICE_KEYWORDS = ("service", "layanan", "paket hosting", "hosting", "servicio", "servico")
    _DOMAIN_KEYWORDS = ("domain", "dominio")

    async def _find_tile_stat(self, keywords: tuple[str, ...]) -> int | None:
        """Cari tile dashboard (mis. kartu 'Services'/'Domains') lewat teks
        judulnya, lalu ambil angka stat-nya. None kalau tile tidak ketemu
        sama sekali (bukan 0, tapi memang tidak ada datanya)."""
        tiles = self.page.locator(self._TILE_SELECTOR)
        try:
            tile_count = await tiles.count()
        except Exception:
            return None

        for i in range(tile_count):
            tile = tiles.nth(i)
            try:
                title_text = (await tile.locator(self._TITLE_SELECTOR).first.text_content() or "").strip().lower()
            except Exception:
                continue

            if not any(keyword in title_text for keyword in keywords):
                continue

            try:
                active_loc = tile.locator(self._ACTIVE_STAT_SELECTOR)
                if await active_loc.count() > 0:
                    active_text = (await active_loc.first.text_content() or "").strip()
                    digits = "".join(ch for ch in active_text if ch.isdigit())
                    if digits:
                        return int(digits)
            except Exception:
                pass

            try:
                stat_text = (await tile.locator(self._STAT_SELECTOR).first.text_content() or "").strip()
            except Exception:
                return None

            digits = "".join(ch for ch in stat_text if ch.isdigit())
            return int(digits) if digits else 0

        return None

    async def is_empty_account(self) -> bool:
        """True kalau akun dianggap kosong - tidak perlu disimpan.

        Services WAJIB ketemu (kalau tidak ketemu sama sekali, tidak bisa
        dipastikan apa-apa, anggap TIDAK kosong biar aman).

        Domains OPSIONAL: beberapa panel memang tidak punya tile Domains
        di dashboard-nya. Kalau tile Domains tidak ketemu SAMA SEKALI di
        halaman, cukup Services=0 saja sudah dianggap kosong. Tapi kalau
        tile Domains ADA, dua-duanya (Services DAN Domains) harus 0 -
        supaya panel yang beneran punya domain tidak salah dianggap kosong
        gara-gara cuma lihat Services."""
        services = await self._find_tile_stat(self._SERVICE_KEYWORDS)
        if services is None:
            return False

        domains = await self._find_tile_stat(self._DOMAIN_KEYWORDS)
        if domains is None:
            is_empty = services == 0
            if is_empty:
                log.debug("Services=0, tile Domains tidak ada di halaman - akun dianggap kosong.")
            return is_empty

        is_empty = services == 0 and domains == 0
        if is_empty:
            log.debug("Services=0, Domains=0 - akun dianggap kosong.")
        return is_empty
