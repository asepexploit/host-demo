# PROSES.md — Catatan progres restrukturisasi host-demo

> File ini WAJIB diupdate tiap ada keputusan/langkah penting, supaya kalau
> sesi kerja terputus, semua masih bisa dilanjutkan tanpa lupa konteks.

## Latar belakang

- Dulu ada 2 project terpisah (2 repo GitHub beda):
  - `host-random` (branch `main`) — sistem "Mode Random", tiap baris akun
    punya URL login sendiri-sendiri. Arsitektur: class-based, asyncio.
  - `otomation-host-main-v2` (branch `master`) — sistem "Target". Arsitektur:
    function-based, colorama print().
- Masalah nyata yang kejadian berkali-kali sepanjang sesi sebelumnya: logic
  deteksi dashboard (Services/Domains) DUPLIKAT di 2 tempat. Tiap fix bug
  harus di-port manual ke 2 repo — rawan kelupaan salah satu.
- Solusi yang disepakati user: gabung jadi 1 repo baru `host-demo` dengan
  struktur folder:
  ```
  host-demo/
  ├── target/   <- isi otomation-host-main-v2 (app/, checker.py, dll)
  ├── random/   <- isi host-random (modules/, core/, main.py, dll)
  └── shared/   <- logic deteksi yang SAMA dipakai keduanya (BARU, sedang dibuat)
  ```

## Yang SUDAH selesai

1. ✅ Backup branch `main-backup` di-push ke `host-random` (commit `5d21a45`)
   dan `otomation-host-main-v2` (commit `ca6ca92`) — titik aman sebelum
   perombakan besar.
2. ✅ Repo baru `host-demo` dibuat & di-push ke
   `https://github.com/asepexploit/host-demo` (branch `main`), struktur:
   - `target/` = hasil `git subtree split --prefix=target` dari
     `otomation-host-main` (supaya tidak double-nested `target/target/`),
     lalu `git subtree add` ke `host-demo/target` — histori commit asli
     tetap ada.
   - `random/` = hasil `git subtree add --prefix=random` dari `host-random`
     branch `main` — histori commit asli tetap ada.
   - Dicek: TIDAK ada `.env` atau file sensitif lain yang ikut ter-track.
   - Force-push dilakukan (remote `host-demo` sebelumnya cuma ada 1 commit
     auto README dari GitHub, tidak nyambung histori) — user sudah
     konfirmasi via AskUserQuestion sebelum force push.
3. ✅ (Dari sesi sebelumnya, SEBELUM repo digabung) Audit teliti 29 demo
   WHMCS nyata di `host-random/contoh/` → banyak bug fix di
   `modules/dashboard.py` (host-random) lalu di-port manual ke
   `otomation-host-main/app/dashboard.py` + `app/selectors.py`. Detail
   lengkap ada di commit message `5d21a45` dan `ca6ca92`.

## Sedang dikerjakan SEKARANG

**Tujuan:** bikin `host-demo/shared/` — modul Python berisi logic deteksi
yang dipakai BERSAMA oleh `target/` dan `random/`, supaya tidak perlu lagi
port manual 2x tiap ada fix.

**Keputusan scoping** (supaya tidak kebablasan/resiko regresi):
- Yang DIJADIKAN shared (stateless, cuma terima `page` Playwright +
  selector/keyword sebagai parameter, TIDAK ada orchestration/retry logic):
  1. **Dashboard stat detection** — `detect_dashboard_stats`, `DashboardStats`
     (sudah `int | None`-safe, LIHAT sesi sebelumnya), `_find_tile_stat`,
     `_detect_via_action_links`, `_detect_via_tile_scan`,
     `_detect_via_modern_cards`, `has_generic_dashboard_stats`,
     `_first_nonempty_text`, `_first_digit_text`, dkk. Ini paling matang &
     sudah diuji ke 29 demo nyata — jadi dasar canonical implementation.
     Sumber: `target/app/dashboard.py` (versi final sesi sebelumnya, SUDAH
     `int | None`-safe) — diambil AS-IS jadi `shared/dashboard.py`.
  2. **Block/challenge detection** — deteksi Cloudflare, 2FA, rate-limit
     429. Sumber: `target/app/checker.py` punya versi lebih lengkap
     (`_is_cloudflare_page`, `_is_two_factor_page`, `_is_rate_limited_page`,
     `_get_block_reason`) dibanding `random/modules/login.py` +
     `random/core/pipeline.py` (CF only + 2FA terpisah, tanpa 429 eksplisit)
     — jadi `target` punya versi yang dipakai acuan.
  3. **Selector/keyword constants** yang dipakai poin 1 & 2 di atas
     (`TILE_SELECTOR`, `STAT_SELECTOR`, `TITLE_SELECTOR`,
     `ACTIVE_STAT_SELECTOR`, `SERVICE_TITLE_KEYWORDS`,
     `DOMAIN_TITLE_KEYWORDS`, `WHMCS_MODERN_*`, `CLOUDFLARE_*`, `TWO_FA_*`,
     `RATE_LIMIT_*`, `USER_SELECTORS`, `PASS_SELECTORS`, `SUBMIT_SELECTORS`,
     `ERROR_ALERTS`). Sumber: `target/app/selectors.py` (paling lengkap).

