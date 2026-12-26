import asyncio

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from config import Settings, Selectors, Account
from core.browser import is_driver_dead
from shared.block_detection import is_cloudflare_page, is_rate_limited_page
from utils import setup_logger

log = setup_logger()

# Kode error jaringan Chrome (net::ERR_...) yang NORMAL/WAJAR terjadi di
# daftar akun besar - panel lama yang sudah mati, server yang nolak koneksi,
# timeout, dll. Ini BUKAN bug - jangan ditampilkan sebagai traceback Python
# penuh (kesannya kayak crash/error aneh), cukup 1 baris singkat & jelas.
# Error yang TIDAK ada di daftar ini (beneran tak terduga) tetap ditampilkan
# lengkap dengan traceback di log.warning() seperti biasa.
_NET_ERROR_REASONS = {
    "ERR_NAME_NOT_RESOLVED": "domain tidak ditemukan (kemungkinan sudah mati/tidak aktif)",
    "ERR_CONNECTION_REFUSED": "server menolak koneksi (kemungkinan mati/firewall)",
    "ERR_CONNECTION_TIMED_OUT": "server tidak merespon (timeout koneksi)",
    "ERR_TIMED_OUT": "server tidak merespon (timeout koneksi)",
    "ERR_CONNECTION_RESET": "koneksi diputus paksa oleh server/jaringan",
    "ERR_CONNECTION_CLOSED": "koneksi ditutup oleh server",
    "ERR_ADDRESS_UNREACHABLE": "alamat server tidak bisa dijangkau",
    "ERR_EMPTY_RESPONSE": "server tidak membalas apa pun",
    "ERR_SSL_PROTOCOL_ERROR": "sertifikat SSL server bermasalah",
    "ERR_CERT_COMMON_NAME_INVALID": "sertifikat SSL server tidak valid",
    "ERR_CERT_AUTHORITY_INVALID": "sertifikat SSL server tidak valid",
    "ERR_NETWORK_CHANGED": "jaringan berubah di tengah proses",
    "ERR_INTERNET_DISCONNECTED": "internet di komputer ini terputus",
    "ERR_TOO_MANY_REDIRECTS": "halaman redirect terus-menerus (loop)",
    "ERR_HTTP_RESPONSE_CODE_FAILURE": "server membalas dengan status HTTP error",
    "ERR_INVALID_URL": "URL akun tidak valid (format rusak di data sumber, mis. subdomain kosong)",
}


def _classify_net_error(e: BaseException) -> str | None:
    msg = str(e)
    for code, reason in _NET_ERROR_REASONS.items():
        if code in msg:
            return reason
    return None


