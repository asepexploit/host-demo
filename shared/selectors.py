"""Selector/keyword constants deteksi login & dashboard — dipakai BERSAMA
oleh target/ dan random/. JANGAN taruh constant yang spesifik ke salah
satu sistem di sini (mis. WHMCS admin-panel-only ada di
target/app/selectors.py sendiri, bukan di sini) — lihat PROSES.md soal
kenapa ini dipisah."""

USER_SELECTORS = [
    # --- WHMCS default & modern theme ---
    "input[name='username']",
    "input[id='inputEmail']",
    "input[name='loginemail']",
    "input[id='loginemail']",
    "input[name='client_email']",
    "input[id='client_email']",
    "input[name='emailaddress']",
    "input[id='emailaddress']",
    "input[name='loginname']",
    "input[id='loginname']",
    "input[name='client_login']",
    "input[name='client_username']",
    "#frmLogin input[name='username']",
    "#frmLogin input[type='email']",
    "#frmLogin input[type='text']",
    "form[action*='dologin'] input[name='username']",
    "form[action*='dologin'] input[type='email']",
    "form[action*='clientarea.php'] input[name='username']",
    "form[action*='login'] input[name='username']",
    "form[action*='login'] input[type='email']",
    ".login-form input[name='username']",
    ".login-form input[type='email']",
    ".client-login input[name='username']",
    ".client-login input[type='email']",
    ".card-body form input[name='username']",
    "input.form-control[name='username']",
    "input.form-control[type='email']",
    "input[data-name='username']",
    "input[data-name='email']",
    "input[autocomplete='username']",
    "input[autocomplete='email']",
    # --- WHMCS admin ---
    "input[name='admin']",
    "input[id='admin']",
    "input[name='adminusername']",
    "input[id='adminusername']",
    "input[id='inputUsername']",
    "input[name='admin_user']",
    "input[id='admin_user']",
    "form[action*='admin'] input[name='username']",
    "form[action*='adminlogin'] input[name='username']",
    # --- Blesta / HostBill / FOSSBilling ---
    "input[name='email']",
    "input[id='email']",
    "input[name='Email']",
    "input[id='Email']",
    "input[name='account']",
    "input[id='account']",
    "input[name='userid']",
    "input[id='userid']",
    "input[name='member']",
    "input[id='member']",
    "input[name='customer']",
    "input[id='customer']",
    "input[name='customer_email']",
    "input[name='billing_email']",
    "input[name='auth_email']",
    "input[name='signin_email']",
    "input[name='member_email']",
    # --- WISECP / regional ---
    "input[name='uye_mail']",
    "input[id='uye_mail']",
    "input[name='kullanici']",
    "input[id='kullanici']",
    # --- Generic hosting panel ---
    "input[name='user']",
    "input[name='login']",
    "input[name='uid']",
    "input[name='log']",
    "input[name='cp_user']",
    "input[name='account_name']",
    "input[id='username']",
    "input[id='login']",
    "input[id='user']",
    "input[type='email']",
    "input[type='text'][name*='user' i]",
    "input[type='text'][name*='email' i]",
    "input[type='text'][name*='login' i]",
    "input[type='text'][name*='mail' i]",
    "input[type='text'][id*='user' i]",
    "input[type='text'][id*='email' i]",
    "input[type='text'][id*='login' i]",
    "input[type='text'][id*='mail' i]",
    "input[class*='email']",
    "input[class*='user']",
    "input[class*='login']",
    "input[class*='username']",
    "input[placeholder*='email' i]",
    "input[placeholder*='username' i]",
    "input[placeholder*='user' i]",
    "input[placeholder*='login' i]",
    "input[placeholder*='e-mail' i]",
    "input[placeholder*='correo' i]",
    "input[placeholder*='correio' i]",
    "input[placeholder*='e-posta' i]",
    "input[placeholder*='admin' i]",
    "input[placeholder*='client' i]",
    "input[aria-label*='Email' i]",
    "input[aria-label*='Username' i]",
    "input[aria-label*='User' i]",
    "input[aria-label*='Login' i]",
    "input[aria-label*='Correo' i]",
]

