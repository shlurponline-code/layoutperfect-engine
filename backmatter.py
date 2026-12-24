"""Back-matter links page for Layout Perfect interiors.

Renders the D&H back-matter blocks (trade and wholesale enquiries, the
AuthorCentral book page, the BookClub2K purchase link, the full catalogue and the media and press contact)
as a single centred links page, with a framed URL panel and QR code for each
block. The page is appended after the interior is built, so it works for every
template and trim size.
"""

import io

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as cv
from pypdf import PdfReader, PdfWriter

from isbn_barcode import draw_barcode, isbn13

FONT_DIR = "/usr/share/fonts/truetype/freefont"

C_INK = HexColor("#1F2A38")
C_BODY = HexColor("#4A4A4A")
C_MUTED = HexColor("#8A8578")
C_GOLD = HexColor("#B08D57")
C_GOLD_SOFT = HexColor("#D8CBB2")

STRINGS = {
    "en": {
        "trade": ("TRADE & WHOLESALE ENQUIRIES", "For bulk orders, retail stocking and distribution:"),
        "authorcentral": ("ABOUT THIS BOOK", "Discover more about this book and the author:"),
        "bookclub": ("BUY DIRECT", "Buy direct from the publisher:"),
        "catalogue": ("OUR CATALOGUE", "Browse our full catalogue:"),
    },
    "fr": {
        "trade": ("COMMANDES EN GROS ET DISTRIBUTION", "Pour les commandes en volume, la mise en rayon et la distribution :"),
        "authorcentral": ("A PROPOS DE CE LIVRE", "Decouvrez ce livre et son auteur :"),
        "bookclub": ("ACHAT DIRECT", "Achetez directement chez l'editeur :"),
        "catalogue": ("NOTRE CATALOGUE", "Parcourez notre catalogue complet :"),
    },
    "de": {
        "trade": ("HANDEL UND GROSSHANDEL", "Fuer Grossbestellungen, Einzelhandel und Vertrieb:"),
        "authorcentral": ("UEBER DIESES BUCH", "Mehr ueber dieses Buch und den Autor:"),
        "bookclub": ("DIREKT KAUFEN", "Direkt beim Verlag kaufen:"),
        "catalogue": ("UNSER KATALOG", "Unseren vollstaendigen Katalog ansehen:"),
    },
    "it": {
        "trade": ("ORDINI ALL'INGROSSO E DISTRIBUZIONE", "Per ordini in volume, distribuzione e vendita al dettaglio:"),
        "authorcentral": ("SU QUESTO LIBRO", "Scopri di piu su questo libro e sull'autore:"),
        "bookclub": ("ACQUISTO DIRETTO", "Acquista direttamente dall'editore:"),
        "catalogue": ("IL NOSTRO CATALOGO", "Sfoglia il nostro catalogo completo:"),
    },
    "es": {
        "trade": ("PEDIDOS AL POR MAYOR Y DISTRIBUCION", "Para pedidos en volumen, distribucion y venta al por menor:"),
        "authorcentral": ("SOBRE ESTE LIBRO", "Descubre mas sobre este libro y el autor:"),
        "bookclub": ("COMPRA DIRECTA", "Compra directamente al editor:"),
        "catalogue": ("NUESTRO CATALOGO", "Consulta nuestro catalogo completo:"),
    },
    "nl": {
        "trade": ("HANDEL EN GROOTHANDEL", "Voor bulkbestellingen, detailhandel en distributie:"),
        "authorcentral": ("OVER DIT BOEK", "Ontdek meer over dit boek en de auteur:"),
        "bookclub": ("DIRECT KOPEN", "Koop rechtstreeks bij de uitgever:"),
        "catalogue": ("ONZE CATALOGUS", "Bekijk onze volledige catalogus:"),
    },
    "ja": {
        "trade": ("\u5378\u58f2\u30fb\u53d6\u5f15\u306e\u304a\u554f\u3044\u5408\u308f\u305b", "\u5927\u91cf\u6ce8\u6587\u3001\u5c0f\u58f2\u8ca9\u58f2\u3001\u6d41\u901a\u306b\u3064\u3044\u3066\uff1a"),
        "authorcentral": ("\u3053\u306e\u672c\u306b\u3064\u3044\u3066", "\u3053\u306e\u672c\u3068\u8457\u8005\u306b\u3064\u3044\u3066\u8a73\u3057\u304f\u306f\uff1a"),
        "bookclub": ("\u76f4\u63a5\u8cfc\u5165", "\u51fa\u7248\u793e\u304b\u3089\u76f4\u63a5\u8cfc\u5165\uff1a"),
        "catalogue": ("\u30ab\u30bf\u30ed\u30b0", "\u5168\u30ab\u30bf\u30ed\u30b0\u3092\u898b\u308b\uff1a"),
    },
}


