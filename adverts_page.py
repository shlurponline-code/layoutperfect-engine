"""Advertiser page for Layout Perfect interiors.

One printed page carrying up to four advertisers' images, laid out as a
two-by-two grid of equal boxes: two across the top, two across the bottom.
Each box is a quarter of the safe area - the page inside a 0.5" margin, so
nothing runs into the trim edge or the bleed - with a 0.15" gutter between
boxes. Images are cropped to fill their box (never stretched), and an empty
slot keeps its outline so the four quarters stay put.

Drawn as a separate single-page PDF and merged into the interior the same way
as the partner page: after the back matter, or as a front plate.
"""

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import inch
from reportlab.pdfgen import canvas as cv
from pypdf import PdfReader, PdfWriter

from partner_page import _cover_image, _fetch_image, _register_serifs

# The safe area: 0.5" in from every trim edge, and a 0.15" gutter between the
# four boxes. src/lib/advertPage.js mirrors these numbers for the editor's
# size guidance, so change both together.
SAFE_MARGIN = 0.5 * inch
GUTTER = 0.15 * inch

C_RULE = HexColor("#D8D2C4")


def advert_boxes(page_w, page_h):
    """The four equal advert boxes in points, reading order (top-left first)."""
    box_w = (page_w - 2 * SAFE_MARGIN - GUTTER) / 2.0
    box_h = (page_h - 2 * SAFE_MARGIN - GUTTER) / 2.0
    left = SAFE_MARGIN
    right = SAFE_MARGIN + box_w + GUTTER
    top = page_h - SAFE_MARGIN - box_h
    bottom = SAFE_MARGIN
    return [
        (left, top, box_w, box_h),
        (right, top, box_w, box_h),
        (left, bottom, box_w, box_h),
        (right, bottom, box_w, box_h),
    ]


def _advert_urls(cfg):
    """Up to four image addresses, keeping each slot's position."""
    adverts = cfg.get("adverts") or []
    if not isinstance(adverts, list):
        return []
    urls = []
    for advert in adverts[:4]:
        if isinstance(advert, dict):
            urls.append(str(advert.get("image_url") or "").strip())
        else:
            urls.append(str(advert or "").strip())
    return urls


def _page_pdf(pdf_path, page_w, page_h, cfg):
    side_path = pdf_path.replace(".pdf", "_adverts.pdf")
    _register_serifs()
    c = cv.Canvas(side_path, pagesize=(page_w, page_h), initialFontName="Gar")
    # Invisible marker so the file check can recognise an advert page. The
    # render mode lives on the text object, not the canvas.
    marker = c.beginText(4, 4)
    marker.setFont("Gar", 1)
    marker.setTextRenderMode(3)
    marker.textOut("LP:ADVERT_PAGE")
    c.drawText(marker)
    urls = _advert_urls(cfg)
    for slot, url in zip(advert_boxes(page_w, page_h), urls):
        x, y, width, height = slot
        image = _fetch_image(url) if url else None
        drawn = image is not None and _cover_image(c, image, x, y, width, height)
        # A hairline keeps the quarter visible: it separates white adverts
        # from the page and marks an empty slot without pretending to fill it.
        c.saveState()
        c.setStrokeColor(C_RULE)
        c.setLineWidth(0.4 if drawn else 0.6)
        c.rect(x, y, width, height, stroke=1, fill=0)
        c.restoreState()
    c.showPage()
    c.save()
    return side_path


def apply_adverts_page(pdf_path, trim_width, trim_height, cfg=None):
    """Merge the advertiser page: after the back matter, or as a front plate."""
    cfg = cfg or {}
    if not cfg.get("enabled"):
        return None
    if not any(_advert_urls(cfg)):
        return None

    page_w = float(trim_width) * inch
    page_h = float(trim_height) * inch
    side_path = _page_pdf(pdf_path, page_w, page_h, cfg)
    placement = str(cfg.get("placement") or "back").strip().lower()

    if placement == "front":
        # Front: the advert page, a blank verso, then the book. Two extra
        # pages keep the original recto/verso parity.
        # Start from the book so its bookmarks and heading tags survive.
        front = PdfWriter()
        front.append(PdfReader(side_path))
        front.add_blank_page(width=page_w, height=page_h)
        writer = PdfWriter(clone_from=PdfReader(pdf_path))
        for n in (1, 0):
            writer.insert_page(front.pages[n], 0)
    else:
        writer = PdfWriter(clone_from=PdfReader(pdf_path))
        if len(writer.pages) % 2 == 1:
            writer.add_blank_page(width=page_w, height=page_h)
        writer.append(PdfReader(side_path))

    with open(pdf_path, "wb") as handle:
        writer.write(handle)
    return side_path