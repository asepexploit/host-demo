import asyncio
from urllib.parse import urlparse

from playwright.async_api import (
    async_playwright, Browser, BrowserContext, Page, Playwright,
)

from config import Settings, Fingerprint
from core.stealth import build_stealth
from utils import setup_logger

log = setup_logger()

# Chromium launch args - --disable-blink-features/--disable-features
# matikan navigator.webdriver di level Blink (lebih kuat dari override
# lewat JS) - sinyal otomasi paling klasik yang diperiksa anti-bot. Lihat
# core/stealth.py untuk evasions JS tambahan (plugins, chrome.runtime,
# dst) yang menutupi sisanya. --disable-gpu/--disable-dev-shm-usage/
# --no-sandbox bikin Chromium stabil jalan headless di VM/RDP tanpa GPU
# asli atau /dev/shm terbatas.
_BROWSER_ARGS = [
    "--disable-gpu",
    "--disable-dev-shm-usage",
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-blink-features=AutomationControlled",
]


def is_driver_dead(e: BaseException) -> bool:
    """Tanda spesifik proses driver Playwright sendiri (BUKAN cuma 1 tab/
    halaman) sudah mati total - pesan ini konsisten dan beda dari error
    biasa (selector tidak ketemu, timeout form, dll). Dipakai di
    core/pipeline.py (sekitar new_page()/alur login) MAUPUN modules/
    login.py & modules/dashboard.py, supaya kondisi ini dikenali &
    diteruskan ke atas buat restart, bukan ditelan diam-diam jadi 'form
    tidak ditemukan'/'dashboard tidak terdeteksi' biasa."""
    text = str(e)
    return "Connection closed" in text or "Target page, context or browser has been closed" in text