PASS_SELECTORS = [
    # --- WHMCS default & modern theme ---
    "input[name='password']",
    "input[id='inputPassword']",
    "input[name='loginpass']",
    "input[id='loginpass']",
    "input[name='client_password']",
    "input[id='client_password']",
    "input[name='login_password']",
    "input[id='login_password']",
    "input[name='user_password']",
    "input[id='user_password']",
    "#frmLogin input[type='password']",
    "form[action*='dologin'] input[type='password']",
    "form[action*='clientarea.php'] input[type='password']",
    "form[action*='login'] input[type='password']",
    ".login-form input[type='password']",
    ".client-login input[type='password']",
    ".card-body form input[type='password']",
    "input.form-control[type='password']",
    "input[data-name='password']",
    "input[autocomplete='current-password']",
    # --- WHMCS admin ---
    "input[name='adminpassword']",
    "input[id='adminpassword']",
    "input[name='admin_password']",
    "input[id='admin_password']",
    "input[name='admin_pass']",
    "input[id='admin_pass']",
    "form[action*='admin'] input[type='password']",
    "form[action*='adminlogin'] input[type='password']",
    # --- Blesta / HostBill / FOSSBilling ---
    "input[name='Password']",
    "input[id='Password']",
    "input[name='passwd']",
    "input[id='passwd']",
    "input[name='auth_password']",
    "input[name='signin_password']",
    "input[name='member_password']",
    "input[name='billing_password']",
    # --- WISECP / regional ---
    "input[name='uye_sifre']",
    "input[id='uye_sifre']",
    "input[name='sifre']",
    "input[id='sifre']",
    "input[name='motdepasse']",
    "input[name='senha']",
    "input[id='senha']",
    "input[name='clave']",
    "input[id='clave']",
    # --- Generic hosting panel ---
    "input[name='pass']",
    "input[name='pwd']",
    "input[id='pass']",
    "input[id='pwd']",
    "input[id='password']",
    "input[name='cp_pass']",
    "input[type='password']",
    "input[type='password'][name*='pass' i]",
    "input[type='password'][name*='pwd' i]",
    "input[type='password'][id*='pass' i]",
    "input[type='password'][id*='pwd' i]",
    "input[class*='password']",
    "input[class*='pass']",
    "input[class*='pwd']",
    "input[placeholder*='password' i]",
    "input[placeholder*='pass' i]",
    "input[placeholder*='sandi' i]",
    "input[placeholder*='kata sandi' i]",
    "input[placeholder*='senha' i]",
    "input[placeholder*='clave' i]",
    "input[placeholder*='contraseña' i]",
    "input[placeholder*='mot de passe' i]",
    "input[placeholder*='şifre' i]",
    "input[placeholder*='sifre' i]",
    "input[aria-label*='Password' i]",
    "input[aria-label*='Passwort' i]",
    "input[aria-label*='Senha' i]",
    "input[aria-label*='Clave' i]",
]

SUBMIT_SELECTORS = [
    "button[type='submit']",
    "input[type='submit']",
    "button[id='login']",
    "input[id='login']",
    "button[name='login']",
    "button[id='submit']",
    "button[name='submit']",
    "button:has-text('Login')",
    "button:has-text('Log In')",
    "button:has-text('Sign In')",
    "button:has-text('Sign in')",
    "button:has-text('Masuk')",
    "button:has-text('Submit')",
    "input[value='Login' i]",
    "input[value='Sign In' i]",
    "input[value='Log In' i]",
    "input[value='Masuk' i]",
    "button.btn-primary:has-text('Login')",
    "button.btn-login",
    "button.submit",
    "button[class*='login']",
    "input[class*='login']",
]

ERROR_ALERTS = [
    ".alert-danger",
    ".error-message",
    "#login-error",
    ".text-danger",
    "div:has-text('incorrect')",
    "div:has-text('failed')",
    "div:has-text('CAPTCHA verification failed')",
    "div:has-text('went wrong with your captcha')",
    "div:has-text('No accounts found')",
]

