# Host-Random - Auto Login Hosting (Mode Random)

> **Catatan (repo `host-demo`)**: folder ini sekarang bagian dari
> `host-demo/` (lihat [README root](../README.md)), bukan repo standalone
> lagi. `modules/dashboard.py` sekarang delegasi ke `../shared/dashboard.py`,
> dan deteksi Cloudflare/2FA/429 di `modules/login.py`/`core/pipeline.py`
> delegasi ke `../shared/block_detection.py` — lihat README root sebelum
> ubah logic deteksi di situ. Fixture testing `contoh/` SENGAJA tidak ada
> di git (data sensitif, harus di-copy manual lokal). Sisanya di bawah
> (cara setup/jalankan dari dalam folder ini) tetap berlaku apa adanya.

Versi standalone yang difokuskan HANYA pada "Mode Random": tiap baris akun
sudah lengkap bawa URL login-nya sendiri (`url|username|password`), tidak
ada mapping `url.txt` seperti Mode Target di proyek `Host` yang lebih
besar. Ada 2 cara jalan: `main.py` (sekali jalan, baca
`data/accounts-random/*.txt` lokal) dan `worker.py` (24/7, narik antrian
dari Master Data Control Panel/MDCP). Tidak ada GUI atau verifikasi OCR
di sini - cuma mesin login + verifikasi dashboard Playwright yang bersih,
plus worker MDCP Random.

## Struktur

```
host-random/
├── main.py              # Entry point mode lokal - baca data/accounts-random/*.txt, proses, keluar
├── worker.py            # Entry point mode MDCP Random (24/7, narik file dari panel)
├── config/
│   ├── settings.py      # Konfigurasi dari .env
│   ├── selectors.py     # CSS selectors (login.json, dashboard.json)
│   ├── fingerprint.py    # Profil fingerprint & stealth (fingerprint.json)
│   └── accounts.py      # Parser file akun + pencatat url-random.txt
├── core/
│   ├── browser.py             # Playwright browser manager (Chromium bawaan Playwright)
│   ├── stealth.py             # Wrapper playwright-stealth
│   ├── pipeline.py            # Logic login per akun + penulisan hasil
│   ├── dedup.py               # Ledger anti-duplikat (data/sudah_diproses.txt) - dipakai worker.py
│   ├── mdcp_client.py         # Client API Master Data Control Panel (list/download/confirm/delete file)
│   ├── mdcp_table_client.py   # Titip hasil ke Tabel Data Host MDCP
│   └── banned_hosting.py      # Daftar domain yang di-skip total (claim dari Tabel Data Host MDCP)
├── modules/
│   ├── login.py         # Login handler dengan retry
│   └── dashboard.py     # Verifikasi dashboard (Services/Domains)
├── utils/
│   ├── logger.py        # Logging ke console & file
│   └── paths.py         # Lokasi data/config/logs terpusat
├── logs/                 # Log harian otomatis
├── data/
│   ├── accounts-random/  # Taruh file akun .txt di sini (nama bebas) - mode lokal & staging worker
│   ├── url-random.txt        # Dicatat otomatis - domain yang terbukti cocok
│   ├── sudah_diproses.txt    # Ledger anti-duplikat - mode worker
│   ├── mdcp_pending.txt      # File sisa worker yang belum tuntas (recovery crash)
│   ├── banned_hosting.txt    # Cache domain banned (menumpuk permanen, hasil claim dari MDCP)
│   └── hasil/
│       ├── success/             # url|username|password (dashboard terkonfirmasi)
│       └── success-sepertinya/  # form hilang tapi dashboard belum terkonfirmasi
├── .env / .env.example
└── requirements.txt
```

## Instalasi

```bash
pip install -r requirements.txt
playwright install chromium
```

Browser yang dipakai adalah **Chromium bawaan Playwright**
(`playwright.chromium.launch`) - sama persis pendekatannya dengan proyek
referensi `otomation-host-main`. Tidak ada lagi ketergantungan ke Google
Chrome asli yang terinstall di komputer, jadi `playwright install
chromium` di atas WAJIB dijalankan sekali setelah `pip install`.