- Yang SENGAJA TIDAK dipaksa jadi shared (biar tidak resiko regresi tanpa
  testing budget yang cukup):
  - Orchestration/retry logic login (`random/modules/login.py`'s
    `LoginHandler` class dengan RETRY_COUNT vs `target/app/checker.py`'s
    inline single-attempt flow) — gaya beda, logic bisnis beda, TETAP di
    masing-masing sistem, tapi akan dipanggilkan ke primitive shared di atas.
  - WHMCS admin-panel-specific constants (`WHMCS_USER_SELECTORS`,
    `WHMCS_PANEL_INDICATORS`, dkk di `target/app/whmcs.py` /
    `app/selectors.py`) — ini fitur KHUSUS `target` (cek admin panel
    terpisah dari clientarea), `random` tidak ada fitur ini sama sekali.
    TIDAK dipindah ke shared.
  - `random`'s config JSON (`config/login.json`, `config/dashboard.json`)
    — TETAP dipertahankan sebagai cara `random` override/extend selector
    tanpa ubah kode. Tapi untuk LOGIC DETEKSI-nya (bukan sekadar daftar
    selector), `random` akan import dari `shared/`.

**Langkah teknis import antar-folder:**
`shared/` adalah package top-level di root `host-demo/`, sejajar dengan
`target/` dan `random/`. Supaya `target/datahost.py` (dijalankan dari dalam
folder `target/`) dan `random/main.py` (dijalankan dari dalam folder
`random/`) bisa `import shared`, masing-masing entry point ditambah
baris di paling atas:
```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
```
(insert folder `host-demo/` ke `sys.path`, sebelum import lain.)

**Status progres konkret saat ini:**
- [x] `shared/__init__.py` — dibuat
- [x] `shared/selectors.py` — dibuat dari `target/app/selectors.py` + TAMBAHAN
      penting: keyword Mandarin (服务/网域/域名) yang cuma ada di
      `random/modules/dashboard.py`'s `_SERVICE_TITLE_KEYWORDS`/
      `_DOMAIN_TITLE_KEYWORDS` (fix bug lama soal panel berbahasa Mandarin)
      — HARUS dipertahankan, sempat hampir kelewat kalau tidak dicek manual.
      Juga tambah `.dashboard-tile` ke `TILE_SELECTOR` (no-op aman, cuma
      konsistensi, karena h1/p sudah tidak ada di STAT/TITLE_SELECTOR).
- [x] `shared/dashboard.py` — dibuat (copy persis dari `target/app/dashboard.py`
      versi final sesi sebelumnya, sudah `int | None`-safe)
- [x] `shared/block_detection.py` — dibuat (`is_cloudflare_page`,
      `is_two_factor_page`, `is_rate_limited_page`, `get_block_reason`,
      diambil dari versi `target/app/checker.py` yang lebih lengkap)
- [x] Wiring `target/app/dashboard.py` → thin re-export dari `shared.dashboard`
- [x] Wiring `target/app/selectors.py` → re-export dari `shared.selectors`,
      sisa constant WHMCS-admin-only (`WHMCS_USER_SELECTORS` dkk) tetap lokal
- [x] Wiring `target/app/checker.py` → `_get_block_reason` sekarang import
      `shared.block_detection.get_block_reason`, 4 fungsi inline lama dihapus,
      import `re` yang jadi tidak terpakai juga dihapus
- [x] Wiring `target/datahost.py` sys.path bootstrap (insert `host-demo/`
      root ke sys.path SEBELUM `from app.runner import run`)
- [x] Wiring `random/modules/dashboard.py` → `DashboardVerifier.get_stats()`
      sekarang delegasi ke `shared.dashboard.detect_dashboard_stats()`.
      `verify()`/`stats_are_empty()`/`is_empty_account()` TETAP lokal (lihat
      alasan di bawah). Semua private method lama (`_stat_via_action_link`,
      `_stat_via_tile_scan`, `_stat_via_modern_cards`, `_first_nonempty_text`,
      dkk — >500 baris) DIHAPUS, diganti 1 panggilan ke shared.
- [x] Wiring `random/main.py` + `random/worker.py` sys.path bootstrap
- [ ] `random/modules/login.py` (`_cloudflare_challenge_visible`) dan
      `random/core/pipeline.py` (`_login_error_visible`, `_two_fa_visible`)
      BELUM di-wire ke `shared/block_detection.py` — SENGAJA ditunda.
      Alasan: selector-nya random/ sumbernya JSON config
      (`config/login.json`), target/ hardcode Python list — unifikasi penuh
      butuh keputusan arsitektur (JSON tetap jadi sumber, atau pindah semua
      ke Python) yang belum dibahas user, risiko regresi kalau buru-buru.
      shared/block_detection.py SUDAH ADA & terpakai (di target/), tinggal
      wiring random/ menyusul kalau user minta lanjut.
- [x] Test ulang ke 29 demo nyata (masih dari folder asli
      `C:\xampp\htdocs\Project-Hilang\host-random\contoh\` via path absolut,
      BUKAN dari `host-demo/random/contoh/` yang belum ada — lihat "Keputusan
      terbuka" di bawah) — HASIL KONSISTEN dengan sebelum refactor, KECUALI:
      **BUG DITEMUKAN & DIPERBAIKI saat testing**: `DashboardVerifier.get_stats()`
      awalnya langsung `return result.services, result.domains` dari
      `shared.dashboard.detect_dashboard_stats()` TANPA cek `panel_detected`.
      `detect_dashboard_stats()` balikin `services=0, domains=0` sebagai
      PLACEHOLDER kalau `panel_detected=False` (aman di target/ karena baris
      itu tidak pernah dibaca saat `panel_detected` False — checker.py pakai
      `has_generic_dashboard_stats()` di cabang itu). Tapi di random/,
      `verify()` (cek terpisah, lebih longgar) bisa return True duluan lalu
      `get_stats()` dipanggil tanpa peduli `panel_detected` dari shared - demo11/
      13/16/26/27 jadi SALAH kebaca `services=0, domains=0` → `stats_are_empty()`
      = True → disangka KOSONG padahal genuinely cuma tidak terbaca. SUDAH
      DIPERBAIKI: `get_stats()` sekarang cek `if not result.panel_detected:
      return None, None` dulu. Diverifikasi ulang, hasil sekarang benar
      (demo11/13/16/26/27 kembali `empty=False`, konsisten sebelum refactor).
- [x] `python -m py_compile` semua file yang diubah — semua OK
- [x] Commit + push ke `host-demo` — SELESAI, commit `e1a382b`, branch `main`

## Sesi lanjutan: "sempurnakan semua" (nyempurnain demo yang masih ambigu)

User minta sempurnakan SEMUA hasil deteksi 29 demo. Hasil investigasi +
fix per demo:

- **demo28**: TIDAK ADA file HTML-nya sama sekali (cuma folder asset
  `demo28_files/` tanpa `demo28.html`). Bukan bug kode - perlu di-"Save As"
  ulang kalau mau dimasukkan.
- **demo8 domains**: BUKAN bug - panel ini genuinely CUMA punya 3 tile
  (Serviços/Ingressos/Faturas), tidak ada tile Domains SAMA SEKALI di
  dashboard-nya. `domains=None` sudah benar.
- **demo9**: table-based (`#servicesTable` - daftar baris per service,
  bukan tile angka), status "Suspenso" semua. BELUM diimplementasikan -
  butuh layer deteksi baru (hitung baris tabel) + keputusan semantik
  (service "Suspenso"/suspended dihitung "ada" atau "kosong"?) yang belum
  dikonfirmasi user. DITUNDA, bukan lupa.