# WHMCS / panel — halaman 2FA setelah password benar (jangan simpan SSIAPA)
TWO_FA_SELECTORS = [
    "#frmTwoFactorChallenge",
    "#frmTwoFactorBackup",
    "form[action*='login/challenge']",
    "form[action*='challenge/verify']",
    "form[action*='challenge/backup']",
    "input[name='twofabackupcode']",
    "#loginWithBackupCode",
    # Field OTP/kode verifikasi generik (ditemukan sebelumnya hanya di
    # random/config/login.json, digabung ke sini supaya target/ juga
    # dapat cakupan yang sama - lihat PROSES.md).
    "input[name='key']",
    "input[name='key'][maxlength='6']",
    "input[name='otp']",
    "input[name='otp_code']",
    "input[name='otpcode']",
    "input[name='verification_code']",
    "input[autocomplete='one-time-code']",
    "form[action*='otp.php']",
    "form[action*='/otp']",
]

TWO_FA_URL_FRAGMENTS = [
    "login/challenge",
    "twofactor",
    "two-factor",
    "two_factor",
    "/2fa",
]

TWO_FA_BODY_MARKERS = (
    "two-factor authentication",
    "second factor is required",
    "your second factor",
    "can't access your 2nd factor",
)

# Cloudflare challenge / bot check (jangan simpan SSIAPA)
CLOUDFLARE_SELECTORS = [
    "#challenge-running",
    "#cf-challenge-running",
    "#cf-wrapper",
    "iframe[src*='challenges.cloudflare.com']",
    "iframe[src*='turnstile']",
    "input[name='cf-turnstile-response']",
    ".cf-turnstile",
    "#turnstile-wrapper",
]

CLOUDFLARE_BODY_MARKERS = (
    "performing security verification",
    "verifying you are not a bot",
    "checking your browser before accessing",
    "checking if the site connection is secure",
    "just a moment",
    "enable javascript and cookies to continue",
    "attention required! | cloudflare",
    "ray id:",
)

CLOUDFLARE_TITLE_MARKERS = (
    "just a moment",
    "attention required",
    "please wait",
)

# HTTP 429 / rate limit (jangan simpan SSIAPA)
RATE_LIMIT_BODY_MARKERS = (
    "too many requests",
    "error 429",
    "http 429",
    "429 too many",
    "you are being rate limited",
    "rate limit exceeded",
    "rate-limit exceeded",
    "too many attempts",
)

RATE_LIMIT_TITLE_MARKERS = (
    "429",
    "too many requests",
    "rate limit",
)