Salin `.env.example` ke `.env` sebelum menjalankan.

## Data akun

Taruh berapa pun file `.txt` (nama bebas) di `data/accounts-random/`.
Tiap baris format baku (format ini TIDAK diubah/diabaikan, hasil ekstraksi
internal):

```
https://situs-a.com/login|user1|pass1
https://situs-b.com/login:user2:pass2
situs-c.com/login user3:pass3
```

Semua `.txt` otomatis terbaca. Tiap file diproses **penuh dulu** (semua
akunnya, urutan diacak di dalam file itu sendiri), baru dihapus setelah
selesai - lalu lanjut ke file berikutnya. Supaya run berikutnya tidak
mengulang akun yang sama.

## Jalankan

Mode lokal (sekali jalan, baca `data/accounts-random/*.txt`):
```bash
python main.py
```

Mode worker 24/7 (lihat bagian "Worker MDCP Random" di bawah):
```bash
python worker.py
```

## Verifikasi Login & Hasil

| Status | Kondisi | Disimpan? |
|---|---|---|
| `success` | Dashboard terdeteksi (`config/dashboard.json`) | `data/hasil/success/*.txt` |
| `success_sepertinya` | Form login hilang, dashboard belum terdeteksi, tidak ada `login_error`/`two_fa` | `data/hasil/success-sepertinya/*.txt` |
| `empty` | Dashboard terdeteksi tapi tile Services & Domains sama-sama 0 | Tidak disimpan |
| `failed` | Username/password masih ada setelah submit, `login_error`/`two_fa`/Cloudflare challenge terdeteksi, atau error lain | Tidak disimpan |
| `skipped` | Domain akun ada di `data/banned_hosting.txt` - TIDAK PERNAH dicoba login sama sekali | Tidak disimpan |

Format baris file hasil: `url|username|password`. Kalau `SCREENSHOT=true`
di `.env`, formatnya jadi `nomor|url|username|password` dan tiap akun
yang disimpan di-screenshot dashboard-nya ke `data/screenshots/success/`
atau `data/screenshots/success-sepertinya/` (nomor file cocok dengan
nomor baris di txt-nya).

Setiap akun yang lolos sampai dashboard (status `success` atau `empty`)
dicatat ke `data/url-random.txt` (format `domain -> url`) - berguna
untuk tahu domain mana yang panel/form-nya sudah terbukti cocok dengan
selector proyek ini. Domain BARU yang sama juga dititipkan ke Tabel
Data Host MDCP (`MDCP_TABLE_API_KEY_URL_RANDOM`) sebagai 2 kolom
terpisah - `{"domain": "example.com", "url": "https://example.com/login"}`,
BUKAN 1 string gabungan seperti di file lokal. Kosongkan key-nya untuk
menonaktifkan (file lokal tetap jalan seperti biasa).

## Arsitektur Browser

Satu instance **Chromium bawaan Playwright** dijalankan lewat
`playwright.chromium.launch()` - lihat `core/browser.py`. Tiap akun dapat
`BrowserContext` sendiri (profil kosong & terisolasi, setara incognito)
di instance Chromium yang sama; jumlah akun diproses bersamaan diatur
`MAX_PARALLEL`. Playwright sendiri yang mengatur lifecycle proses
browser-nya - tidak ada subprocess manual, port CDP, atau folder profil
sisa yang perlu dibersihkan.

## Worker MDCP Random (`python worker.py`)

Mode ini narik file akun dari **Master Data Control Panel** (MDCP, proyek
terpisah) lewat API, bukan dari `data/accounts-random/` secara manual.
Jalan **24/7** dalam satu loop tanpa henti:

