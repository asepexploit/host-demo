# host-demo

Gabungan 2 sistem checker WHMCS/hosting yang sebelumnya terpisah di 2 repo
berbeda, sekarang satu repo supaya logic deteksi yang sama tidak perlu
di-port manual 2x tiap ada fix bug.

```
host-demo/
├── target/   — sistem "Target" (dulu repo otomation-host-main-v2)
├── random/   — sistem "Mode Random" (dulu repo host-random)
└── shared/   — logic deteksi dashboard & block-page yang DIPAKAI BERSAMA
                keduanya (bukan punya salah satu, jangan duplikat ulang)
```

## target/ vs random/ — apa bedanya?

- **`target/`**: tiap baris akun dipasangkan ke `url.txt` mapping terpisah
  (satu daftar domain target, akun-akun dicoba satu-satu ke domain yang
  sama). Arsitektur function-based, log pakai `colorama`+`print()`.
- **`random/`**: tiap baris akun sudah bawa URL login-nya sendiri
  (`url|username|password`), tidak ada mapping terpisah. Arsitektur
  class-based, `asyncio`.

Keduanya independen satu sama lain — bisa dijalankan kapan saja tanpa
tergantung yang lain. Lihat `target/README.md` dan `random/README.md`
masing-masing untuk cara setup & menjalankannya (catatan: sebagian isi
README itu warisan dari saat keduanya masih repo standalone terpisah —
bagian soal clone/struktur repo GitHub-nya sendiri sudah tidak berlaku,
abaikan; bagian cara jalankan script dari dalam foldernya tetap berlaku).

## shared/

Satu-satunya implementasi (bukan disalin ke 2 tempat) untuk:

- `shared/dashboard.py` — deteksi & hitung stat Services/Domains di
  dashboard WHMCS (4 lapis fallback, `int | None`-safe — `None` berarti
  genuinely tidak terbaca, BUKAN "0"/kosong, lihat docstring modulnya).
- `shared/block_detection.py` — deteksi halaman yang wajib di-skip
  (Cloudflare challenge, 2FA, rate-limit HTTP 429).
- `shared/selectors.py` — semua selector CSS & keyword judul (26 lokal
  WHMCS + sinonim) yang dipakai 2 modul di atas.

`target/` dan `random/` sama-sama import dari sini (lewat sys.path
bootstrap di masing-masing entry point — `target/datahost.py`,
`random/main.py`, `random/worker.py` — yang menambahkan root `host-demo/`
ke `sys.path` sebelum import lain apa pun).

**Kalau mau ubah logic deteksi dashboard/block-page: edit di `shared/`,
BUKAN di `target/app/dashboard.py` atau `random/modules/dashboard.py`**
(keduanya sekarang cuma re-export/wrapper tipis dari `shared/`).

**Yang SENGAJA TIDAK ada di shared/** (beda cukup jauh antara 2 sistem,
tetap lokal di masing-masing): orchestration/retry logic login,
constant WHMCS admin-panel-only (fitur `target/` doang), deteksi
"login gagal karena password salah" (`_login_error_visible` di
`random/core/pipeline.py`).

## Riwayat & catatan progres

Lihat [`PROSES.md`](PROSES.md) — log lengkap keputusan, bug yang
ditemukan+diperbaiki, dan apa yang masih tertunda. WAJIB dibaca/diupdate
kalau mau lanjut kerja di sini setelah sesi sebelumnya terputus.

## Data uji (regression testing)

`random/tools/check_demos.py` menjalankan `shared/dashboard.py` ke 29
halaman dashboard WHMCS nyata untuk regression testing. Fixture-nya
(`random/contoh/`) **SENGAJA TIDAK ada di git** (data sensitif - hasil
"Save As" akun asli, lihat `.gitignore` & `PROSES.md`) - harus di-copy
manual secara lokal kalau mau menjalankan test ini.