# WHMCS default themes (Six, Twenty-One, Nexus): .tiles > a.tile > .stat + .title
# Ref: github.com/WHMCS/templates-twenty-one/clientareahome.tpl
# Ref: github.com/WHMCS/templates-six/css/all.css (.tiles, .tile .stat, .tile .title)
_COMBINED_STAT_PARTS = [
    # WHMCS core tile structure
    ".tiles",
    ".tiles .tile",
    "a.tile",
    "a.tile .stat",
    "a.tile .title",
    ".tile .stat",
    ".tile .title",
    ".tile .icon",
    "div[class*='col-'] > a.tile",
    "div[class*='col-'] .tile .stat",
    ".service-section",
    ".service-section .title",
    ".service-section .stat",
    ".service-wrap",
    ".service-wrap .title",
    ".service-wrap .stat",
    ".mergecolor",
    ".mergecolor .stat",
    ".mergecolor .title",
    # WHMCS homepage panels (Six+)
    ".panel-body .list-group-item",
    ".home-shortcuts .shortcut",
    ".card-accent-blue",
    ".card-accent-green",
    # Generic stat / counter patterns (custom themes: Antler, Lagom, etc.)
    ".stat",
    ".tile-stat",
    ".stat-box",
    ".stat-number",
    ".stat-value",
    ".stat-count",
    ".stat-text",
    "#div-stat",
    ".dashboard-stat",
    ".dashboard-stat .number",
    ".stats-area",
    ".stats-area .stat",
    ".summary-stat",
    ".summary-box .number",
    ".overview-stat",
    ".overview-stat .count",
    ".client-home-stats",
    ".client-home-stats .stat",
    ".home-stats",
    ".home-stats .stat",
    ".account-stats",
    ".account-stats .number",
    ".hosting-stat",
    ".whmcs-stat",
    ".dash-stat",
    ".dash-tile",
    ".dash-tile .stat",
    ".count-box",
    ".counter",
    ".counter-value",
    ".metric",
    ".metric-value",
    ".metric-number",
    ".info-box-number",
    ".info-box-content .number",
    ".widget-stat",
    ".widget-stat .number",
    ".box-stat",
    ".number-box",
    ".cpanel-stat",
    "[class*='tile-stat']",
    "[class*='stat-box']",
    "[class*='dashboard-stat']",
    "[class*='stat-count']",
    "[class*='stat-number']",
    # Blesta bootstrap & similar panels
    ".stats-container .stat",
    ".stat-item",
    ".stat-item .value",
    # WISECP / regional custom themes
    ".servicebox",
    ".servicebox .count",
    ".domainbox",
    ".domainbox .count",
    # Modern WHMCS themes (Lagom next-gen, shadcn-style dashboard cards)
    "[data-slot='card']",
    "[data-slot='card'] span[role='status']",
    "span.tabular-nums[role='status']",
    "span.tabular-nums",
    # WHMCS "Nexus" theme
    ".nx-ca-stat-tile",
    ".nx-ca-stat-num",
    # Custom panel (Turki dkk): class ca-metric/-val/-lbl
    ".ca-metric",
    ".ca-metric-val",
    # Panel "performance" (coodiv/shufytheme), quick-action button, dan
    # homepage feature box - ditemukan dari audit teliti 29 demo di
    # host-random/contoh/
    ".client__area__proforomance__box__body",
    ".quick-btn",
    ".homepage-feat",
]

COMBINED_STAT_SELECTOR = ", ".join(_COMBINED_STAT_PARTS)

