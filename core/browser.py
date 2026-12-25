import asyncio
import glob
import os
import shutil
import socket
import subprocess
import tempfile
from urllib.parse import urlparse

from playwright.async_api import (
    async_playwright, Browser, BrowserContext, Page, Playwright,
)

from config import Settings, Fingerprint
from core.stealth import build_stealth
from utils import setup_logger
from utils.chrome_locate import find_chrome_path

log = setup_logger()


def _find_chrome_path() -> str:
    path = find_chrome_path()
    if path:
        return path
    raise FileNotFoundError(
        "Google Chrome asli tidak ditemukan di komputer ini. "
        "Install Chrome, atau set CHROME_PATH di .env ke lokasi chrome.exe."
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _cleanup_orphaned_profiles() -> None:
    """Hapus folder profil Chrome sisa dari run SEBELUMNYA yang mati tidak
    wajar (crash, di-kill paksa, listrik mati dsb - tidak sempat lewat
    close()/_force_cleanup() normal, jadi folder tempnya tidak pernah
    ke-hapus dan numpuk terus di disk). Dipanggil sekali tiap start() baru.

    Best-effort & AMAN buat multi-instance: kalau foldernya MASIH dipakai
    instance lain yang sedang hidup, Windows bakal nolak rmtree-nya
    (file profil Chrome masih di-lock proses yang masih jalan) - itu
    kegagalan yang NORMAL, dibiarkan saja, bukan folder orphan."""
    pattern = os.path.join(tempfile.gettempdir(), "host-random-chrome-*")
    for old_dir in glob.glob(pattern):
        try:
            shutil.rmtree(old_dir)
            log.debug("Folder profil Chrome sisa (crash sebelumnya) dibersihkan: %s", old_dir)
        except Exception:
            # Masih dipakai instance lain yang sedang hidup, atau sudah
            # terhapus duluan - dua-duanya aman diabaikan.
            continue


def is_driver_dead(e: BaseException) -> bool:
    """Tanda spesifik proses driver Playwright sendiri (BUKAN cuma 1 tab/
    halaman) sudah mati total - pesan ini konsisten dan beda dari error
    biasa (selector tidak ketemu, timeout form, dll). Dipakai di
    core/pipeline.py (sekitar new_page()/alur login) MAUPUN modules/
    login.py & modules/dashboard.py, supaya kondisi ini dikenali &
    diteruskan ke atas buat restart, bukan ditelan diam-diam jadi 'form
    tidak ditemukan'/'dashboard tidak terdeteksi' biasa."""
    return "Connection closed" in str(e)


class BrowserManager:
    """Chrome ASLI (bukan Chromium bundled Playwright), dikontrol lewat CDP
    manual. Tiap akun tetap dapat BrowserContext sendiri - setara profil
    incognito (kosong & terisolasi) - di dalam satu proses Chrome yang sama.
    Profil disimpan di folder temp sekali pakai, dihapus total saat selesai.

    PENTING: caller WAJIB membungkus start()/close() dengan try/finally
    (atau pakai `async with BrowserManager() as browser:`), supaya close()
    tetap terpanggil walau ada exception/cancel di tengah proses - kalau
    tidak, proses Chrome + folder profil temp akan jadi yatim (orphan)."""

    def __init__(self):
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._chrome_process: subprocess.Popen | None = None
        self._user_data_dir: str | None = None
        self._debug_port: int | None = None
        self._stderr_log: str | None = None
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
        log.info("Memulai Chrome asli (CDP manual)...")

        # Bersihkan dulu sisa folder profil dari run sebelumnya yang mati
        # tidak wajar (crash dsb) - lihat _cleanup_orphaned_profiles().
        # Dijalankan di thread terpisah (rmtree itu blocking, bisa ada
        # banyak folder sisa) supaya tidak macetin event loop.
        await asyncio.to_thread(_cleanup_orphaned_profiles)

        chrome_path = _find_chrome_path()
        self._debug_port = _free_port()
        self._user_data_dir = tempfile.mkdtemp(prefix="host-random-chrome-")
        self._stderr_log = os.path.join(self._user_data_dir, "_chrome_stderr.log")

        args = [
            chrome_path,
            f"--remote-debugging-port={self._debug_port}",
            "--remote-allow-origins=*",
            f"--user-data-dir={self._user_data_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-popup-blocking",
            # Hemat memori (~20-40MB/instance), tidak ada ekstensi terpasang
            # jadi tidak ada fungsi yang hilang. Aman di HEADLESS maupun
            # headful (tidak terkait rendering).
            "--disable-extensions",
            *Fingerprint.LAUNCH_ARGS,
        ]
        if Settings.HEADLESS:
            args.append("--headless=new")
            # VM/RDP tanpa GPU asli bikin Chrome fallback ke software
            # rendering (SwiftShader) yang terbukti berat di CPU - WAJIB
            # dua-duanya, --disable-gpu saja tidak cukup (Chrome tetap init
            # SwiftShader). PENTING: HANYA aman dipasang saat HEADLESS - di
            # mode headful (HEADLESS=false), Chrome WAJIB punya minimal 1
            # cara nge-render jendelanya sendiri (GPU asli ATAU SwiftShader
            # sebagai cadangan) - matikan DUA-DUANYA sekaligus bikin jendela
            # Chrome tidak pernah tergambar sama sekali.
            args.append("--disable-gpu")
            args.append("--disable-software-rasterizer")

        log.debug("Menjalankan Chrome asli: %s (port %d, profil %s)",
                   chrome_path, self._debug_port, self._user_data_dir)

        # stderr direkam ke file (bukan DEVNULL) supaya kalau Chrome gagal
        # start, ada log yang bisa dibaca buat diagnosis - bukan dibuang.
        stderr_file = open(self._stderr_log, "wb")
        try:
            self._chrome_process = subprocess.Popen(
                args,
                stdout=subprocess.DEVNULL,
                stderr=stderr_file,
            )
        finally:
            stderr_file.close()

        # PENTING: self._chrome_process SUDAH jalan di titik ini - try/
        # except di bawah ini WAJIB membungkus async_playwright().start()
        # JUGA, bukan cuma _connect_with_retry(). Kalau async_playwright().
        # start() sendiri yang gagal dan exception-nya lolos tanpa pernah
        # memanggil _force_cleanup(), proses Chrome yang sudah kelanjur
        # dibuka jadi yatim selamanya, tidak pernah dimatikan.
        try:
            self._playwright = await async_playwright().start()
            self._browser = await self._connect_with_retry()
        except Exception:
            # Start gagal total - tidak ada apa pun yang berharga buat
            # diinspeksi, jadi bersihkan SELALU, walau DEBUG=true (beda
            # dengan close() normal yang menghormati DEBUG).
            await self._force_cleanup()
            raise

        log.info("Chrome asli siap (profil sementara, port %d).", self._debug_port)

    async def _connect_with_retry(self, attempts: int = 20, delay: float = 0.5) -> Browser:
        last_error: Exception | None = None
        for _ in range(attempts):
            if self._chrome_process.poll() is not None:
                stderr_tail = self._read_stderr_tail()
                raise RuntimeError(
                    f"Chrome keluar sebelum sempat di-CDP-connect "
                    f"(exit code {self._chrome_process.returncode}). "
                    f"stderr: {stderr_tail or '(kosong)'}"
                )
            try:
                return await self._playwright.chromium.connect_over_cdp(
                    f"http://127.0.0.1:{self._debug_port}",
                    slow_mo=Settings.SLOW_MO,
                )
            except Exception as e:
                last_error = e
                await asyncio.sleep(delay)
        stderr_tail = self._read_stderr_tail()
        raise RuntimeError(
            f"Gagal connect ke Chrome lewat CDP: {last_error}. "
            f"stderr: {stderr_tail or '(kosong)'}"
        )

    def _read_stderr_tail(self, max_chars: int = 2000) -> str:
        if not self._stderr_log or not os.path.isfile(self._stderr_log):
            return ""
        try:
            with open(self._stderr_log, "r", encoding="utf-8", errors="replace") as f:
                data = f.read()
            return data[-max_chars:].strip()
        except Exception:
            return ""

    _BLOCKED_RESOURCE_TYPES = {"stylesheet", "image"}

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
        """Satu handler gabungan buat SEMUA jenis blokir resource (CSS/
        gambar berdasar tipe, domain pihak ketiga berdasar hostname) -
        sengaja digabung jadi 1 context.route() daripada didaftar
        terpisah-pisah, supaya urutan eksekusi antar handler Playwright
        tidak perlu dipikirkan lagi."""
        request = route.request
        if Settings.BLOCK_THIRD_PARTY_DOMAINS and self._is_blocked_domain(request.url):
            await route.abort()
            return
        if Settings.BLOCK_CSS_IMAGES and request.resource_type in self._BLOCKED_RESOURCE_TYPES:
            await route.abort()
            return
        await route.continue_()

    async def ensure_alive(self, known_generation: int) -> int:
        """Dipanggil kalau new_page() gagal dengan tanda-tanda koneksi
        driver Playwright sudah mati total (bukan Chrome macet biasa).
        Restart SELURUH Chrome + Playwright dari nol supaya akun-akun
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
                    "Chrome + Playwright (percobaan #%d)...",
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
        # dalam proses Chrome asli yang sama.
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
            if Settings.BLOCK_CSS_IMAGES or Settings.BLOCK_THIRD_PARTY_DOMAINS:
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
        if Settings.DEBUG:
            log.info(
                "DEBUG aktif - Chrome (port %s) & profil sementara %s dibiarkan hidup.",
                self._debug_port, self._user_data_dir,
            )
            return
        await self._force_cleanup()

    async def _force_cleanup(self):
        """Tutup semuanya tanpa syarat (dipakai oleh close() normal, dan
        oleh start() sendiri kalau koneksi CDP gagal total)."""
        if self._browser:
            # Browser.close() lewat koneksi connect_over_cdp CUMA memutus
            # sesi CDP, TIDAK benar-benar mematikan Chrome - proses
            # chrome.exe-nya tetap perlu dimatikan manual di bawah.
            try:
                await asyncio.wait_for(self._browser.close(), timeout=8.0)
            except Exception as e:
                log.debug("Gagal tutup koneksi CDP: %s", e)

        if self._playwright:
            try:
                await asyncio.wait_for(self._playwright.stop(), timeout=8.0)
            except Exception as e:
                log.debug("Gagal stop playwright: %s", e)

        if self._chrome_process:
            await self._terminate_process_tree()

        profile_cleaned = True
        if self._user_data_dir:
            profile_cleaned = await self._remove_profile_dir_with_retry()

        self._browser = None
        self._playwright = None
        self._chrome_process = None
        if profile_cleaned:
            log.info("Chrome ditutup, profil sementara dibersihkan.")
        else:
            log.warning(
                "Chrome ditutup, tapi folder profil sementara %s GAGAL dihapus "
                "(kemungkinan masih di-lock OS). Mungkin perlu dihapus manual.",
                self._user_data_dir,
            )

    async def _remove_profile_dir_with_retry(
        self, attempts: int = 10, initial_delay: float = 0.3, max_delay: float = 3.0
    ) -> bool:
        """Windows (kadang + antivirus real-time scan) tidak selalu melepas
        file lock segera setelah proses yang di-kill benar-benar exit -
        percobaan rmtree pertama bisa masih gagal walau prosesnya sudah
        mati. Dibutuhkan exponential backoff dengan total budget lebih
        panjang (~sampai 15an detik) sebelum benar-benar menyerah."""
        last_error: Exception | None = None
        delay = initial_delay
        for _ in range(attempts):
            try:
                shutil.rmtree(self._user_data_dir)
                return True
            except FileNotFoundError:
                return True
            except Exception as e:
                last_error = e
                await asyncio.sleep(delay)
                delay = min(delay * 1.5, max_delay)
        log.debug("rmtree gagal setelah %d percobaan: %s", attempts, last_error)
        return False

    async def _terminate_process_tree(self):
        """Matikan proses Chrome (induk + semua anak: renderer/gpu/utility/
        crashpad) tanpa memblokir event loop. taskkill /T (kill whole tree)
        dipakai sebagai cara utama di Windows, fallback ke terminate/kill
        kalau taskkill tidak tersedia (non-Windows)."""
        proc = self._chrome_process
        if proc.poll() is not None:
            return  # sudah mati duluan

        def _kill_tree_sync():
            if os.name == "nt":
                try:
                    subprocess.run(
                        ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=10,
                    )
                    return
                except Exception:
                    pass
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                    proc.wait(timeout=5)
                except Exception:
                    pass

        # Jalankan di thread terpisah supaya tidak memblokir event loop
        # asyncio (subprocess.wait()/taskkill itu operasi blocking).
        await asyncio.to_thread(_kill_tree_sync)

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *exc):
        await self.close()