- **demo26/27**: BUKAN dashboard WHMCS asli - halaman marketing publik
  tema "Hostina" (Arab), stat "+3"-nya decorative/sama di 4 tempat beda.
  SENGAJA tidak "disempurnakan" - bukan bug, cuma bukan subjek yang valid
  buat dideteksi.
- **demo11, demo13, demo16**: FIXED. Ketiganya pakai class/struktur yang
  DIVERIFIKASI unik (cuma ada di 1 demo masing-masing, cek manual via
  grep ke semua 29 file) sebelum ditambahkan, supaya tidak mengulang
  insiden regresi sebelumnya (`div[class*=col]`, bare `h1`/`p`):
  - `shared/dashboard.py::_detect_via_action_links` - tambah 2 kandidat
    container baru: `a.stat-card[href*='{href_key}']` (demo13) dan
    `.vx-command-bar a[href*='{href_key}']` (demo11). Plus tambah
    fallback ekstraksi lewat `STAT_SELECTOR` (broader, termasuk
    `strong`/`.stat-value`) sebelum nyerah - fallback lama cuma cek
    literal `.stat`/`.title`.
  - `shared/selectors.py::STAT_SELECTOR` - tambah `h1.timer` (demo16,
    class "timer" = count-up JS, DIVERIFIKASI unik).
  - `shared/selectors.py::TITLE_SELECTOR` - tambah `h1.timer ~ p` (demo16,
    sibling selector, BUKAN scoped-descendant - lihat bug di bawah).
  - **BUG DITEMUKAN & DIPERBAIKI saat testing**: percobaan pertama pakai
    `.dashboard-tile h1.timer` / `.dashboard-tile .content p` (prefix
    class tile-nya) - GAGAL, karena saat selector ini dievaluasi via
    `tile.locator(...)`, scope-nya SUDAH di dalam elemen `.dashboard-tile`
    itu sendiri, jadi butuh ancestor `.dashboard-tile` LAGI di dalamnya
    (tidak pernah ada) → tidak pernah match. Fixed: pakai selector
    SIBLING (`h1.timer`, `h1.timer ~ p`) yang tidak butuh ancestor
    tambahan, aman karena `h1.timer` sendiri sudah unik secara global.
  - **BUG KEDUA DITEMUKAN & DIPERBAIKI**: setelah selector-nya benar,
    `h1.timer`'s `text_content()` kebaca "0" (SALAH, harusnya "4") -
    ternyata ini widget count-up JS (`data-from="0" data-to="4"
    data-speed="2500"`) yang mulai dari 0 dan animasi ke angka final
    selama 2.5 detik; `page.goto(wait_until="domcontentloaded")` kebaca
    SAAT animasi baru mulai (masih "0"), BUKAN nilai final. Fixed: baca
    atribut `data-to` langsung (nilai final yang pasti, tidak tergantung
    timing animasi) SEBELUM fallback ke text_content().
  - Hasil akhir setelah semua fix (diverifikasi ulang ke 29 demo, target/
    DAN random/ - keduanya identik, TIDAK ADA regresi ke demo lain):
    - demo11: services=3, domains=None (genuinely tidak ada tile Domains
      di command-bar-nya - BUKAN bug, confirmed via cek manual HTML).
    - demo13: services=9, domains=3 (sesuai ground truth yang pernah
      ditemukan manual sebelumnya).
    - demo16: services=4, domains=1 (sesuai ground truth).

**Update: demo9 juga FIXED** (user minta lanjut "demo 9 supportkan dong").
Investigasi ulang ternyata demo9 TERNYATA bukan cuma tabel - ada tile
biasa juga: `.cloud-metric-card` (wrapper) > `.cloud-metric-label`
("Services"/"Domains") + `.cloud-metric-value` ("3"/"1"). Jauh lebih
simpel dari rencana awal (hitung baris tabel + keputusan semantik status
"Suspenso") - TIDAK PERLU layer baru sama sekali, cukup tambah 3 class
yang DIVERIFIKASI unik (cek grep ke semua demo dulu) ke
shared/selectors.py (TILE/TITLE/STAT_SELECTOR) SEPERTI biasa.

PENTING: random/'s `verify()` pakai `config/dashboard.json` SENDIRI
(bukan shared/selectors.py) untuk cek indikator awal - sempat lupa
tambahkan `.cloud-metric-card`/`.cloud-metric-value`/`.cloud-metric-label`
ke situ juga, ketahuan pas test random/ masih `detected=False` padahal
target/ sudah benar. Sudah ditambahkan ke
`random/config/dashboard.json` (indicators + stats), hasil sekarang
SAMA PERSIS keduanya: demo9 services=3, domains=1.