PRESS_STRINGS = {
    "en": ("MEDIA & PRESS CONTACT", "For review copies, interviews and press enquiries:"),
    "fr": ("CONTACT PRESSE", "Pour les exemplaires de presse, les interviews et les demandes des medias :"),
    "de": ("PRESSEKONTAKT", "Fuer Rezensionsexemplare, Interviews und Presseanfragen:"),
    "it": ("CONTATTI STAMPA", "Per copie stampa, interviste e richieste dei media:"),
    "es": ("CONTACTO DE PRENSA", "Para ejemplares de prensa, entrevistas y consultas de medios:"),
    "nl": ("PERS- EN MEDIACONTACT", "Voor recensie-exemplaren, interviews en persvragen:"),
    "ja": ("\u30d7\u30ec\u30b9\u30fb\u30e1\u30c7\u30a3\u30a2\u304b\u3089\u306e\u304a\u554f\u3044\u5408\u308f\u305b", "\u66f8\u8a55\u7528\u898b\u672c\u3001\u30a4\u30f3\u30bf\u30d3\u30e5\u30fc\u3001\u53d6\u6750\u306e\u3054\u4f9d\u983c\u306f\u3053\u3061\u3089\u307e\u3067\uff1a"),
}


OTHER_BOOKS_STRINGS = {
    "en": "OTHER BOOKS BY THIS AUTHOR",
    "fr": "AUTRES LIVRES DE CET AUTEUR",
    "de": "WEITERE BÜCHER DIESES AUTORS",
    "it": "ALTRI LIBRI DI QUESTO AUTORE",
    "es": "OTROS LIBROS DE ESTE AUTOR",
    "nl": "ANDERE BOEKEN VAN DEZE AUTEUR",
    "ja": "\u8457\u8005\u306e\u4ed6\u306e\u672c",
}


ISBN_LABEL = {
    "en": "ISBN",
    "fr": "ISBN",
    "de": "ISBN",
    "it": "ISBN",
    "es": "ISBN",
    "nl": "ISBN",
    "ja": "ISBN",
}


VISIT_STRINGS = {
    "en": "VISIT",
    "fr": "VISITEZ",
    "de": "BESUCHEN",
    "it": "VISITA",
    "es": "VISITE",
    "nl": "BEZOEK",
    "ja": "\u30a2\u30af\u30bb\u30b9",
}


def _language(language):
    base = (language or "en").split("_")[0].split("-")[0].lower()
    return base if base in STRINGS else "en"


def _register_fonts():
    for name, filename in (
        ("San", "FreeSans.ttf"),
        ("SanB", "FreeSansBold.ttf"),
        ("SanI", "FreeSansOblique.ttf"),
    ):
        try:
            pdfmetrics.registerFont(TTFont(name, FONT_DIR + "/" + filename))
        except Exception:
            pass


def _font(text, base):
    try:
        from typeset_engine import cjk_aware_font
        return cjk_aware_font(text, base)
    except Exception:
        return base


def _display_url(url):
    text = (url or "").strip()
    lowered = text.lower()
    if lowered.startswith("https://"):
        text = text[8:]
    elif lowered.startswith("http://"):
        text = text[7:]
    return text.rstrip("/")


def _full_url(url):
    text = (url or "").strip()
    if not text:
        return ""
    if text.lower().startswith("http"):
        return text
    return "https://" + text


def _wrap(text, size, max_width, base="San"):
    text = (text or "").strip()
    if not text:
        return []
    lines = []
    current = ""
    for word in text.split():
        candidate = (current + " " + word).strip()
        if pdfmetrics.stringWidth(candidate, _font(candidate, base), size) <= max_width:
            current = candidate
            continue
        if current:
            lines.append(current)
        current = ""
        if pdfmetrics.stringWidth(word, _font(word, base), size) <= max_width:
            current = word
            continue
        for character in word:
            attempt = current + character
            if pdfmetrics.stringWidth(attempt, _font(attempt, base), size) <= max_width:
                current = attempt
            else:
                if current:
                    lines.append(current)
                current = character
    if current:
        lines.append(current)
    return lines


