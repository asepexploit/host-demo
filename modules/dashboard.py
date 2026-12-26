import asyncio
import re

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from config import Settings, Selectors
from utils import setup_logger

log = setup_logger()


def _extract_int(text: str) -> int | None:
    match = re.search(r"\d+", text)
    return int(match.group()) if match else None


class DashboardVerifier:
    def __init__(self, page: Page):
        self.page = page

    async def _check_selector(self, selector: str) -> tuple[str, bool, int]:
        # SENGAJA tidak ada try/except di sini - .count() Playwright TIDAK
        # PERNAH raise buat selector yang memang tidak ada di halaman (itu
        # normal, hasilnya count=0). Satu-satunya cara ini bisa raise
        # adalah page/context yang sudah rusak (driver mati, dll) - exception
        # itu WAJIB kelihatan di verify() di bawah, BUKAN ditelan diam-diam
        # jadi "selector tidak ditemukan" biasa.
        count = await self.page.locator(selector).count()
        return selector, count > 0, count

    async def verify(self) -> bool:
        log.debug("Memverifikasi dashboard...")

        # Halaman kemungkinan baru saja redirect setelah submit - kasih
        # kesempatan singkat untuk settle, resolve cepat kalau sudah selesai.
        try:
            await self.page.wait_for_load_state(
                "domcontentloaded", timeout=Settings.FORM_TIMEOUT
            )
        except PlaywrightTimeout:
            pass

        tasks = [
            self._check_selector(sel)
            for sel in Selectors.DASHBOARD_INDICATORS
        ]
        # return_exceptions=True - kalau page/context rusak di tengah
        # verifikasi, SEMUA/sebagian _check_selector() bisa raise (lihat
        # komentar di _check_selector). Dideteksi & diteruskan ke atas di
        # bawah, bukan dibiarkan bikin asyncio.gather() mentah-mentah
        # meledak lalu meninggalkan task lain yang masih jalan di belakang.
        results = await asyncio.gather(*tasks, return_exceptions=True)

        errors = [r for r in results if isinstance(r, BaseException)]
        if errors and len(errors) == len(results):
            # SEMUA pengecekan gagal dengan exception (bukan cuma "tidak
            # ketemu" biasa) - ini tanda kuat page/context sudah rusak total,
            # BUKAN dashboard yang memang tidak ada. Lempar balik ke caller
            # (core/pipeline.py) supaya ditangani dengan benar (restart
            # otomatis kalau driver mati, atau ditandai gagal dengan jelas) -
            # BUKAN disangka "dashboard tidak terdeteksi" lalu lolos jadi
            # "success_sepertinya".
            raise errors[0]

        missing = []
        found_count = 0
        for r in results:
            if isinstance(r, BaseException):
                log.warning("Gagal cek selector dashboard (page bermasalah?): %s", r)
                continue
            selector, found, count = r
            if found:
                log.debug("  [OK] '%s' ditemukan (%d elemen)", selector, count)
                found_count += 1
            else:
                log.debug("  [GAGAL] '%s' tidak ditemukan", selector)
                missing.append(selector)

        if found_count > 0:
            log.debug(
                "Dashboard terdeteksi (%d/%d indikator).",
                found_count, len(Selectors.DASHBOARD_INDICATORS),
            )
            return True

        log.debug("Tidak ada indikator dashboard yang terdeteksi.")
        return False

    # Union elemen tile klasik (WHMCS Six/Twenty-One/Nexus, custom panel)
    # DAN elemen generik (.card/.widget/.panel/.box) - yang generik ini
    # aman dipakai karena tetap DISARING lewat kecocokan kata kunci
    # judulnya di bawah (_SERVICE_TITLE_KEYWORDS/_DOMAIN_TITLE_KEYWORDS),
    # bukan dipakai mentah-mentah.
    _TILE_SELECTOR = (
        ".tile, .tile-card, .a1-tile, .service-section, .service-wrap, "
        ".mergecolor, .info-box, .statbox, .pt-strip__item, "
        ".dashboard-widget, .dashboard-home-stat, .rounded-2xl, "
        ".hosting-panal, .dash-tile, .card, .card-body, .widget, .panel, "
        ".panel-body, .box, .summary-box, .overview-box, .dashboard-card, "
        ".stat-card, .nx-ca-stat-tile, .ca-metric, "
        # ".../box" (bukan "/box__body") SENGAJA tidak dipakai - wrapper
        # terluarnya juga punya badge lain (mis. "167 Pending Domains")
        # yang nempel di sebelah kotak statistik, bukan bagian dari
        # kotak itu sendiri. Kalau tile-nya se-wrapper terluar, badge
        # itu ikut ke-scan jadi stat_el match (lewat "strong" generik
        # di _STAT_SELECTOR) dan KETUKAR sama angka statistik aslinya.
        # "/box__body" scope-nya cuma 2 <h6> (angka + label) doang.
        ".client__area__proforomance__box__body, "
        ".quick-btn, .homepage-feat, .dashboard-tile"
    )
    _STAT_SELECTOR = (
        r".stat, .a1-tile-stat, .tile-stat, h3, .pt-strip__value, .boxttl, "
        r".dashboard-home-stat__value, .text-\[20px\], .host-user, "
        r".dash-stat, .badge, .label, .count, .number, span.value, strong, "
        r".nx-ca-stat-num, .ca-metric-val, .qty"
    )
    _TITLE_SELECTOR = (
        r".title, .a1-tile-title, .tile-title, h4, h2, .pt-strip__label, "
        r".widgetTitle, .dashboard-home-stat__title, .text-\[10px\], "
        r".card-title, .widget-title, .panel-title, .box-title, h5, h6, "
        r".nx-ca-stat-label, .ca-metric-lbl, .quick-btn-title, .desc"
    )
    # Layout WHMCS lain (mis. "Serviços 1 / Ativo 0") - judul & angka total
    # digabung di <h4>, angka yang BENERAN dipakai ada di baris "Ativo"/
    # "Aktif" terpisah (<p>Ativo <span class="badge">0</span></p>). Dicoba
    # DULUAN sebelum _STAT_SELECTOR biasa, supaya angka "Ativo" yang
    # dipakai, bukan angka total kepemilikan di <h4>. Mencakup sinonim
    # beberapa bahasa lain yang konsisten dengan keyword judul di bawah
    # (pt "Ativo", id "Aktif", es "Activo", fr "Actif", en "Active").
    _ACTIVE_STAT_SELECTOR = (
        "p:has-text('Ativo') .badge, p:has-text('Aktif') .badge, "
        "p:has-text('Activo') .badge, p:has-text('Actif') .badge, "
        "p:has-text('Active') .badge, "
        "p:has-text('Ativo') .count, p:has-text('Aktif') .count"
    )

    # Tema modern WHMCS (Lagom next-gen, shadcn-style) - grid card dengan
    # label + angka (tabular-nums), bukan struktur .tile/.title klasik.
    _MODERN_CARD_SELECTORS = (
        "[data-slot='card']", "div.grid [data-slot='card']", ".grid-cols-1 [data-slot='card']",
    )
    _MODERN_STAT_SELECTORS = (
        'span[role="status"]', "span.tabular-nums", ".text-3xl.font-bold",
        "[class*='text-3xl'][class*='font-bold']",
    )
    _MODERN_LABEL_SELECTORS = (
        "p.uppercase", "p[class*='uppercase']", "p.text-muted-foreground", "p.font-medium", "p",
    )

    # Sinonim judul tile Services/Domains di 26 lokal bahasa resmi WHMCS
    # (docs.whmcs.com/system/localization) + beberapa sinonim regional
    # panel lain. Daftar sekecil apa pun di sini berarti panel berbahasa
    # itu akan DIANGGAP "tidak ada datanya" (services/domains None) alih-
    # alih "datanya 0" - bug nyata yang pernah kejadian waktu daftar ini
    # cuma berisi beberapa kata (lihat insiden panel berbahasa Mandarin).
    _SERVICE_TITLE_KEYWORDS = (
        # English
        "service", "services", "my services", "active products", "active services",
        "products/services", "product", "products", "hosting", "subscription",
        "subscriptions", "package", "packages", "my products",
        # Portuguese (pt / pt-br)
        "serviço", "serviços", "meus serviços", "produto", "produtos", "assinatura", "hospedagem",
        # Spanish
        "servicio", "servicios", "mis servicios", "producto", "productos", "alojamiento",
        # German
        "dienst", "dienste", "meine services", "produkt", "produkte",
        # French
        "mes produits", "produits & services", "produit", "produits", "abonnement",
        "hébergement", "hebergement",
        # Italian
        "servizi", "mio servizio", "prodotto", "prodotti",
        # Dutch
        "diensten", "mijn services", "producten",
        # Turkish
        "hizmet", "hizmetler", "hizmetlerim", "ürün", "barındırma", "barindirma",
        # Arabic
        "الخدمات", "خدمات", "منتجاتي", "منتجات", "استضافة",
        # Indonesian / Malay
        "layanan", "jasa", "produk", "langganan",
        # Russian / Ukrainian
        "услуг", "услуги", "хостинг", "продукт",
        # Polish / Czech / Scandinavian
        "usług", "uslugi", "služb", "sluzb", "tjänst", "tjanst", "palvelu",
        # Chinese
        "服务",
        # Generic / panel terms
        "vps", "server", "servers", "plan", "plans",
    )
    _DOMAIN_TITLE_KEYWORDS = (
        # English
        "domain", "domains", "my domains", "domain name", "domain names",
        "registered domains", "active domains",
        # Portuguese
        "domínio", "dominio", "domínios", "dominios", "meus domínios", "meus dominios",
        "nome de domínio",
        # Spanish
        "mis dominios", "nombre de dominio",
        # German
        "domäne", "domane", "domänen", "domanen",
        # French
        "domaine", "domaines", "noms de domaines", "nom de domaine",
        # Italian
        "domini", "mio dominio", "nome a dominio",
        # Dutch
        "domein", "domeinen", "mijn domeinen",
        # Turkish
        "alan adı", "alan adi", "alan adları", "alan adlari",
        # Arabic
        "النطاقات", "نطاق", "نطاقات", "الدومينات", "دومين", "دومينات",
        # Indonesian / Malay
        "nama domain",
        # Russian / Ukrainian
        "домен", "домены",
        # Polish / Scandinavian
        "domena", "domeny", "domene", "domæne", "domän",
        # Chinese
        "网域", "域名",
        # Generic / DNS related
        "dns", "registrar", "whois", "tld",
    )

    async def _read_active_stat(self, container) -> int | None:
        try:
            active_loc = container.locator(self._ACTIVE_STAT_SELECTOR)
            if await active_loc.count() > 0:
                text = (await active_loc.first.text_content() or "").strip()
                return _extract_int(text)
        except Exception:
            pass
        return None

    async def _stat_via_action_link(self, href_key: str) -> int | None:
        """Lapis 1: link WHMCS klasik (`a[href*='action=services']` /
        'action=domains') - paling akurat untuk WHMCS standar karena
        independen dari bahasa/terjemahan judul tile-nya."""
        # "div[class*='col...']" SENGAJA DIHAPUS dari daftar di bawah -
        # 2x kejadian nyata selector itu salah tangkap container yang
        # kelewat BESAR (bukan 1 tile spesifik): pertama "grid-cols-2"
        # (util grid Tailwind, pembungkus SELURUH grid), lalu "col-"
        # ternyata JUGA kena "xl:col-span-8" (util lebar kolom Tailwind,
        # nempel di section/widget BESAR lain di halaman yang sama -
        # bukan tile kecil). Substring match ke util class grid modern
        # terlalu riskan dipakai buat nebak "1 tile = 1 div pembungkus"
        # - lapis 2 (_stat_via_tile_scan di bawah) sudah cukup akurat
        # jadi fallback-nya, tanpa perlu heuristik ini sama sekali.
        container = None
        for sel in (
            f"a.tile[href*='{href_key}']",
            f".tile:has(a[href*='{href_key}'])",
            f".service-section:has(a[href*='{href_key}'])",
            # Sempat dicoba tambah "a[href*='{href_key}']:has(...)" (buat
            # tangkap <a> tanpa class yang langsung bungkus <strong>N</
            # strong>) - DIHAPUS lagi. 2x kejadian nyata: versi longgar
            # (:has ke SEMUA keturunan) ketuker ambil badge TIDAK TERKAIT
            # yang nempel di section lain tapi sama-sama di bawah <a>
            # yang sama (mis. "198 Pending Product/Services"); versi
            # ketat (anak LANGSUNG doang) malah GAGAL nangkep widget asli
            # yang strong-nya dibungkus 1 <div> dulu (nyata: "Active
            # services: 9"). Tidak ada aturan sederhana yang aman buat
            # SEMUA variasi tema - lebih aman balikin None (tidak tahu)
            # daripada terus nebak dan berisiko salah di tema lain yang
            # belum pernah ketemu.
        ):
            loc = self.page.locator(sel)
            try:
                if await loc.count() > 0:
                    container = loc.first
                    break
            except Exception:
                continue
        if container is None:
            return None

        val = await self._read_active_stat(container)
        if val is not None:
            return val
        try:
            stat_el = container.locator(".stat")
            if await stat_el.count() > 0:
                digit = _extract_int((await stat_el.first.inner_text()).strip())
                if digit is not None:
                    return digit
        except Exception:
            pass
        try:
            # _STAT_SELECTOR (lebih luas dari ".stat" literal) - dicoba
            # SETELAHNYA biar tema yang literal pakai class ".stat" tetap
            # diprioritaskan (lebih presisi), baru fallback ke tag umum
            # (strong, h3, dst) kalau ".stat" tidak ada.
            stat_el2 = container.locator(self._STAT_SELECTOR)
            if await stat_el2.count() > 0:
                digit = _extract_int(await self._first_nonempty_text(stat_el2))
                if digit is not None:
                    return digit
        except Exception:
            pass
        try:
            title_el = container.locator(".title")
            if await title_el.count() > 0:
                digit = _extract_int((await title_el.first.inner_text()).strip())
                if digit is not None:
                    return digit
        except Exception:
            pass
        # Container KETEMU tapi angkanya tidak ketemu di mana pun - JANGAN
        # nebak 0 (lihat komentar panjang di _stat_via_tile_scan soal
        # kenapa menebak 0 itu bahaya kalau akun sebenarnya tidak kosong).
        return None

    @staticmethod
    async def _first_nonempty_text(
        locator, max_candidates: int = 6, skip_pure_digits: bool = False
    ) -> str:
        """_TITLE_SELECTOR/_STAT_SELECTOR SENGAJA gabungan banyak tag beda
        (h2, h3, h4, h5, h6, dst) via OR - cocok buat macam-macam tema,
        tapi akibatnya kalau 1 tile punya BEBERAPA elemen yang cocok
        selector itu, `.first` Playwright ambil yang PALING AWAL di urutan
        DOM, BUKAN yang paling masuk akal. Nyata ditemukan: tile pakai
        <h2><i class="ikon"></i></h2> (cuma ikon, teks KOSONG) SEBELUM
        <h6>Services</h6> (judul asli) - `.first` ambil <h2> yang kosong,
        title_text jadi "" dan tile itu ke-skip padahal datanya ada.
        Ambil kandidat pertama yang teksnya TIDAK KOSONG, bukan cuma yang
        pertama muncul di DOM.

        skip_pure_digits=True (dipakai buat ambil JUDUL, bukan angka) -
        lewati dulu kandidat yang isinya angka MURNI. Nyata ditemukan:
        tema lain pakai TAG SAMA (<h6>) buat angka DAN label-nya (beda
        cuma di class), mis. <h6 class="...">10</h6><h6 class="...">
        Domains</h6> - keduanya sama-sama cocok _TITLE_SELECTOR (h6).
        Tanpa guard ini, "10" (angka asli) kepilih duluan dikira judul,
        "Domains" (judul asli) tidak pernah kebaca, tile jadi ke-skip
        total. Kalau SEMUA kandidat ternyata angka murni (jarang -
        theme yang benar-benar tidak punya teks label sama sekali),
        tetap pakai yang pertama ketemu supaya tidak kehilangan info."""
        try:
            count = await locator.count()
        except Exception:
            return ""
        first_digit_fallback = ""
        for i in range(min(count, max_candidates)):
            try:
                text = (await locator.nth(i).text_content() or "").strip()
            except Exception:
                continue
            if not text:
                continue
            if skip_pure_digits and text.isdigit():
                if not first_digit_fallback:
                    first_digit_fallback = text
                continue
            return text
        return first_digit_fallback

    @staticmethod
    async def _first_digit_text(locator, max_candidates: int = 6) -> str:
        """Kebalikan dari skip_pure_digits=True di atas - cari kandidat
        yang isinya angka MURNI. Dipakai sebagai fallback kalau
        _STAT_SELECTOR tidak ketemu APA PUN dalam tile (tema yang pakai
        TAG SAMA buat angka & label, mis. <h6>10</h6><h6>Domains</h6> -
        keduanya cuma match _TITLE_SELECTOR, _STAT_SELECTOR tidak match
        h6 sama sekali). Angkanya kemungkinan nyelip di antara kandidat
        _TITLE_SELECTOR juga - dicari di situ."""
        try:
            count = await locator.count()
        except Exception:
            return ""
        for i in range(min(count, max_candidates)):
            try:
                text = (await locator.nth(i).text_content() or "").strip()
            except Exception:
                continue
            if text.isdigit():
                return text
        return ""

    async def _stat_via_tile_scan(self, keywords: tuple[str, ...]) -> int | None:
        """Lapis 2: cari tile dashboard (mis. kartu 'Services'/'Domains')
        lewat teks judulnya, lalu ambil angka stat-nya. None kalau tile
        tidak ketemu sama sekali (bukan 0, tapi memang tidak ada
        datanya)."""
        tiles = self.page.locator(self._TILE_SELECTOR)
        try:
            tile_count = await tiles.count()
        except Exception:
            return None

        # Tile yang judulnya cocok TAPI tidak ketemu angka stat apa pun di
        # dalamnya di-skip (coba tile lain) alih-alih langsung dipakai apa
        # adanya. _TILE_SELECTOR & keyword judulnya sengaja luas (match
        # "product"/"produk" dkk sebagai sinonim "service"), jadi di
        # halaman yang juga punya konten promosi/marketing (mis. kartu CTA
        # "Browse Products" tanpa angka apa pun), tile PROMOSI itu bisa
        # KEBETULAN cocok judulnya DULUAN (urutan DOM) sebelum tile STAT
        # ASLI ("Services" beneran, isinya angka).
        #
        # Kalau SELURUH tile yang judulnya cocok ternyata tidak ada SATU
        # PUN yang punya angka (nyata ditemukan: tema dashboard yang di
        # halaman itu cuma ada link menu "My Services" tanpa widget angka
        # apa pun - halaman memang tidak punya info itu sama sekali),
        # function ini balikin None di akhir - JANGAN nebak 0. Nebak 0
        # itu tebakan, bukan data asli, dan kalau akun itu SEBENARNYA
        # tidak kosong, nebak 0 bikin akun aktif disangka kosong (bahaya).
        # None (tidak diketahui) lebih aman - caller (stats_are_empty)
        # sudah menganggap None = JANGAN anggap kosong.

        for i in range(tile_count):
            tile = tiles.nth(i)
            try:
                if not await tile.is_visible():
                    continue
                title_el = tile.locator(self._TITLE_SELECTOR)
                # WAJIB cek count() dulu - Locator.text_content() Playwright
                # NUNGGU elemen itu ADA di DOM sampai habis timeout default
                # (30 detik) kalau count-nya 0, bukan langsung balikin ""
                # macam disangka. _TILE_SELECTOR sengaja generik (.card,
                # .box, .panel, dst) supaya luas jangkauannya - banyak
                # elemen yang cocok itu TIDAK PUNYA judul sama sekali di
                # dalamnya, dan tanpa guard ini tiap tile begitu bikin
                # seluruh proses macet puluhan detik PER TILE, bisa berkali
                # lipat kalau banyak tile yang kena (nyata: ditemukan bikin
                # 1 akun macet 1 menit+ di halaman dashboard tertentu).
                if await title_el.count() == 0:
                    continue
                title_text = (
                    await self._first_nonempty_text(title_el, skip_pure_digits=True)
                ).lower()
            except Exception:
                continue

            if not title_text or not any(keyword in title_text for keyword in keywords):
                continue

            val = await self._read_active_stat(tile)
            if val is not None:
                return val

            try:
                stat_el = tile.locator(self._STAT_SELECTOR)
                if await stat_el.count() == 0:
                    title_digit = _extract_int(title_text)
                    if title_digit is not None:
                        return title_digit
                    # Tema yang angka & labelnya pakai TAG SAMA (mis.
                    # <h6>10</h6><h6>Domains</h6> - keduanya cuma match
                    # _TITLE_SELECTOR, _STAT_SELECTOR sama sekali tidak
                    # match h6) - cari angka di antara kandidat title_el.
                    sibling_digit = await self._first_digit_text(title_el)
                    if sibling_digit:
                        return int(sibling_digit)
                    continue
                stat_text = await self._first_nonempty_text(stat_el)
            except Exception:
                continue

            digits = _extract_int(stat_text)
            if digits is not None:
                return digits
            title_digit = _extract_int(title_text)
            if title_digit is not None:
                return title_digit

        return None

    async def _modern_card_label(self, card) -> str:
        for sel in self._MODERN_LABEL_SELECTORS:
            loc = card.locator(sel).first
            try:
                if await loc.count() == 0:
                    continue
                text = (await loc.inner_text()).strip()
                if text and len(text) < 80:
                    return text.lower()
            except Exception:
                continue
        return ""

    async def _modern_card_stat(self, card) -> int:
        for sel in self._MODERN_STAT_SELECTORS:
            loc = card.locator(sel).first
            try:
                if await loc.count() == 0:
                    continue
                text = (await loc.inner_text()).strip()
                digits = _extract_int(text)
                if digits is not None:
                    return digits
            except Exception:
                continue
        return 0

    async def _stat_via_modern_cards(self, keywords: tuple[str, ...]) -> int | None:
        """Lapis 3: tema WHMCS modern (Lagom next-gen, shadcn-style) -
        grid card dengan label + angka, bukan struktur .tile/.title
        klasik."""
        cards = None
        for sel in self._MODERN_CARD_SELECTORS:
            loc = self.page.locator(sel)
            try:
                if await loc.count() >= 2:
                    cards = loc
                    break
            except Exception:
                continue
        if cards is None:
            return None

        try:
            count = await cards.count()
        except Exception:
            return None

        for i in range(count):
            card = cards.nth(i)
            try:
                if not await card.is_visible():
                    continue
                label = await self._modern_card_label(card)
                if not label or not any(k in label for k in keywords):
                    continue
                return await self._modern_card_stat(card)
            except Exception:
                continue

        return None

    async def _stat_for(self, href_key: str, keywords: tuple[str, ...]) -> int | None:
        """Coba temukan angka stat (Services atau Domains) lewat 3 cara
        berurutan, balik None hanya kalau SEMUA cara gagal (elemen/tile-
        nya memang tidak ada sama sekali di halaman, bukan sekadar gagal
        baca angkanya)."""
        val = await self._stat_via_action_link(href_key)
        if val is not None:
            return val
        val = await self._stat_via_tile_scan(keywords)
        if val is not None:
            return val
        return await self._stat_via_modern_cards(keywords)

    async def get_stats(self) -> tuple[int | None, int | None]:
        """Ambil angka Services & Domains sekali jalan - dipakai pipeline.py
        buat log baris 'WHMCS -> S=.. D=..' (gaya otomation-host) SEBELUM
        memutuskan kosong/tidaknya, tanpa query Playwright dobel."""
        services = await self._stat_for("action=services", self._SERVICE_TITLE_KEYWORDS)
        domains = await self._stat_for("action=domains", self._DOMAIN_TITLE_KEYWORDS)
        return services, domains

    @staticmethod
    def stats_are_empty(services: int | None, domains: int | None) -> bool:
        """True kalau akun dianggap kosong - tidak perlu disimpan.

        Services WAJIB ketemu (kalau tidak ketemu sama sekali, tidak bisa
        dipastikan apa-apa, anggap TIDAK kosong biar aman).

        Domains OPSIONAL: beberapa panel memang tidak punya tile Domains
        di dashboard-nya. Kalau tile Domains tidak ketemu SAMA SEKALI di
        halaman, cukup Services=0 saja sudah dianggap kosong. Tapi kalau
        tile Domains ADA, dua-duanya (Services DAN Domains) harus 0 -
        supaya panel yang beneran punya domain tidak salah dianggap kosong
        gara-gara cuma lihat Services."""
        if services is None:
            return False
        if domains is None:
            is_empty = services == 0
            if is_empty:
                log.debug("Services=0, tile Domains tidak ada di halaman - akun dianggap kosong.")
            return is_empty

        is_empty = services == 0 and domains == 0
        if is_empty:
            log.debug("Services=0, Domains=0 - akun dianggap kosong.")
        return is_empty

    async def is_empty_account(self) -> bool:
        services, domains = await self.get_stats()
        return self.stats_are_empty(services, domains)