```
selamanya:
    1. Ambil maksimal MDCP_BATCH_SIZE (default 10) file dari folder
       antrian MDCP_FOLDER_QUEUE_RANDOM (kategori MDCP_CATEGORY) - yang
       paling lama diupload duluan.
    2. Kalau antrian kosong -> tidur MDCP_POLL_INTERVAL detik, ulang.
    3. Tiap file diklaim dulu (dipindah ke MDCP_FOLDER_PROCESSING_RANDOM)
       SEBELUM didownload - kalau worker restart di tengah jalan, file
       ini tidak akan ke-ambil dobel di putaran berikutnya.
    4. Isi tiap file di-download, diverifikasi checksum, disimpan ke
       data/accounts-random/, lalu di-parse (format sama: url|user|pass
       atau url:user:pass per baris).
    5. Baris yang akunnya SUDAH PERNAH dicoba (tercatat di
       data/sudah_diproses.txt) dilewati - tidak dibuka browsernya sama
       sekali.
    6. Sisa akun baru dari ke-10 file itu diproses bareng (satu Chrome
       dipakai terus, konkurensi diatur MAX_PARALLEL) - hasilnya masuk
       ke data/hasil/success*/.
    7. Tiap akun yang baru selesai dicoba (apapun hasilnya) langsung
       dicatat ke data/sudah_diproses.txt.
    8. Tiap file yang sudah didownload dianggap tuntas - transfer-nya
       di-confirm lalu filenya dihapus permanen dari MDCP.
    9. Kembali ke langkah 1.
```

Kalau klaim/download 1 file gagal, file itu TIDAK ikut diproses, dibiarkan
di folder "processing" (atau tetap di antrian kalau klaimnya yang gagal)
supaya bisa dicek manual - tidak menghentikan worker secara keseluruhan.
Kalau worker mati di tengah jalan setelah file sempat didownload+dihapus
dari MDCP tapi belum tuntas diproses, path-nya tercatat di
`data/mdcp_pending.txt` dan diproses duluan begitu worker start lagi.

## Tabel Data Host MDCP (hasil sukses/sepertinya titip ke tabel)

Selain disimpan lokal ke `data/hasil/success/*.txt` dan
`data/hasil/success-sepertinya/*.txt` seperti biasa (baik lewat `main.py`
maupun `worker.py`), tiap akun yang hasilnya `success` atau
`success_sepertinya` **juga** langsung dititipkan (format
`{"url", "user", "password"}`) ke fitur **Tabel Data Host** di panel MDCP
(`POST /api/v1/tables/rows`) lewat `core/mdcp_table_client.py`. Ini
TAMBAHAN, bukan pengganti - penyimpanan lokal tetap jalan apa adanya.
Kalau pengiriman ke MDCP gagal (key kosong/salah, network error, dst),
cuma dicatat sebagai `WARNING` di log - **tidak pernah** menggagalkan
proses login yang sedang berjalan.

## Banned Hosting (domain yang tidak pernah dicek)

Domain di sini di-skip TOTAL - tidak pernah dicoba login sama sekali.
Sumbernya fitur "Tabel Data Host" MDCP (`GET /api/v1/tables/rows`, pakai
`MDCP_TABLE_API_KEY_BANNED_HOSTING`) lewat `core/banned_hosting.py`.

`GET /tables/rows` itu MURNI BACA (SELECT doang di server, tidak pernah
mengubah status baris apa pun) - beda sama `POST /tables/rows/claim`
yang menandai baris jadi "taken" permanen. Makanya aman dipanggil
berapa pun banyak RDP sekaligus (10, 100, ribuan) tanpa rebutan sama
sekali - semua RDP bakal selalu lihat daftar yang SAMA PERSIS, karena
tidak ada yang pernah "diambil" dari siapa pun.

Alurnya:

1. Tiap kali sync (sekali di awal, **lagi tiap 1 file/batch akun
   selesai diproses**, dan fallback berkala tiap
   `MDCP_BANNED_HOSTING_POLL_INTERVAL` detik selama `worker.py` jalan
   24/7), domain BARU (belum ada di cache lokal) ditambahkan
   **permanen** ke `data/banned_hosting.txt` - menumpuk terus, tidak
   pernah dihapus.
2. **Sebelum** akun mana pun diproses (sebelum browser dibuka sama
   sekali), URL-nya dicocokkan ke isi `data/banned_hosting.txt` -
   **substring match** (mis. domain banned `changeip.com` bikin URL APA
   PUN yang mengandung teks itu ikut ter-skip, bukan cuma yang persis
   sama).