# Tile generik dashboard — dipakai DashboardDetector untuk cari kartu
# Services/Domains lewat judulnya, lalu ambil angka stat-nya (lihat
# shared/dashboard.py::_find_tile_stat). Mencakup struktur WHMCS klasik
# (.tile/.service-section/.mergecolor) + custom panel (.rounded-2xl,
# .hosting-panal, dsb).
TILE_SELECTOR = (
    ".tile, .tile-card, .a1-tile, .service-section, .service-wrap, .mergecolor, "
    ".info-box, .statbox, .pt-strip__item, .dashboard-widget, "
    ".dashboard-home-stat, .rounded-2xl, .hosting-panal, .dash-tile, "
    ".card, .card-body, .widget, .panel, .panel-body, .box, .summary-box, "
    ".overview-box, .dashboard-card, .stat-card, "
    ".nx-ca-stat-tile, .ca-metric, "
    # ".../box" (bukan "/box__body") SENGAJA tidak dipakai - wrapper
    # terluarnya juga punya badge lain (mis. "167 Pending Domains") yang
    # nempel di sebelah kotak statistik, bukan bagian dari kotak itu
    # sendiri - kalau tile-nya se-wrapper terluar, badge itu ikut ke-scan
    # jadi stat match dan KETUKAR sama angka statistik aslinya.
    ".client__area__proforomance__box__body, "
    ".quick-btn, .homepage-feat, .dashboard-tile, .cloud-metric-card"
)
STAT_SELECTOR = (
    r".stat, .a1-tile-stat, .tile-stat, h3, .pt-strip__value, .boxttl, "
    r".dashboard-home-stat__value, .text-\[20px\], .host-user, .dash-stat, "
    r".badge, .label, .count, .number, span.value, strong, "
    r".nx-ca-stat-num, .ca-metric-val, .qty, "
    # "h1.timer" (BUKAN bare "h1") - class "timer" dipakai tema ini buat
    # angka count-up JS (data-to="N") - diverifikasi unik, cuma ketemu
    # di 1 tema, jadi aman (beda dengan bare "h1"/"p" yang DULU bikin
    # salah baca paragraf/angka tidak terkait di tema lain - lihat
    # histori commit sebelumnya). SENGAJA tanpa prefix ".dashboard-tile" -
    # saat dievaluasi via tile.locator(...), tile itu SENDIRI sudah
    # ".dashboard-tile", prefix itu akan minta ancestor ".dashboard-tile"
    # LAGI di dalam scope-nya (tidak pernah ada), jadi tidak akan match.
    r"h1.timer, "
    r".cloud-metric-value, "
    # Tema "Proservice" - <a class="tile"><div class="num"><span>N</span>
    # ...</div><span>Label</span></a>. ".num" diverifikasi unik (tidak
    # ketemu di tema lain manapun). ":scope >" WAJIB (bukan ".tile >") -
    # sama alasan "h1.timer" di atas: saat dievaluasi via tile.locator(...),
    # tile itu SENDIRI sudah elemen ".tile"-nya, jadi ".tile > ..." akan
    # minta ancestor ".tile" LAGI di dalam scope (tidak pernah ada).
    r":scope > div.num > span"
)
TITLE_SELECTOR = (
    r".title, .a1-tile-title, .tile-title, h4, h2, .pt-strip__label, "
    r".widgetTitle, .dashboard-home-stat__title, .text-\[10px\], "
    r".card-title, .widget-title, .panel-title, .box-title, h5, h6, "
    r".nx-ca-stat-label, .ca-metric-lbl, .quick-btn-title, .desc, "
    # "h1.timer ~ p" (BUKAN bare "p") - ambil <p> SAUDARA dari <h1.timer>
    # (class "timer" diverifikasi unik ke 1 tema) - supaya tidak nabrak
    # paragraf tidak terkait di tema lain (mis. teks notifikasi invoice
    # overdue) seperti kejadian sebelumnya. Sengaja bukan ".dashboard-tile
    # .content p" - selector itu PERLU ancestor ".dashboard-tile" LAGI di
    # dalam scope tile yang DIEVALUASI (tile itu sendiri sudah
    # ".dashboard-tile"), jadi tidak pernah match.
    r"h1.timer ~ p, "
    r".cloud-metric-label, "
    # Tema "Proservice" (lihat STAT_SELECTOR) - label-nya <span> POLOS,
    # langsung anak dari .tile (SAUDARA dari div.num, BUKAN di dalamnya) -
    # ":scope > span" cuma kena span level-atas ini, TIDAK kena span
    # angka yang bersarang 2 level di dalam div.num.
    r":scope > span"
)
# Layout WHMCS lain (mis. "Serviços 1 / Ativo 0") - judul & angka total
# digabung di <h4>, angka yang BENERAN dipakai ada di baris "Ativo"/
# "Aktif" terpisah (<p>Ativo <span class="badge">0</span></p>). Dicoba
# DULUAN sebelum STAT_SELECTOR biasa, supaya angka "Ativo" yang dipakai,
# bukan angka total kepemilikan di <h4>. Mencakup sinonim beberapa bahasa
# lain yang konsisten dengan SERVICE_TITLE_KEYWORDS/DOMAIN_TITLE_KEYWORDS
# (pt "Ativo", id "Aktif", es "Activo", fr "Actif", en "Active").
ACTIVE_STAT_SELECTOR = (
    "p:has-text('Ativo') .badge, p:has-text('Aktif') .badge, "
    "p:has-text('Activo') .badge, p:has-text('Actif') .badge, "
    "p:has-text('Active') .badge, "
    "p:has-text('Ativo') .count, p:has-text('Aktif') .count"
)