**Status akhir 29 demo setelah "sempurnakan semua":**
24 dari 29 terbaca benar presisi (demo1-8, 10, 12, 14-15, 17-25, 29,
example1, PLUS demo9/11/13/16 yang baru fixed sesi ini). Sisa yang MASIH
belum didukung (dengan alasan jelas, bukan lupa):
- demo26/27: bukan dashboard WHMCS asli (homepage marketing, stat
  decorative) - sengaja tidak dipaksakan, bukan bug.
- demo28: file HTML-nya memang tidak pernah ada (cuma folder asset).
- demo11 domains: genuinely tidak ada tile Domains di command-bar-nya
  (bukan gagal baca, memang tidak ada datanya) - services=3 sudah benar.
- demo8 domains: genuinely tidak ada tile Domains sama sekali di panel
  ini (cuma 3 tile: Services/Tickets/Invoices) - services=3 sudah benar.

## Rapi-rapi struktur (lanjutan, diminta user "ya" untuk prioritas #1-4)

Urutan prioritas yang disarankan & disetujui user: (1) `contoh/` belum ada
di `host-demo` padahal `random/tools/check_demos.py` butuh itu, (2) block-
detection random/ belum di-wire ke shared/, (3) 2 repo lama masih hidup
terpisah, (4) tidak ada README root.

**#1 - SELESAI tapi DIBATALKAN sebagian (keputusan penting user):**
Sempat copy `random/contoh/` (29 demo) + fix sys.path `check_demos.py` -
BERHASIL jalan lokal. TAPI saat push, sistem OTOMATIS blokir dengan alasan
"Sensitive Information Leakage" - masuk akal, karena `contoh/` bukan data
sintetis, isinya 29 halaman dashboard WHMCS hasil "Save As" dari AKUN
NYATA (bisa ada domain/data pihak ketiga asli). User lalu bilang eksplisit
"jangan push dong itu contoh". Keputusan final:
- Commit yang sudah terlanjur dibuat (`498597d`) di-`git reset --soft`
  (BELUM sempat ke-push ke remote, jadi aman di-reset tanpa rewrite
  histori publik).
- `random/contoh/` masuk `.gitignore` root - folder TETAP ADA di disk
  lokal (tools/check_demos.py masih bisa jalan lokal buat testing), TAPI
  TIDAK PERNAH masuk git/GitHub lagi.
- Fix sys.path di `random/tools/check_demos.py` (nambah host-demo/ root,
  bukan cuma random/ root) TETAP disimpan - ini bukan bagian yang
  bermasalah.
- **Konsekuensi penting**: `random/tools/check_demos.py` SEKARANG cuma
  bisa jalan di mesin yang SUDAH punya folder `random/contoh/` lokal
  (manual copy dari `host-random/contoh/` yang asli, atau sumber lain) -
  TIDAK otomatis tersedia kalau `host-demo` di-clone fresh di mesin lain.
  Ini trade-off yang SENGAJA diterima demi keamanan data pihak ketiga.

**#2 - SELESAI**: deteksi Cloudflare/2FA/429 di `random/` disambungkan ke
`shared/block_detection.py`.
- Sebelum nyambungin, dicek dulu: `random/config/login.json`'s
  `two_fa` list ternyata punya selector OTP/verification-code TAMBAHAN
  yang TIDAK ADA di `shared/selectors.py::TWO_FA_SELECTORS` (field
  "otp"/"otp_code"/"otpcode"/"verification_code"/dll). Kalau langsung
  diganti tanpa cek ini, bakal REGRESI (kehilangan cakupan). Fixed:
  selector-selector itu DIGABUNG DULU ke `shared/selectors.py` (jadi
  `target/` juga ikut dapat cakupan tambahan ini), baru `random/`
  disambungkan ke versi shared yang sudah lengkap.
- `cloudflare_challenge` di JSON vs `shared/selectors.py` isinya SAMA
  persis (cuma beda urutan) - aman langsung diganti.
- `random/modules/login.py::_cloudflare_challenge_visible` sekarang
  delegasi ke `shared.block_detection.is_cloudflare_page` (lebih
  lengkap - ada body-marker & title-marker tambahan, bukan cuma 1
  keyword title + selector CSS).
- `random/core/pipeline.py::_two_fa_visible` sekarang delegasi ke
  `shared.block_detection.is_two_factor_page`.