def _qr_reader(url):
    if not url:
        return None
    try:
        import qrcode
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            # Standard 4-module quiet zone so there is clear white space on
            # every side of the QR code.
            border=4,
        )
        qr.add_data(url)
        qr.make(fit=True)
        image = qr.make_image(fill_color="#1F2A38", back_color="white")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        buffer.seek(0)
        return ImageReader(buffer)
    except Exception:
        return None


def build_blocks(cfg, language="en_GB"):
    """The enabled blocks, in print order, in the book's language."""
    cfg = cfg or {}
    strings = STRINGS[_language(language)]
    blocks = []
    if cfg.get("show_trade", True):
        blocks.append((strings["trade"], cfg.get("trade_url") or "www.dandhpublishing.com/trade"))
    if cfg.get("show_press", False):
        blocks.append(
            (
                PRESS_STRINGS[_language(language)],
                cfg.get("press_url") or "dandhpublishing.com/press",
            )
        )
    if cfg.get("show_authorcentral") and cfg.get("authorcentral_url"):
        blocks.append((strings["authorcentral"], cfg.get("authorcentral_url")))
    if cfg.get("show_bookclub") and cfg.get("bookclub_url"):
        blocks.append((strings["bookclub"], cfg.get("bookclub_url")))
    if cfg.get("show_catalogue"):
        blocks.append((strings["catalogue"], cfg.get("catalogue_url") or "bookclub2k.com/shop"))
    return blocks


def _diamond(c, cx, cy, radius, color=None):
    c.setFillColor(color or C_GOLD)
    path = c.beginPath()
    path.moveTo(cx, cy + radius)
    path.lineTo(cx + radius, cy)
    path.lineTo(cx, cy - radius)
    path.lineTo(cx - radius, cy)
    path.close()
    c.drawPath(path, stroke=0, fill=1)


def _ornament(c, cx, y, half=28):
    c.setStrokeColor(C_GOLD_SOFT)
    c.setLineWidth(0.5)
    c.line(cx - half, y, cx - 5, y)
    c.line(cx + 5, y, cx + half, y)
    _diamond(c, cx, y, 2.3)


def _tracked_width(text, font, size, track):
    if not text:
        return 0.0
    return pdfmetrics.stringWidth(text, font, size) + track * (len(text) - 1)


def _draw_tracked(c, text, font, size, track, color, x, y):
    c.setFont(font, size)
    c.setFillColor(color)
    for character in text:
        c.drawString(x, y, character)
        x += pdfmetrics.stringWidth(character, font, size) + track


def _draw_tracked_centre(c, text, font, size, track, color, y, center):
    x = center - _tracked_width(text, font, size, track) / 2.0
    _draw_tracked(c, text, font, size, track, color, x, y)


def _fit(text, font, size, max_width):
    """A line shortened to fit the text block, so a long title never overruns."""
    value = str(text or "")
    if not value or pdfmetrics.stringWidth(value, font, size) <= max_width:
        return value
    while value and pdfmetrics.stringWidth(value + "...", font, size) > max_width:
        value = value[:-1]
    return value.rstrip() + "..."


def other_books_rows(cfg, language="en_GB"):
    """The titles the author listed by hand, ready to print, in the book's language."""
    other = (cfg or {}).get("other_books") or {}
    if not other.get("enabled"):
        return []
    rows = []
    for book in other.get("books") or []:
        title = str((book or {}).get("title") or "").strip()
        if not title:
            continue
        rows.append(
            {
                "title": title,
                "subtitle": str(book.get("subtitle") or "").strip(),
                "author": str(book.get("author") or "").strip(),
                "series": str(book.get("series") or "").strip(),
                "isbn": str(book.get("isbn") or "").strip(),
                "cover": str(book.get("cover_url") or "").strip(),
            }
        )
    return rows[:8]


EBOOK_RATIO = 1.6  # an ebook cover is 1:1.6, the shape these thumbnails keep