3. Yang cocok langsung berstatus `skipped` - tidak buka tab, tidak
   antre slot `MAX_PARALLEL`, tidak disimpan ke mana pun.

Kosongkan `MDCP_TABLE_API_KEY_BANNED_HOSTING` di `.env` untuk
menonaktifkan (tidak ada akun yang di-skip).

## Konfigurasi (.env)

| Variable | Default | Keterangan |
|---|---|---|
| `LOGIN_TIMEOUT` | 30 | Timeout navigasi halaman login (detik) |
| `FORM_TIMEOUT` | 8 | Batas MAKSIMAL cari field username/password/tombol submit & settle DOM setelah submit (detik) |
| `RETRY_COUNT` | 3 | Jumlah percobaan login |
| `RETRY_DELAY` | 5 | Jeda antar retry (detik) |
| `ACCOUNT_HARD_TIMEOUT` | 240 | Batas waktu keras 1 akun dari awal sampai akhir (detik) - jaring pengaman kalau Chromium macet total |
| `HEADLESS` | true | Jalankan Chromium tanpa tampilan GUI |
| `SLOW_MO` | 0 | Delay antar aksi (ms, untuk debug) |
| `MAX_PARALLEL` | 3 | Jumlah akun diproses bersamaan |
| `DEBUG` | false | `true` = log detail + browser/tab TIDAK ditutup otomatis |
| `SCREENSHOT` | false | `true` = ambil screenshot dashboard per akun yang disimpan |
| `BLOCK_IMAGES_FONTS` | false | Blokir gambar/media/font (CSS tetap load biar screenshot rapi) - lebih ringan, tapi sinyal anti-bot |
| `BLOCK_THIRD_PARTY_DOMAINS` | false | Blokir domain pihak ketiga non-esensial (live chat, ads, tracker) |
| `BLOCK_THIRD_PARTY_DOMAINS_LIST` | (daftar default) | Daftar domain kustom, pisah koma |
| `MDCP_URL` | (wajib untuk worker.py) | Alamat dasar panel MDCP, tanpa `/api/v1` |
| `MDCP_API_KEY` | (wajib untuk worker.py) | API key dengan scope `files:read`, `files:write`, `files:delete` |
| `MDCP_CATEGORY` | `extracted` | Kategori file di MDCP |
| `MDCP_FOLDER_QUEUE_RANDOM` | `extract_random` | Folder antrian masuk |
| `MDCP_FOLDER_PROCESSING_RANDOM` | `extract_random_processing` | Folder klaim (lagi diproses) |
| `MDCP_BATCH_SIZE` | 10 | Jumlah file diambil per putaran |
| `MDCP_POLL_INTERVAL` | 10 | Detik tidur kalau antrian kosong |
| `MDCP_BROWSER_RESTART_INTERVAL` | 300 | Restart Chromium otomatis tiap sekian akun kumulatif diproses (0 = nonaktif) |
| `MDCP_TABLE_ENABLED` | true | Aktifkan/nonaktifkan titip hasil ke Tabel Data Host MDCP |
| `MDCP_TABLE_API_KEY_SUCCESS_RANDOM` | (kosong = nonaktif) | Tabel tujuan hasil `success` |
| `MDCP_TABLE_API_KEY_SEPERTINYA_RANDOM` | (kosong = nonaktif) | Tabel tujuan hasil `success_sepertinya` |
| `MDCP_TABLE_API_KEY_URL_RANDOM` | (kosong = nonaktif) | Tabel tujuan url-random.txt, format `{domain, url}` |
| `MDCP_TABLE_API_KEY_BANNED_HOSTING` | (kosong = nonaktif) | Tabel sumber domain banned (claim, arahnya BACA dari MDCP) |
| `MDCP_BANNED_HOSTING_POLL_INTERVAL` | 300 | Detik jeda antar sync ulang (fallback) banned hosting selama worker.py jalan 24/7 |