# GERBANG buat random/modules/dashboard.py::DashboardVerifier.verify() -
# cek cepat "apa halaman ini LAYAK dicoba dibaca sebagai dashboard",
# BUKAN baca angka Services/Domains (itu tugas detect_dashboard_stats()
# di dashboard.py, sudah presisi & diuji per-selector lewat 29 demo).
# Karena cuma gerbang (bukan pembaca angka), SENGAJA dibuat SELUAS
# mungkin, TIDAK perlu lolos uji keunikan seketat
# TILE_SELECTOR/STAT_SELECTOR/TITLE_SELECTOR - gerbang kelewat LONGGAR
# cuma boros 1 percobaan baca yang berujung None (aman, detect_dashboard_
# stats() yang presisi tetap jadi penentu akhir), tapi gerbang kelewat
# KETAT bikin akun yang BENERAN dashboard tidak pernah dicoba sama
# sekali (bahaya, akun hilang tanpa jejak).
#
# Sebelumnya ini 2 daftar TERPISAH yang bisa ketinggalan sinkron -
# shared/ (di atas) dipakai target/ & random/ buat baca ANGKA, sementara
# random/config/dashboard.json dipakai random/ SENDIRI buat gerbang -
# selector baru yang ditambah ke shared/ tidak otomatis ikut ke JSON itu
# (nyata kejadian: demo9's .cloud-metric-card). Digabung di sini supaya
# cuma ada 1 sumber kebenaran - lihat PROSES.md.
_DASHBOARD_GATE_EXTRA = [
    # 83 selector yang TADINYA cuma ada di random/config/dashboard.json
    # (tidak ada di TILE_SELECTOR/STAT_SELECTOR/TITLE_SELECTOR di atas) -
    # tidak dihapus satupun, cuma dipindah ke sini.
    '#div-stat',
    '.account-stats',
    '.account-stats .number',
    '.box-stat',
    '.ca-metrics',
    '.card-accent-blue',
    '.card-accent-green',
    '.client-home-stats',
    '.client-home-stats .stat',
    '.count-box',
    '.counter',
    '.counter-value',
    '.cpanel-stat',
    '.dash-stat-card',
    '.dash-stat-label',
    '.dash-stat-value',
    '.dash-tile .stat',
    '.dashboard-stat',
    '.dashboard-stat .number',
    '.domainbox',
    '.domainbox .count',
    ".grid-cols-1 [data-slot='card']",
    '.home-shortcuts .shortcut',
    '.home-stats',
    '.home-stats .stat',
    '.hosting-stat',
    '.info-box .info-details',
    '.info-box-content .number',
    '.info-box-number',
    '.info-details',
    '.mergecolor .stat',
    '.mergecolor .title',
    '.metric',
    '.metric-number',
    '.metric-value',
    '.number-box',
    '.nx-ca-stat-grid',
    '.overview-stat',
    '.overview-stat .count',
    '.panel-body .list-group-item',
    '.pt-strip',
    '.service-section .stat',
    '.service-section .title',
    '.service-wrap .stat',
    '.service-wrap .title',
    '.servicebox',
    '.servicebox .count',
    '.stat-box',
    '.stat-count',
    '.stat-item',
    '.stat-item .value',
    '.stat-number',
    '.stat-text',
    '.stat-value',
    '.statbox h2',
    '.statbox h3',
    '.stats-area',
    '.stats-area .stat',
    '.stats-container .stat',
    '.stats-count',
    '.summary-box .number',
    '.summary-stat',
    '.text-3xl.font-bold',
    '.tile .icon',
    '.tile .stat',
    '.tile .title',
    '.tiles .tile',
    '.title-3',
    '.vx-command-bar',
    '.whmcs-stat',
    '.widget-stat',
    '.widget-stat .number',
    '.widget-title span',
    "[data-plugin='counterUp']",
    "[data-slot='card']",
    "[data-slot='card'] span[role='status']",
    "div.grid [data-slot='card']",
    'h3.widget-title span',
    'h4.mb-0',
    'p.stats-count',
    'span.counter',
    'span.tabular-nums',
    "span.tabular-nums[role='status']",
]

DASHBOARD_GATE_SELECTORS: list[str] = list(dict.fromkeys(
    [
        part.strip()
        for group in (TILE_SELECTOR, STAT_SELECTOR, TITLE_SELECTOR)
        for part in group.split(",")
    ]
    + _DASHBOARD_GATE_EXTRA
))

# Modern WHMCS client home (grid cards: Invoices / Active Services / Domains / Tickets)
WHMCS_MODERN_CARD_SELECTORS = [
    "[data-slot='card']",
    "div.grid [data-slot='card']",
    ".grid-cols-1 [data-slot='card']",
]