class BrowserManager:
    """Chromium BAWAAN Playwright (playwright.chromium.launch) - satu
    instance Browser dipakai bareng untuk semua akun; tiap akun dapat
    BrowserContext sendiri (profil kosong & terisolasi, setara incognito)
    lewat new_page(). Playwright sendiri yang mengatur lifecycle proses
    browser - tidak perlu cari chrome.exe asli, subprocess manual, CDP
    port, atau bersihkan folder profil/proses sisa.

    PENTING: caller WAJIB membungkus start()/close() dengan try/finally
    (atau pakai `async with BrowserManager() as browser:`), supaya close()
    tetap terpanggil walau ada exception/cancel di tengah proses."""

    def __init__(self):
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        # Dipakai ensure_alive() buat deteksi & pulihkan kalau koneksi
        # driver Playwright mati di tengah jalan (lihat ensure_alive()).
        self._restart_lock = asyncio.Lock()
        self._generation = 0

    @property
    def generation(self) -> int:
        """Berubah tiap kali browser direstart lewat ensure_alive() -
        caller (login_account) simpan nilai ini SEBELUM gagal, buat tahu
        nanti apakah instance sudah ada yang restart duluan atau belum."""
        return self._generation

    async def start(self) -> None:
        log.info("Memulai Chromium (Playwright)...")
        try:
            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(
                headless=Settings.HEADLESS,
                slow_mo=Settings.SLOW_MO,
                args=[*_BROWSER_ARGS, *Fingerprint.LAUNCH_ARGS],
            )
        except Exception:
            # Start gagal total - tidak ada apa pun yang berharga buat
            # diinspeksi, jadi bersihkan SELALU, walau DEBUG=true (beda
            # dengan close() normal yang menghormati DEBUG).
            await self._force_cleanup()
            raise
        log.info("Chromium siap.")

    # Sama persis dengan otomation-host-main/app/browser.py::block_resources
    # - gambar/media/font diblokir (percepat loading, hemat CPU/RAM),
    # TAPI stylesheet (.css) SENGAJA tetap diload supaya screenshot
    # dashboard yang disimpan tetap rapi (layout tidak berantakan).
    _BLOCKED_RESOURCE_TYPES = {"image", "media", "font"}

    @staticmethod
    def _is_blocked_domain(url: str) -> bool:
        """Cocokkan HOSTNAME tujuan request terhadap
        Settings.BLOCK_THIRD_PARTY_DOMAINS_LIST - exact match atau
        subdomain (mis. 'widget.intercom.io' kena kalau daftarnya
        'intercom.io'), BUKAN substring sembarangan."""
        host = (urlparse(url).hostname or "").lower()
        if not host:
            return False
        for domain in Settings.BLOCK_THIRD_PARTY_DOMAINS_LIST.split(","):
            domain = domain.strip().lower()
            if domain and (host == domain or host.endswith("." + domain)):
                return True
        return False

    async def _route_handler(self, route) -> None:
        """Satu handler gabungan buat SEMUA jenis blokir resource (gambar/
        media/font berdasar tipe, domain pihak ketiga berdasar hostname) -
        sengaja digabung jadi 1 context.route() daripada didaftar
        terpisah-pisah, supaya urutan eksekusi antar handler Playwright
        tidak perlu dipikirkan lagi."""
        request = route.request
        if Settings.BLOCK_THIRD_PARTY_DOMAINS and self._is_blocked_domain(request.url):
            await route.abort()
            return
        if Settings.BLOCK_IMAGES_FONTS and request.resource_type in self._BLOCKED_RESOURCE_TYPES:
            await route.abort()
            return
        await route.continue_()

    async def ensure_alive(self, known_generation: int) -> int:
        """Dipanggil kalau new_page() gagal dengan tanda-tanda koneksi
        driver Playwright sudah mati total (bukan 1 tab macet biasa).
        Restart SELURUH Chromium + Playwright dari nol supaya akun-akun
        berikutnya tidak ikut gagal selamanya (tanpa ini: begitu driver
        mati sekali, SEMUA akun sisanya di batch yang sama dijamin gagal).

        known_generation = snapshot self.generation milik CALLER sebelum
        new_page()-nya gagal. Banyak akun paralel bisa gagal BERSAMAAN di
        driver yang sama - tanpa pengecekan generasi ini, SEMUA akun yang
        gagal bersamaan bakal masing-masing coba restart sendiri-sendiri
        (buang waktu, bisa saling tabrakan). Dengan ini: cuma yang PERTAMA
        dapat lock & lihat generation belum berubah yang benar-benar
        restart; sisanya tinggal pakai browser yang sudah segar begitu
        lock dilepas."""
        async with self._restart_lock:
            if self._generation == known_generation:
                log.warning(
                    "Koneksi driver Playwright terputus - restart otomatis "
                    "Chromium (percobaan #%d)...",
                    self._generation + 1,
                )
                await self._force_cleanup()
                await self.start()
                self._generation += 1
            return self._generation

    async def new_page(self) -> tuple[BrowserContext, Page]:
        # Antre instan di belakang restart yang SEDANG berjalan (kalau
        # ada) - ensure_alive() pegang _restart_lock SELAMA proses
        # _force_cleanup()+start(). Tanpa ini: task LAIN yang kebetulan
        # panggil new_page() PERTAMA KALI persis di jendela waktu itu bakal
        # kena RuntimeError "Browser belum di-start" - pesan ini TIDAK
        # dikenali is_driver_dead() (yang cuma cek "Connection closed"),
        # jadi akun itu dinyatakan gagal PERMANEN walau sebenarnya
        # browser-nya cuma lagi di-restart sebentar oleh akun lain.
        async with self._restart_lock:
            pass
        if not self._browser:
            raise RuntimeError("Browser belum di-start. Panggil start() terlebih dahulu.")
        fp = Fingerprint
        # Context baru = profil kosong & terisolasi (setara incognito),
        # dalam proses Chromium yang sama.
        context = await self._browser.new_context(
            viewport=fp.VIEWPORT,
            screen=fp.SCREEN,
            device_scale_factor=fp.DEVICE_SCALE_FACTOR,
            locale=fp.LOCALE,
            timezone_id=fp.TIMEZONE,
            color_scheme=fp.COLOR_SCHEME,
        )
        try:
            stealth = build_stealth()
            await stealth.apply_stealth_async(context)
            if Settings.BLOCK_IMAGES_FONTS or Settings.BLOCK_THIRD_PARTY_DOMAINS:
                await context.route("**/*", self._route_handler)
            page = await context.new_page()
            return context, page
        except BaseException:
            # new_context() di atas SUDAH berhasil (context beneran
            # terbuat) tapi langkah SETELAHNYA gagal, atau coroutine ini
            # di-cancel di tengah. Kalau exception/cancel ini dibiarkan
            # lolos begitu saja, caller TIDAK PERNAH dapat variabel
            # `context` ini - jadi tidak akan pernah ada yang menutupnya,
            # bocor selamanya tiap kali ini terjadi di sebuah run yang
            # panjang. WAJIB ditutup DI SINI sebelum exception diteruskan.
            try:
                await asyncio.wait_for(context.close(), timeout=10)
            except Exception:
                pass
            raise

    async def close(self):
        await self._force_cleanup()

    async def _force_cleanup(self):
        """Tutup semuanya tanpa syarat (dipakai oleh close() normal, dan
        oleh start() sendiri kalau launch gagal total). Playwright sendiri
        yang mengatur proses Chromium-nya - tidak ada folder profil/proses
        sisa yang perlu dibersihkan manual seperti versi Chrome-asli-CDP
        sebelumnya."""
        if self._browser:
            try:
                await asyncio.wait_for(self._browser.close(), timeout=8.0)
            except Exception as e:
                log.debug("Gagal tutup Chromium: %s", e)

        if self._playwright:
            try:
                await asyncio.wait_for(self._playwright.stop(), timeout=8.0)
            except Exception as e:
                log.debug("Gagal stop playwright: %s", e)

        self._browser = None
        self._playwright = None
        log.info("Chromium ditutup.")

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *exc):
        await self.close()