class LoginHandler:
    def __init__(self, page: Page, account: Account):
        self.page = page
        self.account = account
        # Alasan kegagalan terakhir (teks singkat) - dibaca main.py supaya
        # satu baris log ringkasan per akun bisa bilang gagalnya KENAPA
        # (bukan cuma "GAGAL" doang), tanpa perlu log warning/error
        # terpisah yang bikin terminal dobel/berantakan.
        self.last_failure_reason: str | None = None

    async def navigate(self) -> bool:
        log.debug("Membuka halaman login: %s", self.account.url)
        try:
            await self.page.goto(
                self.account.url,
                wait_until="domcontentloaded",
                timeout=Settings.LOGIN_TIMEOUT,
            )
            log.debug("Halaman login berhasil dimuat.")
            return True
        except PlaywrightTimeout:
            self.last_failure_reason = "timeout buka halaman"
            log.debug("Timeout saat memuat halaman login.")
            return False
        except Exception as e:
            if is_driver_dead(e):
                # Driver Playwright mati total - JANGAN ditelan jadi retry
                # biasa (bakal gagal sama persis berkali-kali sampai
                # RETRY_COUNT habis, buang waktu). Lempar ke atas supaya
                # core/pipeline.py bisa restart Chrome & ulang dari awal.
                raise
            net_reason = _classify_net_error(e)
            if net_reason:
                # Kegagalan jaringan BIASA (domain mati, server nolak,
                # timeout, dll) - WAJAR & SERING terjadi di daftar akun
                # besar, bukan bug. Dicatat singkat di INFO (bukan WARNING +
                # traceback Python penuh) supaya tidak kelihatan kayak error
                # aneh/crash, dan tidak menenggelamkan Log Aktivitas.
                self.last_failure_reason = net_reason
                log.info("Gagal buka %s: %s", self.account.url, net_reason)
                return False
            self.last_failure_reason = "gagal buka halaman"
            # Error yang BUKAN kode jaringan umum di atas = beneran tak
            # terduga - WAJIB warning+traceback lengkap, biar user selalu
            # lihat alasan ASLI-nya, bukan cuma label generik.
            log.warning("Gagal memuat halaman %s: %s", self.account.url, e, exc_info=True)
            return False

    async def fill_credentials(self) -> bool:
        try:
            username_el = self.page.locator(Selectors.USERNAME_INPUT).first
            password_el = self.page.locator(Selectors.PASSWORD_INPUT).first

            # wait_for langsung selesai begitu elemen muncul (tidak nunggu
            # sampai habis timeout) - timeout di sini cuma batas MAKSIMAL
            # kalau form memang tidak pernah muncul (SPA lambat dsb).
            await asyncio.gather(
                username_el.wait_for(state="visible", timeout=Settings.FORM_TIMEOUT),
                password_el.wait_for(state="visible", timeout=Settings.FORM_TIMEOUT),
            )

            await username_el.fill(self.account.username)
            await password_el.fill(self.account.password)
            log.debug("Kredensial diisi.")
            return True
        except PlaywrightTimeout:
            self.last_failure_reason = "form tidak ditemukan"
            log.debug("Form username/password tidak ditemukan - skip.")
            return False
        except Exception as e:
            if is_driver_dead(e):
                raise
            net_reason = _classify_net_error(e)
            if net_reason:
                self.last_failure_reason = net_reason
                log.info("Gagal isi form %s: %s", self.account.url, net_reason)
                return False
            self.last_failure_reason = "gagal isi form"
            log.warning("Gagal mengisi kredensial %s: %s", self.account.url, e, exc_info=True)
            return False

    async def _find_submit_button(self):
        """Cari tombol submit yang DIUTAMAKAN berada di dalam <form> yang
        sama dengan field username yang baru diisi - bukan sembarang
        elemen di seluruh halaman. Beberapa selector submit di
        config/login.json sengaja generik (mis. 'button[type=submit]',
        '.btn-submit') supaya menjangkau banyak variasi panel, tapi kalau
        dicari di SELURUH halaman, selector segenerik itu bisa salah kena
        tombol submit form LAIN yang kebetulan ada di halaman yang sama
        (newsletter, search box, contact form, dll) - bukan tombol login
        yang dimaksud. Scoping ke <form> field username menghilangkan
        ambiguitas itu tanpa perlu memangkas selector-nya.

        Fallback ke pencarian seluruh halaman kalau field username
        memang tidak berada di dalam elemen <form> sama sekali (markup
        non-standar), atau <form> itu tidak punya elemen yang cocok
        selector manapun (mis. tombolnya ditaruh di luar <form> tapi
        terhubung lewat atribut HTML `form="id"`)."""
        try:
            username_el = self.page.locator(Selectors.USERNAME_INPUT).first
            form_scope = username_el.locator("xpath=ancestor::form[1]")
            if await form_scope.count() > 0:
                scoped_btn = form_scope.locator(Selectors.LOGIN_BUTTON).first
                if await scoped_btn.count() > 0:
                    return scoped_btn
        except Exception as e:
            if is_driver_dead(e):
                raise
            log.debug("Gagal scoping tombol submit ke <form> username: %s", e)
        return self.page.locator(Selectors.LOGIN_BUTTON).first

    async def submit(self) -> bool:
        try:
            login_btn = await self._find_submit_button()
            await login_btn.wait_for(state="visible", timeout=Settings.FORM_TIMEOUT)

            await login_btn.click()
            # Tunggu DOM settle sebentar saja (resolve cepat kalau sudah
            # selesai loading); tidak perlu nunggu URL berubah - status
            # sukses/gagal ditentukan dari ada/tidaknya form, bukan dari URL.
            try:
                await self.page.wait_for_load_state(
                    "domcontentloaded", timeout=Settings.FORM_TIMEOUT
                )
            except PlaywrightTimeout:
                pass

            if await self._login_form_still_present():
                self.last_failure_reason = "username/password masih ada"
                log.debug("Username/password masih ada setelah submit - login gagal.")
                return False

            log.debug("Login submitted.")
            return True
        except PlaywrightTimeout:
            self.last_failure_reason = "tombol submit tidak ditemukan"
            log.debug("Tombol submit tidak ditemukan - skip.")
            return False
        except Exception as e:
            if is_driver_dead(e):
                raise
            net_reason = _classify_net_error(e)
            if net_reason:
                self.last_failure_reason = net_reason
                log.info("Gagal submit %s: %s", self.account.url, net_reason)
                return False
            self.last_failure_reason = "gagal submit"
            log.warning("Gagal submit login %s: %s", self.account.url, e, exc_info=True)
            return False

    async def _login_form_still_present(self) -> bool:
        # SENGAJA tidak ada try/except di sini - is_visible() Playwright
        # TIDAK PERNAH raise buat elemen yang memang tidak ada (return
        # False normal). Exception di sini cuma berarti page/context sudah
        # rusak - WAJIB kelihatan di submit() (except di atas), BUKAN
        # ditelan jadi False yang disalahartikan "form sudah hilang =
        # login berhasil".
        username_visible = await self.page.locator(Selectors.USERNAME_INPUT).first.is_visible()
        password_visible = await self.page.locator(Selectors.PASSWORD_INPUT).first.is_visible()
        return username_visible and password_visible

    async def _cloudflare_challenge_visible(self) -> bool:
        # Delegasi ke shared/block_detection.py (dipakai bersama target/,
        # lihat PROSES.md) - lebih lengkap dari implementasi lama di sini
        # (ada body-marker & title-marker tambahan, bukan cuma selector
        # CSS + 1 keyword title).
        try:
            return await is_cloudflare_page(self.page)
        except Exception as e:
            if is_driver_dead(e):
                raise
            return False

    async def _rate_limited_visible(self) -> bool:
        try:
            return await is_rate_limited_page(self.page)
        except Exception as e:
            if is_driver_dead(e):
                raise
            return False

    async def execute(self) -> bool:
        for attempt in range(1, Settings.RETRY_COUNT + 1):
            log.debug("--- Percobaan login ke-%d/%d ---", attempt, Settings.RETRY_COUNT)

            if not await self.navigate():
                await self._wait_retry(attempt)
                continue

            if await self._cloudflare_challenge_visible():
                self.last_failure_reason = "cloudflare"
                log.debug("Cloudflare challenge terdeteksi - skip akun ini.")
                return False

            if await self._rate_limited_visible():
                self.last_failure_reason = "rate_limit"
                log.debug("Rate limit (429) terdeteksi - skip akun ini.")
                return False

            if not await self.fill_credentials():
                # Challenge Cloudflare modern sering baru merender widget-nya
                # (via JS) BEBERAPA DETIK setelah domcontentloaded, jadi bisa
                # lolos dari cek di atas. Begitu fill_credentials menyerah
                # nunggu form (artinya sudah lewat FORM_TIMEOUT - cukup
                # waktu buat challenge-nya muncul), cek ulang CF di sini
                # supaya tidak salah dianggap "form tidak ditemukan" biasa.
                if await self._cloudflare_challenge_visible():
                    self.last_failure_reason = "cloudflare"
                    log.debug(
                        "Cloudflare challenge terdeteksi (baru render setelah "
                        "form ditunggu) - skip akun ini."
                    )
                    return False
                await self._wait_retry(attempt)
                continue

            if not await self.submit():
                await self._wait_retry(attempt)
                continue

            return True

        log.debug("Semua percobaan login gagal.")
        return False

    async def _wait_retry(self, attempt: int):
        if attempt < Settings.RETRY_COUNT:
            log.debug("Menunggu %ds sebelum retry...", Settings.RETRY_DELAY)
            await asyncio.sleep(Settings.RETRY_DELAY)