WHMCS_MODERN_STAT_SELECTORS = [
    'span[role="status"]',
    "span.tabular-nums",
    ".text-3xl.font-bold",
    "[class*='text-3xl'][class*='font-bold']",
]

WHMCS_MODERN_LABEL_SELECTORS = [
    "p.uppercase",
    "p[class*='uppercase']",
    "p.text-muted-foreground",
    "p.font-medium",
    "p",
]

# WHMCS lang keys: navservices, clientareanavservices (26 WHMCS client locales + synonyms)
# Ref: docs.whmcs.com/9-0/system/localization/localization/
SERVICE_TITLE_KEYWORDS = [
    # English
    "service",
    "services",
    "my services",
    "active products",
    "active services",
    "products/services",
    "product",
    "products",
    "hosting",
    "subscription",
    "subscriptions",
    "package",
    "packages",
    "my products",
    # Portuguese (pt / pt-br)
    "serviço",
    "serviços",
    "meus serviços",
    "produto",
    "produtos",
    "assinatura",
    "hospedagem",
    # Spanish
    "servicio",
    "servicios",
    "mis servicios",
    "producto",
    "productos",
    "alojamiento",
    "hosting",
    # German
    "dienst",
    "dienste",
    "meine services",
    "produkt",
    "produkte",
    "hosting",
    # French
    "mes produits",
    "produits & services",
    "produit",
    "produits",
    "abonnement",
    "hébergement",
    "hebergement",
    # Italian
    "servizi",
    "mio servizio",
    "prodotto",
    "prodotti",
    "hosting",
    # Dutch
    "diensten",
    "mijn services",
    "producten",
    # Turkish
    "hizmet",
    "hizmetler",
    "hizmetlerim",
    "ürün",
    "barındırma",
    "barindirma",
    # Arabic
    "الخدمات",
    "خدمات",
    "منتجاتي",
    "منتجات",
    "استضافة",
    # Indonesian / Malay
    "layanan",
    "jasa",
    "produk",
    "hosting",
    "langganan",
    # Russian / Ukrainian (common hosting panels)
    "услуг",
    "услуги",
    "сервис",
    "сервисы",
    "хостинг",
    "продукт",
    # Polish / Czech / Scandinavian
    "usług",
    "uslugi",
    "služb",
    "sluzb",
    "tjänst",
    "tjanst",
    "palvelu",
    # Chinese
    "服务",
    # Generic / panel terms
    "vps",
    "server",
    "servers",
    "plan",
    "plans",
]

# WHMCS lang keys: navdomains, clientareanavdomains
DOMAIN_TITLE_KEYWORDS = [
    # English
    "domain",
    "domains",
    "my domains",
    "domain name",
    "domain names",
    "registered domains",
    "active domains",
    # Portuguese
    "domínio",
    "dominio",
    "domínios",
    "dominios",
    "meus domínios",
    "meus dominios",
    "nome de domínio",
    # Spanish
    "dominio",
    "dominios",
    "mis dominios",
    "nombre de dominio",
    # German
    "domäne",
    "domane",
    "domänen",
    "domanen",
    # French
    "domaine",
    "domaines",
    "noms de domaines",
    "nom de domaine",
    # Italian
    "domini",
    "mio dominio",
    "nome a dominio",
    # Dutch
    "domein",
    "domeinen",
    "mijn domeinen",
    # Turkish
    "alan adı",
    "alan adi",
    "alan adları",
    "alan adlari",
    # Arabic
    "النطاقات",
    "نطاق",
    "نطاقات",
    "الدومينات",
    "دومين",
    "دومينات",
    # Indonesian / Malay
    "domain",
    "nama domain",
    # Russian / Ukrainian
    "домен",
    "домены",
    # Polish / Scandinavian
    "domena",
    "domeny",
    "domene",
    "domæne",
    "domän",
    # Chinese
    "网域",
    "域名",
    # Generic / DNS related
    "dns",
    "registrar",
    "whois",
    "tld",
]
