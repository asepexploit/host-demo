"""Deteksi halaman yang WAJIB di-skip (bukan gagal normal): Cloudflare
challenge, 2FA, rate-limit HTTP 429. SHARED - dipakai oleh target/ dan
random/ (lihat PROSES.md). Stateless - cuma terima `page` Playwright,
tidak ada orchestration/retry (itu tetap di masing-masing sistem)."""

import re

from shared.selectors import (
    CLOUDFLARE_BODY_MARKERS,
    CLOUDFLARE_SELECTORS,
    CLOUDFLARE_TITLE_MARKERS,
    RATE_LIMIT_BODY_MARKERS,
    RATE_LIMIT_TITLE_MARKERS,
    TWO_FA_BODY_MARKERS,
    TWO_FA_SELECTORS,
    TWO_FA_URL_FRAGMENTS,
)


async def is_two_factor_page(page) -> bool:
    """Deteksi halaman 2FA WHMCS (password OK, butuh kode TOTP)."""
    for sel in TWO_FA_SELECTORS:
        loc = page.locator(sel)
        if await loc.count() > 0 and await loc.first.is_visible():
            return True

    url = page.url.lower()
    if any(fragment in url for fragment in TWO_FA_URL_FRAGMENTS):
        key_input = page.locator("input[name='key'], input[name='twofabackupcode']")
        if await key_input.count() > 0 and await key_input.first.is_visible():
            return True

    try:
        body = (await page.locator("body").inner_text()).lower()
        if any(marker in body for marker in TWO_FA_BODY_MARKERS):
            if await page.locator("#frmTwoFactorChallenge, #frmTwoFactorBackup").count() > 0:
                return True
            # BUG lama (warisan sebelum sesi ini): sebelumnya cek literal
            # string '"input[name=\'key\']"' di teks HTML mentah (syntax
            # CSS selector, BUKAN cara cek elemen beneran) - praktis tidak
            # pernah match karena HTML asli tidak mengandung teks selector
            # CSS itu. Fixed: cek elemen-nya BENERAN lewat locator.
            if await page.locator("input[name='key']").count() > 0:
                return True
    except Exception:
        pass
    return False


async def is_cloudflare_page(page) -> bool:
    """Deteksi halaman challenge Cloudflare."""
    for sel in CLOUDFLARE_SELECTORS:
        loc = page.locator(sel)
        if await loc.count() == 0:
            continue
        if "iframe" in sel:
            return True
        if await loc.first.is_visible():
            return True

    try:
        title = (await page.title()).lower()
        if any(m in title for m in CLOUDFLARE_TITLE_MARKERS):
            return True
        body = (await page.locator("body").inner_text()).lower()
        if any(m in body for m in CLOUDFLARE_BODY_MARKERS):
            return True
        if "cloudflare" in body and (
            "verifying" in body or "security" in body or "bot" in body
        ):
            return True
    except Exception:
        pass
    return False


async def is_rate_limited_page(page) -> bool:
    """Deteksi HTTP 429 / rate limit."""
    try:
        title = (await page.title()).lower()
        if any(m in title for m in RATE_LIMIT_TITLE_MARKERS):
            return True
        body = (await page.locator("body").inner_text()).lower()
        if any(m in body for m in RATE_LIMIT_BODY_MARKERS):
            return True
        stripped = re.sub(r"\s+", " ", body).strip()
        if stripped in ("429", "too many requests", "error 429"):
            return True
    except Exception:
        pass
    return False


async def get_block_reason(page) -> str | None:
    """Return '429', 'cf', '2fa' kalau halaman harus di-skip (tidak
    disimpan sebagai gagal normal)."""
    if await is_rate_limited_page(page):
        return "429"
    if await is_cloudflare_page(page):
        return "cf"
    if await is_two_factor_page(page):
        return "2fa"
    return None
