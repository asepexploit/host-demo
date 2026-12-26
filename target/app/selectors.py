"""CSS selector untuk form login hosting panel.

Selector/keyword yang DIPAKAI BERSAMA dengan random/ (deteksi login form,
Cloudflare/2FA/429, dashboard stat) sudah pindah ke shared/selectors.py -
lihat PROSES.md. File ini cuma re-export constant itu (supaya kode lama
yang `from app.selectors import X` tidak perlu diubah satu-satu) plus
constant yang SPESIFIK buat target/ (deteksi admin panel WHMCS terpisah -
fitur ini tidak ada di random/)."""

from shared.selectors import (  # noqa: F401
    ACTIVE_STAT_SELECTOR,
    CLOUDFLARE_BODY_MARKERS,
    CLOUDFLARE_SELECTORS,
    CLOUDFLARE_TITLE_MARKERS,
    COMBINED_STAT_SELECTOR,
    DOMAIN_TITLE_KEYWORDS,
    ERROR_ALERTS,
    PASS_SELECTORS,
    RATE_LIMIT_BODY_MARKERS,
    RATE_LIMIT_TITLE_MARKERS,
    SERVICE_TITLE_KEYWORDS,
    STAT_SELECTOR,
    SUBMIT_SELECTORS,
    TILE_SELECTOR,
    TITLE_SELECTOR,
    TWO_FA_BODY_MARKERS,
    TWO_FA_SELECTORS,
    TWO_FA_URL_FRAGMENTS,
    USER_SELECTORS,
    WHMCS_MODERN_CARD_SELECTORS,
    WHMCS_MODERN_LABEL_SELECTORS,
    WHMCS_MODERN_STAT_SELECTORS,
)

# ---------------------------------------------------------------------
# Khusus target/ - deteksi & login admin panel WHMCS (app/whmcs.py).
# random/ TIDAK punya fitur ini sama sekali, jadi TIDAK dipindah ke
# shared/.
# ---------------------------------------------------------------------

WHMCS_USER_SELECTORS = [
    # WHMCS client area
    "input[name='username']",
    "input[id='inputEmail']",
    "input[name='loginemail']",
    "input[id='loginemail']",
    "input[name='client_email']",
    "input[id='client_email']",
    "input[name='emailaddress']",
    "input[name='loginname']",
    "input[name='client_login']",
    "#frmLogin input[name='username']",
    "#frmLogin input[type='email']",
    "form[action*='dologin'] input[name='username']",
    "form[action*='dologin'] input[type='email']",
    "form[action*='clientarea.php'] input[name='username']",
    ".login-form input[name='username']",
    ".client-login input[type='email']",
    "input.form-control[name='username']",
    "input[autocomplete='username']",
    "input[autocomplete='email']",
    # WHMCS admin
    "input[name='admin']",
    "input[id='admin']",
    "input[name='adminusername']",
    "input[id='adminusername']",
    "input[id='inputUsername']",
    "input[name='admin_user']",
    "form[action*='admin'] input[name='username']",
    "form[action*='adminlogin'] input[name='username']",
    # Fallback generic
    "input[name='email']",
    "input[name='user']",
    "input[name='login']",
    "input[id='username']",
    "input[id='email']",
    "input[type='email']",
    "input[type='text'][name*='user' i]",
    "input[type='text'][name*='email' i]",
    "input[placeholder*='email' i]",
    "input[placeholder*='username' i]",
    "input[placeholder*='admin' i]",
    "input[placeholder*='client' i]",
    "input[aria-label*='Email' i]",
    "input[aria-label*='Username' i]",
]

WHMCS_PASS_SELECTORS = [
    # WHMCS client area
    "input[name='password']",
    "input[id='inputPassword']",
    "input[name='loginpass']",
    "input[id='loginpass']",
    "input[name='client_password']",
    "input[name='login_password']",
    "#frmLogin input[type='password']",
    "form[action*='dologin'] input[type='password']",
    "form[action*='clientarea.php'] input[type='password']",
    ".login-form input[type='password']",
    "input.form-control[type='password']",
    "input[autocomplete='current-password']",
    # WHMCS admin
    "input[name='adminpassword']",
    "input[id='adminpassword']",
    "input[name='admin_password']",
    "input[name='admin_pass']",
    "form[action*='admin'] input[type='password']",
    "form[action*='adminlogin'] input[type='password']",
    # Fallback generic
    "input[type='password']",
    "input[name='pass']",
    "input[id='password']",
    "input[id='pass']",
    "input[class*='password']",
    "input[placeholder*='password' i]",
    "input[placeholder*='pass' i]",
    "input[placeholder*='sandi' i]",
    "input[placeholder*='senha' i]",
    "input[placeholder*='şifre' i]",
]

WHMCS_SUBMIT_SELECTORS = [
    "button[type='submit']",
    "input[type='submit']",
    "button[id='login']",
    "button[name='login']",
    "button:has-text('Login')",
    "button:has-text('Log In')",
    "button:has-text('Sign In')",
    "button:has-text('Submit')",
    "input[value='Login' i]",
    "input[value='Sign In' i]",
]

WHMCS_ERROR_ALERTS = ERROR_ALERTS + [
    "div:has-text('invalid')",
]

WHMCS_PANEL_INDICATORS = [
    "powered by whmcs",
    "powered by wisecp",
    "powered by blesta",
    "whmcs",
    "hostbill",
]

WHMCS_GENERATOR_KEYWORDS = ["whmcs", "wisecp", "blesta", "hostbill"]
