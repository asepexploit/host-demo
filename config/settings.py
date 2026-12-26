import os
from dotenv import load_dotenv

from utils.paths import ENV_PATH

load_dotenv(ENV_PATH)


class Settings:
    LOGIN_TIMEOUT: int = int(os.getenv("LOGIN_TIMEOUT", "30")) * 1000
    FORM_TIMEOUT: int = int(os.getenv("FORM_TIMEOUT", "8")) * 1000
    RETRY_COUNT: int = int(os.getenv("RETRY_COUNT", "3"))
    RETRY_DELAY: int = int(os.getenv("RETRY_DELAY", "5"))
    # Batas waktu KERAS buat 1 akun dari awal sampai akhir (detik) - jaring
    # pengaman terakhir kalau Chrome/CDP macet total (bukan error biasa,
    # tapi literally tidak pernah merespons). Tanpa ini, 1 akun yang macet
    # bisa nyangkut SELAMANYA dan diam-diam makan 1 slot MAX_PARALLEL buat
    # selamanya - lama-lama SEMUA slot bisa penuh ke-nyangkut dan seluruh
    # proses kelihatan "berhenti" padahal Chrome masih hidup (cuma gak
    # respon). Nilai default longgar (4 menit) - cukup buat 3x retry penuh
    # (LOGIN_TIMEOUT+FORM_TIMEOUT*2+RETRY_DELAY) + titip MDCP + overhead.
    ACCOUNT_HARD_TIMEOUT: int = int(os.getenv("ACCOUNT_HARD_TIMEOUT", "240"))

    HEADLESS: bool = os.getenv("HEADLESS", "true").lower() == "true"
    SLOW_MO: int = int(os.getenv("SLOW_MO", "0"))
    # Jumlah akun diproses BERSAMAAN (tab/context aktif sekaligus di 1
    # proses Chrome). Makin besar = makin cepat, tapi makin berat RAM/CPU
    # dan makin gampang membuat koneksi CDP Playwright sendiri jadi tidak
    # stabil kalau mesinnya sudah mepet resource-nya - turunkan nilai ini
    # DULUAN kalau sering lihat "Connection closed while reading from the
    # driver" di logs/error-*.txt.
    MAX_PARALLEL: int = int(os.getenv("MAX_PARALLEL", "3"))
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    # true = ambil screenshot dashboard tiap akun yang disimpan, dan format
    # baris file hasil jadi "nomor|url|username|password" (ada nomor urut).
    # false (default) = format lama "url|username|password", tanpa screenshot.
    SCREENSHOT: bool = os.getenv("SCREENSHOT", "false").lower() == "true"

    # Blokir gambar, media, dan font (JS & CSS TETAP jalan, tidak ikut
    # diblokir) - sama persis dengan otomation-host-main/app/browser.py::
    # block_resources: stylesheet SENGAJA tidak diblokir biar screenshot
    # dashboard yang disimpan (kalau SCREENSHOT aktif) tetap rapi, bukan
    # berantakan tanpa CSS.
    BLOCK_IMAGES_FONTS: bool = os.getenv("BLOCK_IMAGES_FONTS", "false").lower() == "true"

    # Blokir berbasis DOMAIN (live chat widget + iklan/tracker non-esensial)
    # - cocokkan hostname tujuan request, BUKAN tipe resource. PENTING:
    # domain Cloudflare Turnstile/reCAPTCHA SENGAJA TIDAK masuk daftar
    # default - kalau ikut keblokir, challenge login situsnya bisa tidak
    # akan pernah selesai sama sekali.
    BLOCK_THIRD_PARTY_DOMAINS: bool = os.getenv("BLOCK_THIRD_PARTY_DOMAINS", "false").lower() == "true"
    _DEFAULT_BLOCKED_DOMAINS = (
        "tawk.to,intercom.io,intercomcdn.com,crisp.chat,zdassets.com,"
        "freshchat.com,hs-scripts.com,"
        "google-analytics.com,googletagmanager.com,doubleclick.net,"
        "googlesyndication.com,connect.facebook.net,hotjar.com,clarity.ms,"
        "segment.com,segment.io,mixpanel.com,amplitude.com"
    )
    # ".strip() or default", BUKAN cuma default parameter os.getenv() - GUI
    # Pengaturan nulis SEMUA field ke .env tiap Simpan (termasuk yang
    # dibiarkan kosong apa adanya), jadi kalau cuma andalkan default
    # parameter os.getenv() (yang CUMA jalan kalau key-nya TIDAK ADA sama
    # sekali di .env, bukan kalau ada-tapi-kosong), field ini bisa diam-diam
    # kosong melompong walau togglenya ON.
    BLOCK_THIRD_PARTY_DOMAINS_LIST: str = (
        os.getenv("BLOCK_THIRD_PARTY_DOMAINS_LIST", "").strip() or _DEFAULT_BLOCKED_DOMAINS
    )

    # --- Worker MDCP Random (Master Data Control Panel) - lihat worker.py ---
    # Alamat dasar panel, tanpa "/api/v1" di belakang. Kosong = worker.py
    # tidak bisa start. Sama persis dengan pasangan "Worker MDCP Random" di
    # project Host yang lebih besar (folder antrian & key tabel di bawah
    # memang pasangan khusus random, biar bisa pakai .env yang sama).
    MDCP_URL: str = os.getenv("MDCP_URL", "")
    MDCP_API_KEY: str = os.getenv("MDCP_API_KEY", "")
    MDCP_CATEGORY: str = os.getenv("MDCP_CATEGORY", "").strip() or "extracted"
    # Folder antrian masuk (file baru yang belum diproses) dan folder klaim
    # (file dipindah ke sini begitu worker mulai memprosesnya, supaya kalau
    # worker restart di tengah jalan, file itu tidak ke-ambil dobel).
    MDCP_FOLDER_QUEUE_RANDOM: str = os.getenv("MDCP_FOLDER_QUEUE_RANDOM", "").strip() or "extract_random"
    MDCP_FOLDER_PROCESSING_RANDOM: str = os.getenv("MDCP_FOLDER_PROCESSING_RANDOM", "").strip() or "extract_random_processing"
    # Berapa file diambil sekaligus per putaran.
    MDCP_BATCH_SIZE: int = int(os.getenv("MDCP_BATCH_SIZE", "10"))
    # Detik tidur kalau antrian lagi kosong, sebelum cek lagi.
    MDCP_POLL_INTERVAL: int = int(os.getenv("MDCP_POLL_INTERVAL", "10"))
    # Worker jalan 24/7 TANPA PERNAH restart Chrome (beda dari main.py yang
    # Chrome-nya mati total tiap 1 run selesai) - Chrome nyala berjam-jam/
    # berhari-hari nemenin ribuan login bisa numpuk proses chrome.exe.
    # Safety net: restart Chrome (browser.close() lalu buka baru) tiap
    # sekian akun KUMULATIF sudah diproses. 0 = nonaktif.
    MDCP_BROWSER_RESTART_INTERVAL: int = int(os.getenv("MDCP_BROWSER_RESTART_INTERVAL", "300"))

    # --- Tabel Data Host MDCP (lihat core/mdcp_table_client.py) ---
    # TAMBAHAN di luar data/hasil/success* lokal, BUKAN pengganti. success
    # dan success_sepertinya dikirim ke 2 TABEL BERBEDA (karena di sistem
    # MDCP, 1 API key = 1 tabel tujuan). Kosong = fitur ini nonaktif.
    MDCP_TABLE_ENABLED: bool = os.getenv("MDCP_TABLE_ENABLED", "true").lower() == "true"
    MDCP_TABLE_API_KEY_SUCCESS_RANDOM: str = os.getenv("MDCP_TABLE_API_KEY_SUCCESS_RANDOM", "")
    MDCP_TABLE_API_KEY_SEPERTINYA_RANDOM: str = os.getenv("MDCP_TABLE_API_KEY_SEPERTINYA_RANDOM", "")

    # --- Banned Hosting (lihat core/banned_hosting.py & banned_hosting_sync.py) ---
    # Domain yang di-skip TOTAL (tidak pernah dicoba login sama sekali).
    # Dipisah jadi 2 PERAN, supaya aman dijalankan di RATUSAN RDP sekaligus
    # tanpa rebutan/race:
    #
    # 1) banned_hosting_sync.py (SATU proses saja, di 1 tempat terpusat -
    #    BUKAN di tiap RDP) - claim dari tabel MDCP KHUSUS (API key ini),
    #    lalu upload hasil gabungannya sebagai 1 file .txt ke sistem Files
    #    MDCP (folder di bawah) buat dibaca RDP-RDP. Cuma proses ini yang
    #    peduli soal "claim"/"taken" - sekali diambil, permanen hilang
    #    dari antrian, makanya HARUS cuma 1 proses yang claim.
    MDCP_TABLE_API_KEY_BANNED_HOSTING: str = os.getenv("MDCP_TABLE_API_KEY_BANNED_HOSTING", "")
    # Detik jeda antar claim+upload ulang - dipakai banned_hosting_sync.py.
    MDCP_BANNED_HOSTING_POLL_INTERVAL: int = int(os.getenv("MDCP_BANNED_HOSTING_POLL_INTERVAL", "300"))
    #
    # 2) Tiap RDP (main.py/worker.py, boleh ratusan sekaligus) - CUMA
    # download file broadcast itu (pakai MDCP_API_KEY yang sama dengan
    # extract_random, category tetap "extracted" tapi folder beda) -
    # operasi baca, aman diulang berapa pun banyak RDP tanpa race sama
    # sekali, karena tidak ada yang ditulis/dihapus/di-claim.
    MDCP_BANNED_HOSTING_FOLDER: str = os.getenv("MDCP_BANNED_HOSTING_FOLDER", "").strip() or "banned_hosting_shared"