- **Kemampuan BARU ditambahkan ke random/** (sebelumnya TIDAK ADA sama
  sekali): deteksi rate-limit HTTP 429
  (`LoginHandler._rate_limited_visible`, dicek di `execute()` tepat
  setelah cek Cloudflare, sebelum isi form) - pakai
  `shared.block_detection.is_rate_limited_page`.
- `_login_error_visible` (pipeline.py) SENGAJA TIDAK disentuh - beda
  semantik (itu "login gagal karena password salah", BUKAN "block,
  skip akun ini" seperti CF/2FA/429), dan selector JSON-nya (`*:has-text`,
  lebih luas dari `div:has-text` di shared) beda cukup signifikan untuk
  butuh analisis terpisah kalau mau disatukan - ditunda, bukan lupa.
- Diverifikasi: sanity-check manual (fungsi bisa dipanggil tanpa
  exception) + regression 29 demo dashboard (hasil identik, nol regresi -
  perubahan ini tidak menyentuh logic baca stat sama sekali).

**#4 - SELESAI**: README root `host-demo/README.md` dibuat - jelaskan
struktur `target/`+`random/`+`shared/`, beda arsitektur 2 sistem, apa
yang boleh/tidak boleh diubah di `shared/`, dan pointer ke `PROSES.md`.
Juga ditambah catatan banner singkat di `target/README.md` dan
`random/README.md` yang bilang README lama itu sebagian warisan dari
saat masih repo standalone (bagian clone/struktur-repo-GitHub-sendiri
sudah tidak berlaku, bagian cara-jalankan-script masih berlaku).

**#3 - SELESAI (keputusan user)**: ditanya mau diapakan 2 repo lama
(`host-random`, `otomation-host-main-v2`) di GitHub sekarang `host-demo`
sudah jadi gabungannya - opsi yang ditawarkan: archive, biarkan apa
adanya, tambah catatan doang, atau hapus permanen. User pilih **"biarkan
apa adanya"** - kedua repo TETAP writable/aktif, TIDAK ada perubahan apa
pun (tidak di-archive, tidak ditambah catatan). Masing-masing tetap
punya branch `main-backup` dari sebelum sesi restrukturisasi ini mulai.

## Tema baru: "Proservice" (ditemukan dari potongan HTML yang di-paste user)

User paste potongan HTML dashboard yang BELUM ada di 29 demo corpus -
tema WHMCS custom bernama kelas CSS "Proservice". Strukturnya:
```html
<a href="clientarea.php?action=services" class="tile">
    <div class="num"><span>N</span><div><img ...></div></div>
    <span>Services</span>
</a>
```
Belum didukung sebelumnya: keempat lapis deteksi sama sekali tidak kena
- `.tile` DIKENALI sebagai container, tapi label-nya `<span>` POLOS tanpa
class apa pun (tidak match `TITLE_SELECTOR` manapun), dan angkanya
bersarang di `.num > span` (tidak match `STAT_SELECTOR` manapun).

Cek dulu (WAJIB sebelum nambah selector, lihat histori sesi
sebelumnya): class `.num` di-grep ke semua 29 file demo - TIDAK ketemu
sama sekali, aman ditambah tanpa resiko nabrak tema lain.

Fixed - ditambah ke `shared/selectors.py`:
- `STAT_SELECTOR` += `:scope > div.num > span` (angka).
- `TITLE_SELECTOR` += `:scope > span` (label - span POLOS level-atas,
  SAUDARA dari `div.num`, bukan di dalamnya, jadi tidak ketuker sama
  span angka yang bersarang 2 level).
- `:scope >` (bukan `.tile >`) - WAJIB, pola sama seperti kasus
  `h1.timer` demo16 dulu: saat dievaluasi via `tile.locator(...)`, tile
  itu SENDIRI sudah elemen `.tile`, jadi prefix `.tile >` akan minta
  ancestor `.tile` LAGI di dalam scope (tidak pernah ada, tidak akan
  match).

User cuma kirim potongan HTML (bukan file lengkap) - dibuat file HTML
sintetis sendiri di scratchpad (4 tile: Services=3, Domains=1,
Tickets=0, Invoices=5) buat verifikasi. Diverifikasi: `detect_dashboard_
stats()` sekarang balikin `detected=True services=3 domains=1` dari
file sintetis itu, PLUS regression 29 demo asli (hasil identik, nol
regresi - `:scope > span` yang cukup generik ternyata TIDAK nabrak satu
pun tema lain yang sudah didukung).

**Catatan**: karena yang diverifikasi cuma dari snippet+file sintetis
(bukan dashboard WHMCS asli lengkap), kalau nanti dapat file lengkap
tema "Proservice" ini, sebaiknya di-test ulang beneran - jaga-jaga ada
bagian struktur lain (mis. kalau angka "0" dirender beda, atau ada
elemen tersembunyi lain yang kebetulan ikut cocok `:scope > span`) yang
tidak kelihatan dari potongan kecil ini.

## Tema baru 2: panel Rusia (swiper tile, href action=products buat Services)

User paste potongan HTML LAIN lagi (bukan dari 29 demo corpus) - panel
WHMCS Rusia, tile pakai struktur `.stat`/`.title` yang SEBENARNYA sudah
match selector lama, tapi 2 hal baru bikin tetap gagal:

1. Tile Services di-link ke `clientarea.php?action=products` (BUKAN
   `action=services` seperti WHMCS default) - lapis 1
   (`_detect_via_action_links`) cuma tahu `action=services`/
   `action=domains`, jadi tile ini TIDAK PERNAH ketemu untuk Services.
   Lebih parah lagi: begitu lapis 1 berhasil ketemu Domains (href-nya
   `action=domains`, normal), `detected` langsung True dan SELURUH fungsi
   return - lapis 2/3/4 yang mungkin bisa nemu Services lewat keyword
   TIDAK PERNAH dicoba sama sekali. Services jadi permanen `None`
   walau datanya sebenarnya ada & gampang dibaca.
2. Judulnya "Сервисы" (bahasa Rusia) - kata ini TIDAK ada di
   `SERVICE_TITLE_KEYWORDS` (yang ada cuma "услуг"/"услуги", akar kata
   beda dari "сервис").

Dicek dulu (WAJIB sebelum nambah alias href generik kayak "action=
products" - rawan nabrak link LAIN yang tidak terkait, mis. tombol
"Order New Service"): grep "action=products" ke 29 demo - cuma 1
kemunculan (demo23), itu pun link sidebar nav biasa (`class=""`, BUKAN
`class="tile"`) - aman ditambah scoped ke `a.tile[href*=...]` tanpa
resiko ketuker.

Fixed:
- `shared/dashboard.py::_detect_via_action_links` - loop href per label
  diubah jadi LIST alias per label (`("action=services", "action=
  products")` buat "services", bukan cuma 1 href_key per label kayak
  dulu). "action=products" HANYA fallback - dicoba SETELAH "action=
  services" gagal ketemu, bukan dicoba independen, supaya kalau 1
  halaman kebetulan punya KEDUANYA, tile asli (action=services) yang
  tetap dipakai, bukan ketuker.
- `shared/selectors.py::SERVICE_TITLE_KEYWORDS` += "сервис", "сервисы"
  (akar kata Rusia terpisah dari "услуг"/"услуги" yang sudah ada).

Diverifikasi: file HTML sintetis dari potongan user (struktur swiper
asli, nilai di-set beda dari literal "0" di snippet - Services=4,
Domains=2 - supaya bisa pastikan BENERAN kebaca, bukan kebetulan cocok)
sekarang `detected=True services=4 domains=2`. PLUS regression 29 demo
asli (hasil identik persis, termasuk demo23 yang punya kemunculan
"action=products" - tetap `services=1 domains=1` seperti sebelumnya,
tidak ketuker).

## Audit bug (diminta user "analisis dong apakah ada bug")

Analisis menyeluruh `shared/dashboard.py` & `shared/block_detection.py`
- ketemu 2 bug, user bilang "ya" buat diperbaiki dua-duanya.

**Bug #1 (penting) - deteksi parsial di 1 lapis nutup kesempatan lapis
lain.** `detect_dashboard_stats()` versi lama berhenti begitu lapis
PERTAMA yang `detected=True`, walau lapis itu cuma ketemu SATU stat
(mis. Domains ketemu lewat `action=domains`, Services gagal karena
href-nya varian lain) - lapis 2/3/4 yang mungkin bisa ngisi stat yang
hilang TIDAK PERNAH dicoba. Ini akar masalah di balik kasus panel Rusia
sebelumnya (waktu itu ditambal spesifik lewat alias href
"action=products" - tapi tambalan itu cuma nutup 1 kasus, bug
strukturalnya sendiri belum kesentuh).

Fixed: `detect_dashboard_stats()` sekarang MENGGABUNGKAN hasil antar
lapis, bukan berhenti di lapis pertama yang sukses - tiap lapis cuma
boleh ngisi slot yang MASIH `None` (nilai yang sudah ketemu di lapis
LEBIH AWAL, lebih dipercaya, tidak pernah ditimpa lapis belakangan).
Berhenti lebih awal begitu Services DAN Domains dua-duanya sudah
terisi (optimisasi, skip query Playwright yang tidak perlu).

**Bug #2 (kecil, warisan lama, dampak kini sudah tertutup)** -
`is_two_factor_page` di `shared/block_detection.py` punya baris cek
`"input[name='key']" in (await page.content()).lower()` - ini cek
STRING LITERAL syntax CSS selector di teks HTML mentah, BUKAN cek
elemen beneran lewat locator - praktis tidak pernah match (kode mati).
Warisan dari `target/app/checker.py` sebelum sesi ini mulai. Dampaknya
sudah kecil karena `input[name='key']` sudah ditambahkan langsung ke
`TWO_FA_SELECTORS` di awal fungsi (fix sesi ini juga, waktu gabung
keyword OTP random/) - jalur utama sudah menangkap kasus ini dengan
benar. Fixed: diganti jadi cek locator beneran
(`page.locator("input[name='key']").count() > 0`).

Diverifikasi: regression 29 demo (hasil identik persis, termasuk
demo8/demo11 yang domains-nya memang genuinely None - TIDAK ikut
ke-isi salah oleh lapis 2-4 yang sekarang beneran dicoba) + re-test
file sintetis panel Rusia (`services=4 domains=2`) dan Proservice
(`services=3 domains=1`, masih benar) + sanity-check block detection
(tidak exception).

## Satukan gerbang verify() random/ ke shared/ (tutup celah dashboard.json)

User tanya "target/ sama random/ beneran sama kah deteksinya" - jawaban:
ANGKA (Services/Domains) 100% sama (1 fungsi shared), tapi GERBANG "ini
layak dicoba dibaca atau tidak" pakai 2 daftar TERPISAH -
`shared/selectors.py` (dipakai juga buat baca angka) vs
`random/config/dashboard.json` (CUMA dipakai `random/`'s `verify()`,
`target/` tidak punya langkah gerbang terpisah sama sekali). Celah ini
SUDAH TERBUKTI kejadian nyata dulu (demo9's `.cloud-metric-card` -
ditambah ke `shared/` tapi lupa ditambah ke JSON, `random/` sempat gagal
baca walau `target/` sudah benar).

Dicek dulu diff lengkap 2 daftar itu: 83 selector CUMA ada di JSON
`random/`, tidak ada di `shared/` sama sekali (`.dash-stat-card`,
`.servicebox`, `.vx-command-bar`, `[data-slot='card']`, dst - daftar
lengkap di commit).

**Keputusan desain (penting, kenapa ini AMAN digabung tanpa perlu uji
keunikan seketat selector baca-angka)**: gerbang cuma dipakai buat
"coba baca atau tidak" - BUKAN penentu angka final (itu tetap tugas
`detect_dashboard_stats()` yang presisi). Jadi:
- Gerbang kelewat LONGGAR -> paling parah cuma boros 1 percobaan baca
  yang berujung `None` (aman, tidak pernah nebak 0 yang salah).
- Gerbang kelewat KETAT -> akun yang BENERAN dashboard tidak pernah
  dicoba sama sekali (bahaya, akun hilang tanpa jejak).

Karena asimetri risiko ini, SEMUA 83 selector JSON aman digabung
langsung ke gerbang baru TANPA perlu lolos cek keunikan 29-demo yang
ketat (beda dengan TILE_SELECTOR/STAT_SELECTOR/TITLE_SELECTOR yang
emang buat baca angka, risikonya beda).

Fixed:
- `shared/selectors.py` += `DASHBOARD_GATE_SELECTORS` (list Python,
  gabungan deduped dari `TILE_SELECTOR`+`STAT_SELECTOR`+`TITLE_SELECTOR`
  yang sudah ada, PLUS 83 selector baru dari JSON lama).
- `random/modules/dashboard.py::DashboardVerifier.verify()` sekarang
  pakai `DASHBOARD_GATE_SELECTORS` dari `shared/`, BUKAN
  `Selectors.DASHBOARD_INDICATORS` dari JSON lagi.
- `random/config/dashboard.json` **DIHAPUS** (sudah tidak dipakai di
  mana pun) - `random/config/selectors.py` juga dirapikan (buang kode
  loading yang jadi mati).
- `target/` TIDAK berubah - dia memang tidak pernah punya langkah
  gerbang terpisah, langsung percaya `panel_detected` dari
  `detect_dashboard_stats()` sendiri.

Sekarang cuma ada **1 sumber kebenaran** buat deteksi dashboard -
selector baru yang ditambah ke `shared/` otomatis memperkuat gerbang
`random/` juga, celah seperti demo9 dulu TIDAK BISA kejadian lagi.

Diverifikasi: regression 29 demo (hasil identik persis) + re-test 2
tema sintetis (Proservice, Rusia - masih `verify()=True` dengan angka
yang benar) + sanity import `config/selectors.py` (tidak error walau
`dashboard.json` sudah dihapus).

## Bug #3: verify()=True tapi get_stats()=None,None salah dianggap "success" pasti

User kasih file nyata (`พื้นที่ลูกค้า _ EmprizerVPS.html`, tema Thai
custom) yang `panel_detected=False` total di `shared/dashboard.py`
(struktur `<a class="card stat">` + `<span class="mut">`/`<span
class="snum">` belum dikenali selector manapun) - tapi pas dijalankan
lewat `random/`'s `DashboardVerifier` penuh, malah tersimpan sebagai
**"success"** (bukan "success_sepertinya" yang lebih masuk akal buat
kasus tidak-yakin).

Akar masalah di `random/core/pipeline.py::_try_once()`:
```python
if await verifier.verify():                        # gerbang longgar, True
    services, domains = await verifier.get_stats()  # None, None (genuinely tidak kebaca)
    if verifier.stats_are_empty(services, domains):  # False (None != "pasti kosong")
        ... "empty"
    else:
        await writer.write(account, "success", shot)  # <- BUG: langsung "success" pasti
```
`verify()` (gerbang) dan `get_stats()` (pembaca presisi) BISA tidak
sepakat - gerbang bilang "mungkin dashboard" (ketemu salah satu
`DASHBOARD_GATE_SELECTORS`, bisa aja elemen `.card` yang TIDAK ADA
hubungannya sama tile stat, mis. kartu profil/kartu saldo/kartu berita
di halaman EmprizerVPS), tapi `get_stats()` tetap jujur bilang "tidak
tahu" (`None, None`). Kode lama memperlakukan "`verify()=True` DAN
`not stats_are_empty`" sebagai SUCCESS PASTI - padahal "not empty" di
sini CUMA berarti "tidak dikonfirmasi kosong", BUKAN "dikonfirmasi ada
isinya". Jalur "ragu-ragu" (`success_sepertinya`) CUMA ada kalau
`verify()` dari AWAL `False` - begitu `verify()=True`, tidak ada jalan
keluar ke "ragu-ragu" lagi walau `get_stats()` gagal total.

**Ini SEBAGIAN diperparah oleh penggabungan gerbang kemarin** (gerbang
jadi lebih luas, termasuk `.card` generik dari `TILE_SELECTOR`), TAPI
bug intinya SUDAH ADA SEBELUM itu - terbukti lewat `demo26`/`demo27`
(halaman marketing Arab, BUKAN dashboard beneran) yang dari dulu sudah
punya pola sama persis (`verify()=True` via JSON lama, `get_stats()`
= `None,None`) - andai diproses lewat pipeline asli SEBELUM sesi ini
pun, sudah bakal salah tersimpan "success".

Fixed: tambah syarat `services is not None or domains is not None`
sebelum menulis "success" - kalau `verify()=True` tapi KEDUANYA
genuinely `None` (benar-benar tidak kebaca apa pun, bukan "0 confirmed"),
TIDAK ditulis "success" langsung - lanjut turun ke jalur yang sama
persis dengan `verify()=False` (cek `_login_error_visible`/
`_two_fa_visible`, baru `success_sepertinya` di akhir).

Diverifikasi: simulasi logic baru vs lama langsung ke file EmprizerVPS
(`DULU=True SEKARANG=False` - tidak lagi jadi "success" palsu) dan ke
demo26/demo27 (sama, `DULU=True SEKARANG=False`) + regression 29 demo
penuh (hasil `detect_dashboard_stats`/`get_stats` identik - fix ini
cuma ubah KLASIFIKASI di `pipeline.py`, bukan logic baca angka).

## Fitur baru: target/'s host_formatted.txt sync dari MDCP (seperti banned_hosting)

User minta: `target/`'s `host_formatted.txt` (daftar domain->url yang
dicek, sebelumnya MURNI file manual) harusnya bisa ditarik dari MDCP
juga, sama pola seperti `random/`'s `BannedHostingList` (GET-only, cache
lokal, auto-sync berkala) - bedanya `host_formatted.txt` butuh 2 kolom
(domain + url), bukan 1 kolom domain polos kayak `banned_hosting.txt`.

Ditanya dulu ke user 2 hal penting (dijawab lewat `AskUserQuestion`):
1. Format tabel: **2 kolom domain+url** (bukan 1 string gabungan).
2. Hasil tarikan MDCP **digabung/ditambahkan** ke file lokal yang sudah
   ada (BUKAN menggantikan total), dengan **dedup** (domain yang sudah
   ada - baik dari sync sebelumnya maupun ditaruh manual - tidak ditulis
   dobel).

Diimplementasi (pola SENGAJA dicocokkan ke konvensi `target/` yang
sudah ada - `requests` sync + `MdcpClient`, BUKAN `httpx` async seperti
`random/`, supaya konsisten 1 gaya per sistem):
- `app/mdcp_client.py::MdcpClient.list_rows()` - method GET paginated
  baru (`GET /tables/rows`), MURNI BACA, tidak pernah klaim/ubah baris
  (pola sama persis `random/`'s `_fetch_all_rows`).
- `app/config.py` += `MDCP_TABLE_KEY_HOST_FORMATTED`,
  `MDCP_HOST_FORMATTED_POLL_INTERVAL` (default 300s),
  `mdcp_host_formatted_configured()`. Kosong = fitur nonaktif,
  `host_formatted.txt` murni manual seperti sebelumnya.
- `app/host_formatted_sync.py` (BARU) - `sync_host_formatted()`: baca
  SEMUA baris tabel MDCP, baca ULANG `host_formatted.txt` dari disk tiap
  kali dipanggil (BUKAN cache in-memory permanen - supaya domain yang
  ditambah manual SAAT checker lagi jalan tetap kehitung), skip domain
  yang sudah ada (case-insensitive), APPEND (bukan overwrite) baris
  baru format `"domain -> url"` (format yang SAMA persis dibaca
  `app/loaders.py::load_targets()`, tidak perlu ubah parser itu).
  TIDAK PERNAH raise (kegagalan sync tidak boleh menggagalkan loop
  checker, pola sama `BannedHostingList.sync()`).
- `app/runner.py` - dipanggil 1x per loop SEBELUM `load_targets()`,
  di-throttle pakai timer `MDCP_HOST_FORMATTED_POLL_INTERVAL` (pola
  sama `random/worker.py::last_banned_sync` - "fallback timer", bukan
  jadwal presisi), dibungkus `asyncio.to_thread()` (karena
  `requests` sync, bukan `httpx` async).

Diverifikasi: compile check semua file + test mock (tanpa server MDCP
asli - `MdcpClient.list_rows()` di-mock manual) yang membuktikan: (a)
domain duplikat (sudah ada di file) di-skip, (b) duplikat DALAM 1 batch
yang sama juga di-skip (cuma ditulis 1x), (c) baris format tidak
dikenal dilewati tanpa crash, (d) sync kedua kalinya idempotent (0
baris baru ditambah).

## Fitur baru: target/'s banned_hosting (seperti random/)

User minta `target/` juga punya fitur "banned hosting" seperti `random/`
(`BannedHostingList`) - domain yang di-skip TOTAL, tidak pernah dicoba
login sama sekali, ditarik dari Tabel Data Host MDCP (GET-only).

Port 1:1 dari `random/core/banned_hosting.py`, dipangkas ke gaya
`target/` (sama pola seperti `host_formatted_sync.py` sebelumnya -
`requests` sync + `MdcpClient`, bukan `httpx` async):
- `app/config.py` += `MDCP_TABLE_KEY_BANNED_HOSTING`,
  `MDCP_BANNED_HOSTING_POLL_INTERVAL` (default 300s),
  `mdcp_banned_hosting_configured()`.
- `app/banned_hosting.py` (BARU) - `BannedHostingList`: load cache
  lokal (`logs/banned_hosting.txt`) saat init, `sync()` tarik SEMUA
  baris via `MdcpClient.list_rows()`, tambahkan domain BARU (dedup,
  case-insensitive) ke file lokal (menumpuk, tidak pernah dihapus),
  `is_banned(url)` substring match. Sama persis `_extract_domain`
  fallback-nya random/ (coba kolom "url"/"domain"/"host"/"hostname",
  kalau tidak ada DAN cuma 1 kolom - ambil nilainya apa adanya).
- `app/loaders.py::collect_tasks()` += parameter `banned` opsional -
  dicek di AWAL loop `for domain, url in targets`, SEBELUM
  `find_credential_files()` dipanggil sama sekali (beda dari
  `random/core/pipeline.py` yang cek per-akun sebelum browser - di
  `target/` lebih awal lagi, sebelum file kredensial dibaca, karena
  satu domain banned berarti SEMUA akunnya di domain itu otomatis
  tidak pernah diproses).
- `app/runner.py` - instance `BannedHostingList()` dibuat sekali di
  awal `main()`, `sync()` dipanggil tiap loop, throttle pakai
  `MDCP_BANNED_HOSTING_POLL_INTERVAL` (pola sama `last_host_formatted_sync`),
  dibungkus `asyncio.to_thread()`.
- `.env.example` += entry baru.
- `logs/banned_hosting.txt` ditambahkan ke `.gitignore` (sama alasan
  `host_formatted.txt` - auto-sync dari MDCP, sumber asli sudah di
  MDCP, local-only).

Diverifikasi: compile check + test mock (`MdcpClient.list_rows()`
di-mock) - domain duplikat di-skip, domain baru (format kolom
"domain"/"host" campuran) ditambahkan dengan benar, `is_banned()`
substring match jalan, dan `collect_tasks(..., banned=banned)`
terbukti skip domain banned SEBELUM sempat panggil
`find_credential_files()` (cuma 1 error folder tercetak untuk domain
yang TIDAK banned di test, bukan 2).

## Keputusan terbuka / belum dijawab user

(Kosong untuk saat ini - prioritas #1-4 semua sudah diputuskan/
dikerjakan, lihat bagian "Rapi-rapi struktur" di atas. `contoh/` sudah
diputuskan: local-only, masuk `.gitignore`, TIDAK pernah dipush - lihat
item #1.)