def _cover_reader(url):
    """One entry's cover, fetched once, or None when it cannot be read."""
    url = str(url or "").strip()
    if not url:
        return None
    try:
        import urllib.request

        request = urllib.request.Request(
            url, headers={"User-Agent": "LayoutPerfectEngine/1.0"}
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read()
        if not data:
            return None
        buffer = io.BytesIO(data)
        reader = ImageReader(buffer)
        reader.getSize()
        return (reader, buffer)
    except Exception:
        return None


def _draw_other_book(c, row, index, top, row_height, margin, text_w, label, cover):
    """One title: its cover on one side, its box on the other, alternating."""
    gap = 12.0
    box_h = row_height - 10.0
    bottom = top - 10.0 - box_h
    cover_h = min(box_h, 1.62 * inch)
    cover_w = cover_h / EBOOK_RATIO

    if index % 2 == 0:
        cover_x = margin
        box_x = margin + cover_w + gap
    else:
        cover_x = margin + text_w - cover_w
        box_x = margin
    box_w = text_w - cover_w - gap
    cover_y = bottom + (box_h - cover_h) / 2.0

    if cover is not None:
        reader, _buffer = cover
        try:
            px_w, px_h = reader.getSize()
        except Exception:
            px_w, px_h = 0, 0
        if px_w and px_h:
            fit_h = min(cover_h, cover_w * (float(px_h) / float(px_w)))
            fit_w = fit_h * (float(px_w) / float(px_h))
            c.drawImage(
                reader,
                cover_x + (cover_w - fit_w) / 2.0,
                cover_y + (cover_h - fit_h) / 2.0,
                width=fit_w,
                height=fit_h,
                mask="auto",
            )
    else:
        # No cover supplied: a framed initial keeps the page's rhythm.
        initial = (row["title"][:1] or "?").upper()
        c.setFont(_font(initial, "SanB"), 22)
        c.setFillColor(C_GOLD_SOFT)
        c.drawCentredString(cover_x + cover_w / 2.0, cover_y + cover_h / 2.0 - 8, initial)
    c.setStrokeColor(C_GOLD_SOFT)
    c.setLineWidth(0.5)
    c.rect(cover_x, cover_y, cover_w, cover_h, stroke=1, fill=0)

    # The box: title, then subtitle, then the ISBN, in the opposite column.
    c.setStrokeColor(C_GOLD_SOFT)
    c.roundRect(box_x, bottom, box_w, box_h, 2.5, stroke=1, fill=0)

    inner = 9.0
    text_left = box_x + inner
    text_width = box_w - 2 * inner
    title_size = 9.6
    subtitle_size = 8.4
    isbn_size = 7.6

    title_lines = _wrap(row["title"], title_size, text_width, "SanB")
    while title_size > 7.0 and len(title_lines) * (title_size + 3.0) > box_h * 0.5:
        title_size -= 0.2
        title_lines = _wrap(row["title"], title_size, text_width, "SanB")
    # A title with no subtitle shows the series it belongs to, so the line under
    # the title is never empty when the shelf knows where the book sits.
    secondary = str(row.get("subtitle") or row.get("series") or "").strip()
    subtitle_lines = (
        _wrap(secondary, subtitle_size, text_width, "SanI")[:2] if secondary else []
    )
    isbn_text = (label + " " + row["isbn"]) if row["isbn"] else ""

    block_h = len(title_lines) * (title_size + 3.0)
    if subtitle_lines:
        block_h += len(subtitle_lines) * (subtitle_size + 2.4) + 2.0
    if isbn_text:
        block_h += isbn_size + 7.0

    y = bottom + box_h / 2.0 + block_h / 2.0 - title_size
    for line in title_lines:
        c.setFont(_font(line, "SanB"), title_size)
        c.setFillColor(C_INK)
        c.drawString(text_left, y, line)
        y -= title_size + 3.0
    if subtitle_lines:
        y -= 2.0
        for line in subtitle_lines:
            c.setFont(_font(line, "SanI"), subtitle_size)
            c.setFillColor(C_BODY)
            c.drawString(text_left, y, line)
            y -= subtitle_size + 2.4
    if isbn_text:
        y -= 5.0
        _draw_tracked(
            c, isbn_text, _font(isbn_text, "SanB"), isbn_size, 0.6, C_GOLD, text_left, y
        )


def _other_books_pdf(rows, page_w, page_h, language, path, heading=None):
    """Four titles to a page, each cover and box alternating down the page."""
    heading = str(heading or "").strip() or OTHER_BOOKS_STRINGS[_language(language)]
    label = ISBN_LABEL[_language(language)]
    per_page = 4
    # One author across every title: print the name, so the page belongs to
    # someone rather than to a pronoun.
    authors = {row.get("author", "") for row in rows if row.get("author")}
    author_line = next(iter(authors)) if len(authors) == 1 else ""
    margin = min(0.8 * inch, page_w * 0.13)
    text_w = page_w - 2 * margin
    footer_y = margin * 0.55
    covers = [_cover_reader(row.get("cover")) for row in rows]

    c = cv.Canvas(path, pagesize=(page_w, page_h), initialFontName="San")
    heading_baseline = page_h - margin - 26

    def masthead():
        brand = "D&H PUBLISHING INTERNATIONAL"
        _draw_tracked_centre(
            c, brand, _font(brand, "SanB"), 6.6, 2.6, C_MUTED, page_h - margin, page_w / 2
        )
        _ornament(c, page_w / 2, page_h - margin - 10,
                  min(40.0, max(10.0, text_w / 2.0 - 4.0)))

    def colophon():
        imprint = "D&H PUBLISHING INTERNATIONAL LTD"
        _draw_tracked_centre(
            c, imprint, _font(imprint, "SanB"), 5.6, 1.7, C_MUTED, footer_y, page_w / 2
        )

    top_first = heading_baseline - (38 if author_line else 26)
    top_rest = page_h - margin - 24
    floor = footer_y + 22

    for start in range(0, len(rows), per_page):
        chunk = rows[start : start + per_page]
        if start:
            c.showPage()
            c.showPage()  # leave a verso so every listing starts on a recto
        masthead()
        colophon()
        if chunk:
            _draw_tracked_centre(
                c,
                heading,
                _font(heading, "SanB"),
                9.2,
                1.5,
                C_INK,
                heading_baseline,
                page_w / 2,
            )
            if author_line:
                _draw_tracked_centre(
                    c,
                    author_line.upper(),
                    _font(author_line, "SanB"),
                    7.2,
                    1.2,
                    C_GOLD,
                    heading_baseline - 13,
                    page_w / 2,
                )
        top = top_first if start == 0 else top_rest
        # Rows share the page but never grow past a comfortable thumbnail: one
        # or two titles sit at the top instead of being stretched down it.
        count = len(chunk)
        pitch_gap = 16.0
        box_h = min(1.85 * inch, (top - floor - pitch_gap * (count - 1)) / float(count))
        row_height = box_h + 10.0
        for offset, row in enumerate(chunk):
            position = start + offset
            _draw_other_book(
                c,
                row,
                position,
                top - offset * (box_h + pitch_gap),
                row_height,
                margin,
                text_w,
                label,
                covers[position],
            )
    c.save()
    return path


def append_back_matter(pdf_path, trim_width, trim_height, cfg=None, language="en_GB"):
    """Append the back-matter links page, keeping it on a recto."""
    cfg = cfg or {}
    blocks = build_blocks(cfg, language)
    rows = other_books_rows(cfg, language)
    other_heading = OTHER_BOOKS_STRINGS[_language(language)]
    barcode = isbn13(cfg.get("isbn")) if cfg.get("show_barcode", True) else ""
    if not blocks and not barcode and not rows:
        return None

    _register_fonts()

    page_w = float(trim_width) * inch
    page_h = float(trim_height) * inch
    margin = min(0.95 * inch, page_w * 0.145)
    text_w = page_w - 2 * margin
    qr_size = (16 * 72 / 25.4) if cfg.get("show_qr") else 0.0

    header_size = 9.2
    body_size = 8.6
    leading = body_size + 3.8
    # Clear white space on every side of the QR code inside its box.
    box_h = max(qr_size + 20, 32.0)
    row_title_size = 9.6
    row_meta_size = 8.2

    side_path = pdf_path.replace(".pdf", "_backmatter.pdf")
    c = cv.Canvas(side_path, pagesize=(page_w, page_h), initialFontName="San")

    footer_y = margin * 0.5
    block_top = page_h - margin - 30
    barcode_w = min(text_w * 0.86, 3.05 * inch)
    barcode_h = 0.56 * inch
    barcode_base = footer_y + 30
    floor_y = footer_y + 30 + ((barcode_h + 32) if barcode else 0)

    def masthead():
        brand = "D&H PUBLISHING INTERNATIONAL"
        _draw_tracked_centre(c, brand, _font(brand, "SanB"), 6.6, 2.6, C_MUTED, page_h - margin, page_w / 2)
        _ornament(c, page_w / 2, page_h - margin - 10,
                  min(40.0, max(10.0, text_w / 2.0 - 4.0)))

    def colophon():
        c.setStrokeColor(C_GOLD_SOFT)
        c.setLineWidth(0.5)
        c.line(page_w / 2 - 34, footer_y + 14, page_w / 2 + 34, footer_y + 14)
        _diamond(c, page_w / 2, footer_y + 14, 1.8, C_GOLD)
        imprint = "D&H PUBLISHING INTERNATIONAL LTD"
        _draw_tracked_centre(c, imprint, _font(imprint, "SanB"), 5.6, 1.7, C_MUTED, footer_y, page_w / 2)

    def link_box(cx, top, url, qr):
        label = _display_url(url) or ""
        font = _font(label, "SanB")
        size = 8.6
        max_label = min(text_w * 0.62, 170)
        if pdfmetrics.stringWidth(label, font, size) > max_label:
            while label and pdfmetrics.stringWidth(label + "...", font, size) > max_label:
                label = label[:-1]
            label = label.rstrip() + "..."
        pad = 10.0
        gap = 12.0 if qr is not None else 0.0
        qr_w = qr_size if qr is not None else 0.0
        label_w = max(pdfmetrics.stringWidth(label, font, size), 34.0)
        width = pad * 2 + qr_w + gap + label_w
        width = min(width, text_w)
        left = cx - width / 2.0
        bottom = top - box_h
        c.setStrokeColor(C_GOLD_SOFT)
        c.setLineWidth(0.5)
        c.roundRect(left, bottom, width, box_h, 3.0, stroke=1, fill=0)
        x = left + pad
        if qr is not None:
            c.drawImage(qr, x, bottom + (box_h - qr_size) / 2.0, width=qr_size, height=qr_size, mask="auto")
            x += qr_size + gap
        cy = bottom + box_h / 2.0
        caption = VISIT_STRINGS[_language(language)]
        _draw_tracked(c, caption, _font(caption, "SanB"), 5.6, 1.5, C_GOLD, x, cy + 2.4)
        c.setFont(font, size)
        c.setFillColor(C_INK)
        c.drawString(x, cy - 8.6, label)
        return bottom

    measured = []
    for header, body in [block[0] for block in blocks]:
        lines = _wrap(body, body_size, text_w * 0.72, "SanI")
        height = header_size + 8 + len(lines) * leading + 10 + box_h
        measured.append((height, lines))


    gap = 24.0
    total = sum(item[0] for item in measured) + gap * (len(measured) - 1)
    available = block_top - floor_y
    slack = available - total
    start = block_top
    if slack > 0:
        gap += min(slack / max(len(measured), 1), 44)
        start = block_top - min(slack * 0.3, 76)

    state = {"started": False}

    def start_page():
        if state["started"]:
            c.showPage()
        state["started"] = True
        masthead()
        colophon()
        if barcode:
            draw_barcode(c, barcode, page_w / 2.0, barcode_base, barcode_w, barcode_h)

    start_page()

    y = start
    for index, item in enumerate(measured):
        height, lines = item
        if index:
            if y - height < floor_y:
                start_page()
                y = block_top
            else:
                # The ornament stays inside the text area and keeps clear of
                # the QR code in the box above it.
                orn_half = min(24.0, max(8.0, text_w / 2.0 - 4.0))
                orn_y = y + max(gap / 2.0 - 3.0, 14.0)
                _ornament(c, page_w / 2, orn_y, orn_half)
                y -= gap
        if index < len(blocks):
            (header, body), url = blocks[index][0], blocks[index][1]
            qr = _qr_reader(_full_url(url)) if qr_size else None
            _draw_tracked_centre(c, header, _font(header, "SanB"), header_size, 1.5, C_INK, y, page_w / 2)
            y -= header_size + 6
            for line in lines:
                c.setFont(_font(line, "SanI"), body_size)
                c.setFillColor(C_BODY)
                c.drawCentredString(page_w / 2, y, line)
                y -= leading
            y -= 9
            y = link_box(page_w / 2, y, url, qr)
            continue

    c.save()

    writer = PdfWriter(clone_from=PdfReader(pdf_path))
    if blocks or barcode:
        # The links page always lands on a recto.
        if len(writer.pages) % 2 == 1:
            writer.add_blank_page(width=page_w, height=page_h)
        writer.append(PdfReader(side_path))
    if rows:
        # The author's other titles get a recto of their own, four to a page.
        books_path = pdf_path.replace(".pdf", "_otherbooks.pdf")
        _other_books_pdf(rows, page_w, page_h, language, books_path, str((cfg.get("other_books") or {}).get("heading") or "").strip())
        if len(writer.pages) % 2 == 1:
            writer.add_blank_page(width=page_w, height=page_h)
        writer.append(PdfReader(books_path))
    with open(pdf_path, "wb") as handle:
        writer.write(handle)
    return side_path
