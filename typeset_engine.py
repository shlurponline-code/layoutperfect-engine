#!/usr/bin/env python3
"""
Layout Perfect Typesetting Engine â "From These Streets" Template
=================================================================
Biographical/portrait profile layout for D&H Publishing International.
5.5 x 8.5 inch trim, mirrored margins, warm brown accents, centred folios,
fleuron ornaments, three-dot profile separators, themed chapter openers.
"""

import re, os
import pyphen
from reportlab.lib.pagesizes import inch
from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from templates import TEMPLATES, draw_ornament, draw_scene_break, format_chapter_number
from interior import (InteriorFeatures, extract_marked_blocks, apply_marked_blocks,
                      resolve_font, strip_link_markup)

# Supported image formats
SUPPORTED_IMG = {'.jpg', '.jpeg', '.png', '.tiff', '.tif'}
IMAGE_PATTERN = re.compile(r'!\[([^\]]*)\]\(([^)|]+)(?:\|(\w+))?\)')
CAPTION_SZ_OFFSET = 1.5  # caption is this many pt smaller than body
C_CAPTION = HexColor('#666666')
IMG_SPACING = 0.4 * 72 / 2.54  # 0.4cm in points
CAPTION_GAP = 0.15 * 72 / 2.54  # 0.15cm in points
IMG_HEIGHT_CAP = 0.6  # max 60% of text block height

# ââ Dimensions ââââââââââââââââââââââââââââââââââââââââââââââââââââââ
PAGE_W = 5.5 * inch
PAGE_H = 8.5 * inch
# D&H house margins: 2.54cm top/bottom, 1.54cm left, 1.6cm right, 1cm gutter
# Inside (spine) = left + gutter = 1.54 + 1.0 = 2.54cm = 1.0 inch
# Outside = right = 1.6cm = 0.630 inch
MARGIN_INSIDE  = 1.0 * inch     # 2.54cm (1.54cm + 1cm gutter)
MARGIN_OUTSIDE = 0.630 * inch   # 1.6cm
MARGIN_TOP     = 1.0 * inch     # 2.54cm
MARGIN_BOTTOM  = 1.0 * inch     # 2.54cm

# Verso fill config (set by api_server from TypesetConfig)
VERSO_CONTENT = 'none'
VERSO_QUOTES = []
VERSO_QUOTE_STYLE = 'italic'
VERSO_QUOTE_SIZE = 14
VERSO_IMAGES = []
VERSO_IMAGE_CAPTIONS = []
VERSO_IMAGE_SIZE = 'medium'
VERSO_IMAGE_OPACITY = 100
HEADER_Y = PAGE_H - 0.5 * inch
FOOTER_Y = 0.5 * inch

def set_trim_size(width_in, height_in):
    """Set page dimensions globally. Must be called before building.
    Supports all 14 KDP trim sizes."""
    global PAGE_W, PAGE_H, HEADER_Y, FOOTER_Y
    PAGE_W = width_in * inch
    PAGE_H = height_in * inch
    HEADER_Y = PAGE_H - 0.5 * inch
    FOOTER_Y = 0.5 * inch

# ââ Colours âââââââââââââââââââââââââââââââââââââââââââââââââââââââââ
C_BODY    = HexColor('#2C2C2C')
C_BROWN   = HexColor('#8B7355')
C_GREY    = HexColor('#999999')
C_MID     = HexColor('#888888')
C_DARK    = HexColor('#4A4A4A')

# ââ Fonts âââââââââââââââââââââââââââââââââââââââââââââââââââââââââââ
FD = '/usr/share/fonts/truetype/freefont'
pdfmetrics.registerFont(TTFont('Gar',   f'{FD}/FreeSerif.ttf'))
pdfmetrics.registerFont(TTFont('GarB',  f'{FD}/FreeSerifBold.ttf'))
pdfmetrics.registerFont(TTFont('GarI',  f'{FD}/FreeSerifItalic.ttf'))
pdfmetrics.registerFont(TTFont('GarBI', f'{FD}/FreeSerifBoldItalic.ttf'))
pdfmetrics.registerFontFamily('Gar', normal='Gar', bold='GarB',
                              italic='GarI', boldItalic='GarBI')

# Sans-serif fonts (for Modernist, Thriller, Minimal, etc.)
pdfmetrics.registerFont(TTFont('Sans',   f'{FD}/FreeSans.ttf'))
pdfmetrics.registerFont(TTFont('SansB',  f'{FD}/FreeSansBold.ttf'))
pdfmetrics.registerFont(TTFont('SansI',  f'{FD}/FreeSansOblique.ttf'))
pdfmetrics.registerFont(TTFont('SansBI', f'{FD}/FreeSansBoldOblique.ttf'))
pdfmetrics.registerFontFamily('Sans', normal='Sans', bold='SansB', italic='SansI', boldItalic='SansBI')

# Monospace fonts (for Screenplay)
pdfmetrics.registerFont(TTFont('Mono',   f'{FD}/FreeMono.ttf'))
pdfmetrics.registerFont(TTFont('MonoB',  f'{FD}/FreeMonoBold.ttf'))
pdfmetrics.registerFont(TTFont('MonoI',  f'{FD}/FreeMonoOblique.ttf'))
pdfmetrics.registerFont(TTFont('MonoBI', f'{FD}/FreeMonoBoldOblique.ttf'))
pdfmetrics.registerFontFamily('Mono', normal='Mono', bold='MonoB', italic='MonoI', boldItalic='MonoBI')

# ── Multilingual support ─────────────────────────────────────────────
_CJK_FONT_CANDIDATES = [
    # TrueType fonts (ReportLab-compatible) — checked first
    '/usr/share/fonts/truetype/arphic/uming.ttc',
    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
    '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
    # Noto CJK (CFF/PostScript outlines — ReportLab cannot embed these)
    '/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc',
    '/usr/share/fonts/truetype/noto/NotoSerifCJK-Regular.ttc',
]
_CJK_FONT_CANDIDATES_BOLD = [
    '/usr/share/fonts/truetype/arphic/ukai.ttc',
    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
    '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
    '/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc',
    '/usr/share/fonts/truetype/noto/NotoSerifCJK-Bold.ttc',
]

def _find_cjk_font(bold=False):
    candidates = _CJK_FONT_CANDIDATES_BOLD if bold else _CJK_FONT_CANDIDATES
    for p in candidates:
        if os.path.exists(p):
            return p
    return None

# Always register CJK fonts so Chinese/Japanese/Korean characters render
# correctly regardless of the book's language setting.
_CJK_REGULAR = _find_cjk_font(bold=False)
_CJK_BOLD_PATH = _find_cjk_font(bold=True)
if _CJK_REGULAR:
    pdfmetrics.registerFont(TTFont('CJK',   _CJK_REGULAR, subfontIndex=0))
    pdfmetrics.registerFont(TTFont('CJKB',  _CJK_BOLD_PATH or _CJK_REGULAR, subfontIndex=0))
    pdfmetrics.registerFont(TTFont('CJKI',  _CJK_REGULAR, subfontIndex=0))
    pdfmetrics.registerFont(TTFont('CJKBI', _CJK_BOLD_PATH or _CJK_REGULAR, subfontIndex=0))
    pdfmetrics.registerFontFamily('CJK', normal='CJK', bold='CJKB',
                                  italic='CJKI', boldItalic='CJKBI')

def has_cjk(text):
    """Check if text contains CJK (Chinese, Japanese, Korean) characters."""
    if not text:
        return False
    for ch in text:
        cp = ord(ch)
        if (0x4E00 <= cp <= 0x9FFF or   # CJK Unified Ideographs
            0x3400 <= cp <= 0x4DBF or   # CJK Extension A
            0x3000 <= cp <= 0x303F or   # CJK Symbols and Punctuation
            0x3040 <= cp <= 0x30FF or   # Hiragana + Katakana
            0x31F0 <= cp <= 0x31FF or   # Katakana Phonetic Extensions
            0x3200 <= cp <= 0x32FF or   # Enclosed CJK Letters
            0xF900 <= cp <= 0xFAFF or   # CJK Compatibility Ideographs
            0xFE30 <= cp <= 0xFE4F or   # CJK Compatibility Forms
            0xFF00 <= cp <= 0xFFEF or   # Halfwidth/Fullwidth Forms
            0x1100 <= cp <= 0x11FF or   # Hangul Jamo
            0xAC00 <= cp <= 0xD7AF or   # Hangul Syllables
            0x20000 <= cp <= 0x2A6DF):  # CJK Extension B
            return True
    return False

def cjk_aware_font(text, font):
    """Return CJK font equivalent if text contains CJK characters."""
    if has_cjk(text) and _CJK_REGULAR:
        mapping = {
            'Gar': 'CJK', 'GarB': 'CJKB', 'GarI': 'CJKI', 'GarBI': 'CJKBI',
            'Sans': 'CJK', 'SansB': 'CJKB', 'SansI': 'CJKI', 'SansBI': 'CJKBI',
            'Mono': 'CJK', 'MonoB': 'CJKB', 'MonoI': 'CJKI', 'MonoBI': 'CJKBI',
        }
        return mapping.get(font, 'CJK')
    return font

QUOTE_STYLES = {
    'en': {'open': '\u201C', 'close': '\u201D', 'single_open': '\u2018', 'single_close': '\u2019'},
    'fr': {'open': '\u00AB\u00A0', 'close': '\u00A0\u00BB', 'single_open': '\u2018', 'single_close': '\u2019'},
    'de': {'open': '\u201E', 'close': '\u201C', 'single_open': '\u201A', 'single_close': '\u2018'},
    'it': {'open': '\u00AB', 'close': '\u00BB', 'single_open': '\u2018', 'single_close': '\u2019'},
    'es': {'open': '\u00AB', 'close': '\u00BB', 'single_open': '\u2018', 'single_close': '\u2019'},
    'nl': {'open': '\u201C', 'close': '\u201D', 'single_open': '\u2018', 'single_close': '\u2019'},
    'ja': {'open': '\u300C', 'close': '\u300D', 'single_open': '\u300E', 'single_close': '\u300F'},
}

LABELS = {
    'en': {'chapter': 'Chapter', 'page': 'Page', 'contents': 'Contents', 'bibliography': 'Bibliography', 'glossary': 'Glossary', 'index': 'Index', 'acknowledgements': 'Acknowledgements', 'foreword': 'Foreword'},
    'fr': {'chapter': 'Chapitre', 'page': 'Page', 'contents': 'Table des mati\u00e8res', 'bibliography': 'Bibliographie', 'glossary': 'Glossaire', 'index': 'Index', 'acknowledgements': 'Remerciements', 'foreword': 'Avant-propos'},
    'de': {'chapter': 'Kapitel', 'page': 'Seite', 'contents': 'Inhaltsverzeichnis', 'bibliography': 'Literaturverzeichnis', 'glossary': 'Glossar', 'index': 'Register', 'acknowledgements': 'Danksagung', 'foreword': 'Vorwort'},
    'it': {'chapter': 'Capitolo', 'page': 'Pagina', 'contents': 'Indice', 'bibliography': 'Bibliografia', 'glossary': 'Glossario', 'index': 'Indice analitico', 'acknowledgements': 'Ringraziamenti', 'foreword': 'Prefazione'},
    'es': {'chapter': 'Cap\u00edtulo', 'page': 'P\u00e1gina', 'contents': '\u00cdndice', 'bibliography': 'Bibliograf\u00eda', 'glossary': 'Glosario', 'index': '\u00cdndice anal\u00edtico', 'acknowledgements': 'Agradecimientos', 'foreword': 'Pr\u00f3logo'},
    'nl': {'chapter': 'Hoofdstuk', 'page': 'Pagina', 'contents': 'Inhoudsopgave', 'bibliography': 'Bibliografie', 'glossary': 'Woordenlijst', 'index': 'Register', 'acknowledgements': 'Dankwoord', 'foreword': 'Voorwoord'},
    'ja': {'chapter': '\u7b2c{n}\u7ae0', 'page': '\u30da\u30fc\u30b8', 'contents': '\u76ee\u6b21', 'bibliography': '\u53c2\u8003\u6587\u732e', 'glossary': '\u7528\u8a9e\u96c6', 'index': '\u7d20\u5f15', 'acknowledgements': '\u8b1d\u8f9e', 'foreword': '\u5e8f\u6587'},
}

# Front-matter and back-matter copy, rendered in the manuscript's language.
FRONT_MATTER_TEXTS = {
    'en': {
        'published_by': "published by:",
        'first_published': "First published in {year} by {publisher}.",
        'rights_reserved': "\u00a9 {year} {author}. All rights reserved.",
        'rights_paragraph': "No part of this publication may be reproduced, distributed, or transmitted in any form or by any means, including photocopying, recording, or other electronic or mechanical methods, without the prior written permission of the publisher, except in the case of brief quotations embodied in critical reviews and certain other non-commercial uses permitted by copyright law.",
        'isbn_label': "ISBN: {isbn}",
        'ac_heading': "Discover more from this author",
        'ac_body': "Every book has a story behind the story. Visit the author's page at Author Hangout to find out more about the person who wrote the words you've just read. You'll find their complete catalogue of published works, background on how this book came to be written, and ways to get in touch directly. If you enjoyed this book, there may be bonus content waiting for you, including material that didn't make the final cut, maps, reading group discussion points, and recommendations for what to read next.",
        'ac_scan': "Scan the QR code below or visit authorhangout.com to explore.",
        'ac_qa': "Spotted something that doesn't look right? We'd love to hear from you. Scan the code below to reach us directly.",
    },
    'fr': {
        'published_by': "publi\u00e9 par\u00a0:",
        'first_published': "Premi\u00e8re publication en {year} par {publisher}.",
        'rights_reserved': "\u00a9 {year} {author}. Tous droits r\u00e9serv\u00e9s.",
        'rights_paragraph': "Aucune partie de cette publication ne peut \u00eatre reproduite, distribu\u00e9e ou transmise sous quelque forme ou par quelque moyen que ce soit, y compris la photocopie, l'enregistrement ou tout autre proc\u00e9d\u00e9 \u00e9lectronique ou m\u00e9canique, sans l'autorisation \u00e9crite pr\u00e9alable de l'\u00e9diteur, sauf dans le cas de br\u00e8ves citations incorpor\u00e9es dans des comptes rendus critiques et de certains autres usages non commerciaux permis par la loi sur le droit d'auteur.",
        'ac_heading': "D\u00e9couvrez d'autres livres de cet auteur",
        'ac_body': "Chaque livre a une histoire derri\u00e8re l'histoire. Rendez-vous sur la page Author Hangout de l'auteur pour en savoir plus sur la personne qui a \u00e9crit ces mots. Vous y trouverez son catalogue complet d'ouvrages publi\u00e9s, des informations sur la gen\u00e8se de ce livre et un moyen de le contacter directement. Si ce livre vous a plu, du contenu bonus vous y attend peut-\u00eatre\u00a0: des documents qui n'ont pas \u00e9t\u00e9 retenus dans la version finale, des cartes, des pistes de discussion pour les clubs de lecture et des recommandations de lecture.",
        'ac_scan': "Scannez le code QR ci-dessous ou rendez-vous sur authorhangout.com pour explorer.",
        'ac_qa': "Vous avez rep\u00e9r\u00e9 quelque chose qui ne semble pas correct\u00a0? Nous serions ravis de vous lire. Scannez le code ci-dessous pour nous joindre directement.",
    },
    'de': {
        'published_by': "herausgegeben von:",
        'first_published': "Erstver\u00f6ffentlicht {year} bei {publisher}.",
        'rights_reserved': "\u00a9 {year} {author}. Alle Rechte vorbehalten.",
        'rights_paragraph': "Kein Teil dieser Ver\u00f6ffentlichung darf in irgendeiner Form oder mit irgendeinem Mittel \u2013 einschlie\u00dflich Fotokopie, Aufzeichnung oder anderer elektronischer oder mechanischer Verfahren \u2013 ohne vorherige schriftliche Genehmigung des Verlags reproduziert, verbreitet oder \u00fcbertragen werden, ausgenommen kurze Zitate in kritischen Besprechungen und bestimmte andere, nach dem Urheberrecht zul\u00e4ssige nichtkommerzielle Nutzungen.",
        'ac_heading': "Mehr von diesem Autor entdecken",
        'ac_body': "Jedes Buch hat eine Geschichte hinter der Geschichte. Besuchen Sie die Author Hangout-Seite des Autors, um mehr \u00fcber die Person zu erfahren, die diese Zeilen geschrieben hat. Dort finden Sie den vollst\u00e4ndigen Katalog seiner ver\u00f6ffentlichten Werke, Hintergr\u00fcnde zur Entstehung dieses Buches und M\u00f6glichkeiten, direkt Kontakt aufzunehmen. Wenn Ihnen dieses Buch gefallen hat, warten dort vielleicht Bonusinhalte auf Sie \u2013 Material, das es nicht in die Endfassung geschafft hat, Karten, Diskussionsfragen f\u00fcr Lesekreise und Empfehlungen, was Sie als N\u00e4chstes lesen k\u00f6nnten.",
        'ac_scan': "Scannen Sie den QR-Code unten oder besuchen Sie authorhangout.com.",
        'ac_qa': "Ist Ihnen etwas aufgefallen, das nicht stimmt? Wir freuen uns auf Ihre Nachricht. Scannen Sie den Code unten, um uns direkt zu erreichen.",
    },
    'it': {
        'published_by': "pubblicato da:",
        'first_published': "Prima pubblicazione nel {year} per {publisher}.",
        'rights_reserved': "\u00a9 {year} {author}. Tutti i diritti riservati.",
        'rights_paragraph': "Nessuna parte di questa pubblicazione pu\u00f2 essere riprodotta, distribuita o trasmessa in qualsiasi forma o con qualsiasi mezzo, comprese la fotocopiatura, la registrazione o altri metodi elettronici o meccanici, senza la preventiva autorizzazione scritta dell'editore, salvo brevi citazioni inserite in recensioni critiche e altri usi non commerciali consentiti dalla legge sul diritto d'autore.",
        'ac_heading': "Scopri altri libri di questo autore",
        'ac_body': "Ogni libro ha una storia dietro la storia. Visita la pagina Author Hangout dell'autore per scoprire di pi\u00f9 sulla persona che ha scritto queste parole. Troverai il catalogo completo delle sue opere pubblicate, informazioni su come \u00e8 nato questo libro e i modi per contattarlo direttamente. Se questo libro ti \u00e8 piaciuto, potrebbero esserci contenuti bonus che ti aspettano, tra cui materiali esclusi dalla versione finale, mappe, spunti di discussione per i gruppi di lettura e consigli su cosa leggere dopo.",
        'ac_scan': "Scansiona il codice QR qui sotto o visita authorhangout.com per esplorare.",
        'ac_qa': "Hai notato qualcosa che non ti sembra corretto? Ci piacerebbe saperlo. Scansiona il codice qui sotto per contattarci direttamente.",
    },
    'es': {
        'published_by': "publicado por:",
        'first_published': "Primera publicaci\u00f3n en {year} por {publisher}.",
        'rights_reserved': "\u00a9 {year} {author}. Todos los derechos reservados.",
        'rights_paragraph': "Ninguna parte de esta publicaci\u00f3n puede reproducirse, distribuirse ni transmitirse de ninguna forma ni por ning\u00fan medio, incluidos la fotocopia, la grabaci\u00f3n u otros m\u00e9todos electr\u00f3nicos o mec\u00e1nicos, sin la autorizaci\u00f3n previa por escrito del editor, salvo en el caso de citas breves incluidas en rese\u00f1as cr\u00edticas y otros usos no comerciales permitidos por la ley de derechos de autor.",
        'ac_heading': "Descubre m\u00e1s de este autor",
        'ac_body': "Cada libro tiene una historia detr\u00e1s de la historia. Visita la p\u00e1gina de Author Hangout del autor para conocer m\u00e1s sobre la persona que escribi\u00f3 estas palabras. Encontrar\u00e1s su cat\u00e1logo completo de obras publicadas, informaci\u00f3n sobre c\u00f3mo surgi\u00f3 este libro y formas de ponerte en contacto directamente. Si este libro te ha gustado, puede que te esperen contenidos extra, como material que no lleg\u00f3 a la versi\u00f3n final, mapas, preguntas para clubes de lectura y recomendaciones de qu\u00e9 leer a continuaci\u00f3n.",
        'ac_scan': "Escanea el c\u00f3digo QR de abajo o visita authorhangout.com para explorar.",
        'ac_qa': "\u00bfHas detectado algo que no parece correcto? Nos encantar\u00eda saberlo. Escanea el c\u00f3digo de abajo para contactar con nosotros directamente.",
    },
    'nl': {
        'published_by': "uitgegeven door:",
        'first_published': "Eerste uitgave in {year} bij {publisher}.",
        'rights_reserved': "\u00a9 {year} {author}. Alle rechten voorbehouden.",
        'rights_paragraph': "Niets uit deze uitgave mag worden verveelvoudigd, verspreid of openbaar gemaakt, in welke vorm of op welke wijze dan ook, met inbegrip van fotokopie\u00ebn, opnamen of andere elektronische of mechanische methoden, zonder voorafgaande schriftelijke toestemming van de uitgever, met uitzondering van korte citaten in kritische besprekingen en bepaald ander niet-commercieel gebruik dat de auteursrechtwet toestaat.",
        'ac_heading': "Ontdek meer van deze auteur",
        'ac_body': "Elk boek heeft een verhaal achter het verhaal. Bezoek de Author Hangout-pagina van de auteur om meer te weten te komen over de persoon die deze woorden schreef. Je vindt er de volledige catalogus van gepubliceerde werken, achtergrond over hoe dit boek tot stand kwam en manieren om rechtstreeks contact op te nemen. Als je dit boek mooi vond, wachten er misschien bonusmaterialen op je, waaronder materiaal dat de definitieve versie niet haalde, kaarten, gespreksvragen voor leesclubs en leestips voor je volgende boek.",
        'ac_scan': "Scan de QR-code hieronder of ga naar authorhangout.com om te ontdekken.",
        'ac_qa': "Iets gezien dat niet klopt? We horen het graag. Scan de code hieronder om ons direct te bereiken.",
    },
    'ja': {
        'published_by': "\u767a\u884c\uff1a",
        'first_published': "{year}\u5e74\u3001{publisher}\u3088\u308a\u520a\u884c\u3002",
        'rights_reserved': "\u00a9 {year} {author}. \u7121\u65ad\u8907\u5199\u30fb\u8ee2\u8f09\u3092\u7981\u3058\u307e\u3059\u3002",
        'rights_paragraph': "\u672c\u66f8\u306e\u5168\u90e8\u307e\u305f\u306f\u4e00\u90e8\u3092\u3001\u767a\u884c\u5143\u306e\u66f8\u9762\u306b\u3088\u308b\u4e8b\u524d\u306e\u8a31\u8afe\u306a\u304f\u3001\u8907\u5199\u3001\u9332\u97f3\u3001\u305d\u306e\u4ed6\u306e\u96fb\u5b50\u7684\u307e\u305f\u306f\u6a5f\u68b0\u7684\u306a\u65b9\u6cd5\u3092\u542b\u3080\u3044\u304b\u306a\u308b\u5f62\u5f0f\u307e\u305f\u306f\u624b\u6bb5\u306b\u3088\u3063\u3066\u3082\u3001\u8907\u88fd\u3001\u914d\u5e03\u3001\u9001\u4fe1\u3059\u308b\u3053\u3068\u3092\u7981\u3058\u307e\u3059\u3002\u305f\u3060\u3057\u3001\u66f8\u8a55\u306b\u304a\u3051\u308b\u77ed\u3044\u5f15\u7528\u3001\u304a\u3088\u3073\u8457\u4f5c\u6a29\u6cd5\u4e0a\u8a8d\u3081\u3089\u308c\u308b\u975e\u55b6\u5229\u306e\u5229\u7528\u3092\u9664\u304d\u307e\u3059\u3002",
        'ac_heading': "\u3053\u306e\u8457\u8005\u306e\u4ed6\u306e\u4f5c\u54c1\u3092\u898b\u308b",
        'ac_body': "\u3059\u3079\u3066\u306e\u672c\u306b\u306f\u3001\u7269\u8a9e\u306e\u80cc\u5f8c\u306b\u3082\u3046\u4e00\u3064\u306e\u7269\u8a9e\u304c\u3042\u308a\u307e\u3059\u3002\u8457\u8005\u306eAuthor Hangout\u30da\u30fc\u30b8\u3067\u306f\u3001\u3053\u306e\u6587\u7ae0\u3092\u66f8\u3044\u305f\u4eba\u7269\u306b\u3064\u3044\u3066\u3055\u3089\u306b\u8a73\u3057\u304f\u77e5\u308b\u3053\u3068\u304c\u3067\u304d\u307e\u3059\u3002\u520a\u884c\u3055\u308c\u305f\u4f5c\u54c1\u306e\u5168\u76ee\u9332\u3001\u3053\u306e\u672c\u304c\u751f\u307e\u308c\u305f\u80cc\u666f\u3001\u305d\u3057\u3066\u76f4\u63a5\u9023\u7d61\u3092\u53d6\u308b\u65b9\u6cd5\u304c\u63b2\u8f09\u3055\u308c\u3066\u3044\u307e\u3059\u3002\u3053\u306e\u672c\u3092\u697d\u3057\u3093\u3067\u3044\u305f\u3060\u3051\u305f\u306a\u3089\u3001\u6700\u7d42\u7a3f\u306b\u306f\u53ce\u9332\u3055\u308c\u306a\u304b\u3063\u305f\u8cc7\u6599\u3001\u5730\u56f3\u3001\u8aad\u66f8\u4f1a\u306e\u305f\u3081\u306e\u30c7\u30a3\u30b9\u30ab\u30c3\u30b7\u30e7\u30f3\u30dd\u30a4\u30f3\u30c8\u3001\u6b21\u306b\u8aad\u3080\u3079\u304d\u672c\u306e\u7d39\u4ecb\u306a\u3069\u3001\u7279\u5178\u30b3\u30f3\u30c6\u30f3\u30c4\u304c\u7528\u610f\u3055\u308c\u3066\u3044\u308b\u5834\u5408\u304c\u3042\u308a\u307e\u3059\u3002",
        'ac_scan': "\u4e0b\u306eQR\u30b3\u30fc\u30c9\u3092\u8aad\u307f\u53d6\u308b\u304b\u3001authorhangout.com \u306b\u30a2\u30af\u30bb\u30b9\u3057\u3066\u304f\u3060\u3055\u3044\u3002",
        'ac_qa': "\u6c17\u306b\u306a\u308b\u7b87\u6240\u3092\u898b\u3064\u3051\u307e\u3057\u305f\u304b\uff1f\u305c\u3072\u304a\u77e5\u3089\u305b\u304f\u3060\u3055\u3044\u3002\u4e0b\u306e\u30b3\u30fc\u30c9\u3092\u8aad\u307f\u53d6\u308b\u3068\u3001\u76f4\u63a5\u3054\u9023\u7d61\u3044\u305f\u3060\u3051\u307e\u3059\u3002",
    },
}


def get_front_text(lang, key, **kw):
    """Return localised front/back-matter copy, filling {placeholders}."""
    base = _lang_base(lang)
    texts = FRONT_MATTER_TEXTS.get(base, FRONT_MATTER_TEXTS['en'])
    text = texts.get(key, FRONT_MATTER_TEXTS['en'].get(key, key))
    if kw:
        try:
            text = text.format(**kw)
        except (KeyError, IndexError, ValueError):
            pass
    return text


def is_japanese(lang):
    return lang is not None and lang.startswith('ja')

def _lang_base(lang):
    if not lang:
        return 'en'
    return lang.split('_')[0]

def get_quote_style(lang='en_GB'):
    return QUOTE_STYLES.get(_lang_base(lang), QUOTE_STYLES['en'])

def get_label(lang, key, n=None):
    base = _lang_base(lang)
    labels = LABELS.get(base, LABELS['en'])
    label = labels.get(key, LABELS['en'].get(key, key))
    if n is not None and '{n}' in label:
        label = label.replace('{n}', str(n))
    return label

def convert_quotation_marks(text, lang='en_GB'):
    """Convert straight double quotes to language-specific typographic marks.
    Existing curly quotes, guillemets, etc. are left untouched."""
    style = get_quote_style(lang)
    result = []
    in_double = False
    for ch in text:
        if ch == '"':
            if not in_double:
                result.append(style['open'])
                in_double = True
            else:
                result.append(style['close'])
                in_double = False
        else:
            result.append(ch)
    return ''.join(result)

def set_language_fonts(lang='en_GB'):
    """Switch registered fonts to CJK-compatible versions for CJK languages."""
    if is_japanese(lang) or _lang_base(lang) in ('zh', 'ko'):
        reg = _find_cjk_font(bold=False)
        bold = _find_cjk_font(bold=True)
        if reg:
            # Re-register ALL font families to CJK so every template font
            # (Gar, Sans, Mono) can render CJK characters.
            for family, normal, b, italic, bi in [
                ('Gar', 'Gar', 'GarB', 'GarI', 'GarBI'),
                ('Sans', 'Sans', 'SansB', 'SansI', 'SansBI'),
                ('Mono', 'Mono', 'MonoB', 'MonoI', 'MonoBI'),
            ]:
                pdfmetrics.registerFont(TTFont(normal, reg, subfontIndex=0))
                pdfmetrics.registerFont(TTFont(italic, reg, subfontIndex=0))
                if bold:
                    pdfmetrics.registerFont(TTFont(b, bold, subfontIndex=0))
                    pdfmetrics.registerFont(TTFont(bi, bold, subfontIndex=0))
                else:
                    pdfmetrics.registerFont(TTFont(b, reg, subfontIndex=0))
                    pdfmetrics.registerFont(TTFont(bi, reg, subfontIndex=0))
                pdfmetrics.registerFontFamily(family, normal=normal, bold=b,
                                              italic=italic, boldItalic=bi)
        else:
            print('WARNING: CJK fonts not found')
    else:
        pdfmetrics.registerFont(TTFont('Gar', f'{FD}/FreeSerif.ttf'))
        pdfmetrics.registerFont(TTFont('GarB', f'{FD}/FreeSerifBold.ttf'))
        pdfmetrics.registerFont(TTFont('GarI', f'{FD}/FreeSerifItalic.ttf'))
        pdfmetrics.registerFont(TTFont('GarBI', f'{FD}/FreeSerifBoldItalic.ttf'))
        pdfmetrics.registerFontFamily('Gar', normal='Gar', bold='GarB',
                                      italic='GarI', boldItalic='GarBI')


BODY_SZ = 12
BODY_LD = 18
PROF_NAME_SZ = 12.5
PROF_TAG_SZ  = 9.5
CH_TITLE_SZ  = 22
CH_SUB_SZ    = 13
HDR_SZ = 8
FTR_SZ = 9
# Text alignment and hyphenation (LP-FEAT-007)
TEXT_ALIGNMENT = 'justified'
HYPHEN_LANGUAGE = 'en_GB'
HYPHENATE = True
SOFT_HYPHEN = '\u00AD'

_hyphenator_cache = {}

def get_hyphenator(lang='en_GB'):
    if lang not in _hyphenator_cache:
        try:
            _hyphenator_cache[lang] = pyphen.Pyphen(lang=lang)
        except Exception:
            _hyphenator_cache[lang] = None
    return _hyphenator_cache[lang]

def add_soft_hyphens(text, lang='en_GB'):
    if not HYPHENATE or is_japanese(lang):
        return text
    hyphenator = get_hyphenator(lang)
    if not hyphenator:
        return text
    words = text.split()
    result = []
    for word in words:
        clean = re.sub(r'[^a-zA-Z]', '', word)
        if len(clean) <= 5:
            result.append(word)
            continue
        hyphenated = hyphenator.inserted(word, hyphen=SOFT_HYPHEN)
        result.append(hyphenated)
    return ' '.join(result)


# âââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââ
# PARAGRAPH JOINER â key fix for hard-wrapped markdown
# âââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââ

def join_paragraphs(lines):
    """Join hard-wrapped markdown lines into proper paragraphs.
    Paragraphs are separated by blank lines. Special lines (headings,
    separators, ornaments) are kept separate."""
    paragraphs = []
    current = []
    
    for line in lines:
        stripped = line.strip()
        
        # Blank line = paragraph break
        if not stripped:
            if current:
                paragraphs.append(' '.join(current))
                current = []
            continue
        
        # Image references â always their own block
        if IMAGE_PATTERN.match(stripped):
            if current:
                paragraphs.append(' '.join(current))
                current = []
            paragraphs.append(stripped)
            continue
        
        # Special markers â always their own block
        if stripped in ('â¢ â¢ â¢', 'â¦') or stripped.startswith('--- '):
            if current:
                paragraphs.append(' '.join(current))
                current = []
            paragraphs.append(stripped)
            continue
        
        # Markdown table rows - keep each row as its own block so the
        # parser can group them into a table later.
        if len(stripped) >= 3 and stripped.startswith('|') and stripped.endswith('|'):
            if current:
                paragraphs.append(' '.join(current))
                current = []
            paragraphs.append(stripped)
            continue

        # Headings
        if stripped.startswith('#'):
            if current:
                paragraphs.append(' '.join(current))
                current = []
            paragraphs.append(stripped)
            continue
        
        # Bold name lines (profile names like **William Crabtree**)
        if (stripped.startswith('**') and stripped.endswith('**') 
            and len(stripped) < 80 and '\n' not in stripped
            and not stripped.startswith('**FROM')):
            if current:
                paragraphs.append(' '.join(current))
                current = []
            paragraphs.append(stripped)
            continue
        
        # Tagline lines (italic dates like *1610--1644 Â· Broughton Â· Astronomer*)
        if (stripped.startswith('*') and stripped.endswith('*') 
            and not stripped.startswith('**')
            and 'Â·' in stripped and len(stripped) < 100):
            if current:
                paragraphs.append(' '.join(current))
                current = []
            paragraphs.append(stripped)
            continue
        
        # Ingredient / bullet lines - keep every item on its own line so a
        # recipe list doesn't merge into one run-on paragraph.
        if stripped.startswith('- ') or stripped.startswith('* ') or stripped.startswith('\u2022 '):
            if current:
                paragraphs.append(' '.join(current))
                current = []
            paragraphs.append(stripped)
            continue

        # Bold label lines (**Cut:** Beef cheek) - keep separate so a recipe's
        # metadata block doesn't collapse into one paragraph.
        if re.match(r'^\*\*[^*]{1,32}:\*\*', stripped):
            if current:
                paragraphs.append(' '.join(current))
                current = []
            paragraphs.append(stripped)
            continue

        # Normal text â accumulate
        current.append(stripped)
    
    if current:
        paragraphs.append(' '.join(current))

    return paragraphs


def is_table_line(line):
    """A markdown table row starts and ends with a pipe."""
    stripped = line.strip()
    return len(stripped) >= 3 and stripped.startswith('|') and stripped.endswith('|')


def is_table_separator(line):
    """The separator row contains only pipes, dashes, spaces and colons."""
    stripped = line.strip()
    if not stripped.startswith('|'):
        return False
    inner = stripped.strip('|')
    return '-' in inner and bool(re.match(r'^[\s\-:|]+$', inner))


def parse_table_row(line):
    """Split a table row into cell strings."""
    stripped = line.strip()
    if stripped.startswith('|'):
        stripped = stripped[1:]
    if stripped.endswith('|'):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split('|')]


def parse_table_lines(table_lines):
    """Parse collected table lines into (headers, rows). Skips the
    separator row and pads short rows to a uniform column count."""
    headers = []
    rows = []
    found_separator = False
    for line in table_lines:
        if is_table_separator(line):
            found_separator = True
            continue
        cells = parse_table_row(line)
        if not found_separator and not headers:
            headers = cells
        else:
            rows.append(cells)
    if not headers:
        return None
    num_cols = len(headers)
    for row in rows:
        num_cols = max(num_cols, len(row))
    while len(headers) < num_cols:
        headers.append('')
    for row in rows:
        while len(row) < num_cols:
            row.append('')
    return headers, rows


# âââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââ
# MANUSCRIPT PARSER
# âââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââ

def validate_gutter(page_count, margin_inside_inch=1.0):
    """Check the inside margin against KDP's requirement for this page count.

    KDP's table is the inside (spine-side) margin itself, so the margin the book
    was actually set with is compared directly against it.
    Returns (is_valid, required_inches, actual_inches, message)."""
    if page_count <= 150:
        required = 0.375
    elif page_count <= 300:
        required = 0.5
    elif page_count <= 500:
        required = 0.625
    elif page_count <= 700:
        required = 0.75
    else:
        required = 0.875
    actual_margin = margin_inside_inch
    if actual_margin + 1e-6 < required:
        return (False, required, actual_margin,
                f'Inside margin {actual_margin:.3f}" is below KDP\'s {required:.3f}" minimum for {page_count} pages')
    return (True, required, actual_margin, 'OK')


def parse_manuscript(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        raw_lines = f.read().split('\n')
    
    blocks = []
    
    # ââ Locate key sections by line number ââ
    # Title page: lines 1-16 (before first â¦)
    blocks.append({'type': 'title_page'})
    
    # Copyright: between second "FROM THESE STREETS" and next â¦
    cp_lines = []
    found_second_title = False
    for j, line in enumerate(raw_lines):
        if j > 15 and '**FROM THESE STREETS**' in line and not found_second_title:
            found_second_title = True
            continue
        if found_second_title:
            if line.strip() == 'â¦':
                break
            cp_lines.append(line)
    blocks.append({'type': 'copyright_page', 'lines': cp_lines})
    
    # Dedication
    blocks.append({'type': 'dedication_page'})
    
    # Note on Inclusion
    note_lines = []
    in_note = False
    for j, line in enumerate(raw_lines):
        if line.strip() == '**A Note on Inclusion**':
            in_note = True
            continue
        if in_note:
            if is_toc_placeholder_line(line):
                break
            note_lines.append(line)
    note_paras = join_paragraphs(note_lines)
    blocks.append({'type': 'note_on_inclusion', 'paras': [p for p in note_paras if p.strip()]})
    
    # TOC placeholder
    blocks.append({'type': 'toc'})
    
    # ââ Find Introduction ââ
    intro_start = None
    for j, line in enumerate(raw_lines):
        if line.strip() == '# Introduction':
            intro_start = j
            break
    
    if intro_start is None:
        return blocks
    
    # Collect everything from Introduction to end, then parse
    # into chapters, profiles, afterword
    content_lines = raw_lines[intro_start:]
    
    # First join into paragraphs
    paras = join_paragraphs(content_lines)
    
    # Now parse the paragraph stream
    i = 0
    while i < len(paras):
        p = paras[i].strip()
        
        # Chapter heading: # or ##
        if p.startswith('# ') or p.startswith('## '):
            title = p.lstrip('#').strip()
            if title in ('Supplementary Material', 'Further Reading'):
                i += 1
                continue
            
            is_afterword = 'Afterword' in title
            subtitle = ''
            intro = []
            i += 1
            
            # Look for subtitle (italic line with no bold)
            if i < len(paras):
                candidate = paras[i].strip()
                if (candidate.startswith('*') and candidate.endswith('*')
                    and not candidate.startswith('**')):
                    subtitle = candidate.strip('*').strip('\\')
                    i += 1
            
            # Collect intro/body paragraphs
            # For Afterword, collect everything until end markers
            while i < len(paras):
                pp = paras[i].strip()
                if pp.startswith('--- ') or pp == 'â¦':
                    break
                if not is_afterword:
                    # Normal chapter: stop at first profile marker
                    if (pp == 'â¢ â¢ â¢'
                        or (pp.startswith('**') and pp.endswith('**') and len(pp) < 80
                            and '(' not in pp)):
                        break
                    if pp.startswith('*') and pp.endswith('*') and 'Â·' in pp:
                        break
                else:
                    # Afterword: skip separators but include everything else
                    if pp == 'â¢ â¢ â¢':
                        i += 1
                        continue
                    if pp.startswith('## ') or pp.startswith('# '):
                        break
                if pp.startswith('### '):
                    pp = pp[4:].strip()
                intro.append(pp)
                i += 1
            
            blocks.append({
                'type': 'chapter' if not is_afterword else 'afterword',
                'title': title, 'subtitle': subtitle, 'intro': intro,
                'source_level': 1 if p.startswith('# ') else 2,
            })
            continue
        
        # Bold section header (chapter-level for later sections)
        if (p.startswith('**The ') and p.endswith('**') and len(p) < 80):
            title = p.strip('*')
            subtitle = ''
            intro = []
            i += 1
            
            if i < len(paras):
                candidate = paras[i].strip()
                if (candidate.startswith('*') and candidate.endswith('*')
                    and not candidate.startswith('**') and 'Â·' not in candidate):
                    subtitle = candidate.strip('*').strip('\\')
                    i += 1
            
            while i < len(paras):
                pp = paras[i].strip()
                if (pp == 'â¢ â¢ â¢' or pp.startswith('--- ') or pp == 'â¦'
                    or (pp.startswith('**') and pp.endswith('**') and len(pp) < 80)):
                    break
                if pp.startswith('*') and pp.endswith('*') and 'Â·' in pp:
                    break
                intro.append(pp)
                i += 1
            
            blocks.append({
                'type': 'chapter', 'source_level': 0,
                'title': title, 'subtitle': subtitle, 'intro': intro,
            })
            continue
        
        # Profile separator
        if p == 'â¢ â¢ â¢':
            i += 1
            continue
        
        # Profile name â but NOT inline bold names in Afterword body,
        # and NOT the back page URL or other non-profile bold text
        if (p.startswith('**') and p.endswith('**') and len(p) < 80
            and not p.startswith('**FROM') and not p.startswith('**A Note')
            and not is_toc_placeholder_line(p)
            and not p.startswith('**www.')
            and '(' not in p):  # Afterword inline profiles have (dates) after
            name = p.strip('*')
            tagline = ''
            body = []
            i += 1
            
            # Tagline
            if i < len(paras):
                candidate = paras[i].strip()
                if (candidate.startswith('*') and candidate.endswith('*')
                    and not candidate.startswith('**') and 'Â·' in candidate):
                    tagline = candidate.strip('*').strip('\\')
                    i += 1
            
            # Body paragraphs
            while i < len(paras):
                pp = paras[i].strip()
                if (pp == 'â¢ â¢ â¢' or pp.startswith('--- ') or pp == 'â¦'
                    or (pp.startswith('**') and pp.endswith('**') and len(pp) < 80)
                    or pp.startswith('# ') or pp.startswith('## ')):
                    break
                body.append(pp)
                i += 1
            
            blocks.append({
                'type': 'profile',
                'name': name,
                'tagline': tagline,
                'body': body,
            })
            continue
        
        # End markers â skip
        if p.startswith('--- ') or p == 'â¦':
            i += 1
            continue
        
        # Stray text (e.g. appendix placeholders, back page)
        i += 1
    
    return blocks


# Localised "Table of Contents" titles, keyed by language code.
# Used for the generated TOC heading and to recognise manuscript TOC
# placeholders (bold or markdown) so they are not rendered as body text.
TOC_TITLES = {
    'en_GB': 'Table of Contents',
    'en_US': 'Table of Contents',
    'en': 'Table of Contents',
    'fr': 'Table des matières',
    'de': 'Inhaltsverzeichnis',
    'es': 'Índice',
    'it': 'Indice',
    'pt': 'Índice',
    'pt_BR': 'Sumário',
    'nl': 'Inhoudsopgave',
    'sv': 'Innehållsförteckning',
    'da': 'Indholdsfortegnelse',
    'nb': 'Innholdsfortegnelse',
    'nn': 'Innhaldsfortegnelse',
    'fi': 'Sisällysluettelo',
    'pl': 'Spis treści',
    'cs': 'Obsah',
    'sk': 'Obsah',
    'hu': 'Tartalomjegyzék',
    'ro': 'Cuprins',
    'ru': 'Содержание',
    'uk': 'Зміст',
    'el': 'Περιεχόμενα',
    'tr': 'İçindekiler',
    'ar': 'فهرس المحتويات',
    'he': 'תוכן עניינים',
    'ja': '目次',
    'zh': '目录',
    'zh_CN': '目录',
    'zh_TW': '目錄',
    'ko': '차례',
}

_TOC_PLACEHOLDER_TEXTS = set(TOC_TITLES.values()) | {'Contents'}


def get_toc_title(lang='en_GB'):
    """Return the localised 'Table of Contents' heading for a language code."""
    if not lang:
        return TOC_TITLES['en_GB']
    if lang in TOC_TITLES:
        return TOC_TITLES[lang]
    base = lang.split('_')[0]
    if base in TOC_TITLES:
        return TOC_TITLES[base]
    if base.startswith('en'):
        return TOC_TITLES['en_GB']
    return TOC_TITLES['en_GB']


def is_toc_placeholder_line(text):
    """True if a manuscript line is a TOC heading placeholder (markdown or bold)."""
    t = text.strip().lstrip('#').strip().strip('*').strip()
    return t in _TOC_PLACEHOLDER_TEXTS


def parse_manuscript_generic(filepath, use_subtitles=True, blockquote_pullquotes=False):
    """Generic parser for novels, non-fiction, and any standard markdown manuscript.
    Handles: # Part, # Chapter, ## Subtitle, body text, scene breaks (*** ---),
    and back matter (Author's Note, Acknowledgements, About, etc.).

    use_subtitles=False keeps a ## line that follows a # heading as a
    subheading instead of swallowing it as the chapter's subtitle (cookbook
    sections are followed by a recipe title, not a subtitle)."""
    with open(filepath, 'r', encoding='utf-8') as f:
        raw_lines, _marked = extract_marked_blocks(
            f.read().split('\n'), blockquotes=blockquote_pullquotes)
    
    paras = join_paragraphs(raw_lines)
    blocks = []
    i = 0
    PLACEHOLDER_RE = re.compile(r'^\[Paste .* text here\]$')
    
    while i < len(paras):
        p = paras[i].strip()
        if not p:
            i += 1
            continue
        
        # # Heading (Part, Chapter, Prologue, Epilogue, back matter)
        if p.startswith('# '):
            title = p[2:].strip()
            subtitle = ''
            body = []
            i += 1
            
            # Check for ## subtitle (templates can opt out)
            if use_subtitles and i < len(paras) and paras[i].strip().startswith('## '):
                subtitle = paras[i].strip()[3:].strip()
                i += 1
            
            # Collect body until next # heading
            while i < len(paras):
                pp = paras[i].strip()
                if pp.startswith('# '):
                    break
                if pp.startswith('## '):
                    body.append({'type': 'subheading', 'text': pp[3:].strip(), 'level': 1})
                    i += 1
                    continue
                if pp.startswith('### '):
                    body.append({'type': 'subheading', 'text': pp[4:].strip(), 'level': 2})
                    i += 1
                    continue
                if pp in ('***', '* * *') or (len(pp) >= 3 and all(c == '-' for c in pp)):
                    body.append({'type': 'scene_break'})
                    i += 1
                    continue
                if is_table_line(pp):
                    table_lines = []
                    while i < len(paras) and is_table_line(paras[i].strip()):
                        table_lines.append(paras[i].strip())
                        i += 1
                    parsed = parse_table_lines(table_lines)
                    if parsed:
                        theaders, trows = parsed
                        body.append({'type': 'table', 'headers': theaders, 'rows': trows})
                    continue
                if IMAGE_PATTERN.match(pp):
                    body.append({'type': 'image', 'text': pp})
                    i += 1
                    continue
                body.append({'type': 'para', 'text': pp})
                i += 1
            
            # Skip ghost sections from BookBuilder frameworks - chapters whose
            # body is only placeholder text ("[Paste ... text here]"), or known
            # framework section names (Supplementary Material, Further Reading)
            # with no real content.
            body_paras = [b for b in body if b.get('type') == 'para']
            if body_paras and all(PLACEHOLDER_RE.match(b['text'].strip()) for b in body_paras):
                continue
            if not body and title in ('Supplementary Material', 'Further Reading'):
                continue
            
            # Rule 1: Remove trailing scene breaks — redundant before a chapter break.
            while body and body[-1].get('type') == 'scene_break':
                body.pop()
            
            # Part headings typically have no body (just a title page)
            is_part = (title.lower().startswith('part ') and len(body) == 0)
            
            blocks.append({
                'type': 'part' if is_part else 'chapter', 'source_level': 1,
                'title': title, 'subtitle': subtitle, 'body': body,
            })
            continue
        
        # ## Heading without parent #
        if p.startswith('## '):
            title = p[3:].strip()
            body = []
            i += 1
            while i < len(paras):
                pp = paras[i].strip()
                if pp.startswith('# ') or pp.startswith('## '):
                    break
                if pp.startswith('### '):
                    body.append({'type': 'subheading', 'text': pp[4:].strip(), 'level': 2})
                    i += 1
                    continue
                if pp in ('***', '* * *') or (len(pp) >= 3 and all(c == '-' for c in pp)):
                    body.append({'type': 'scene_break'})
                    i += 1
                    continue
                if is_table_line(pp):
                    table_lines = []
                    while i < len(paras) and is_table_line(paras[i].strip()):
                        table_lines.append(paras[i].strip())
                        i += 1
                    parsed = parse_table_lines(table_lines)
                    if parsed:
                        theaders, trows = parsed
                        body.append({'type': 'table', 'headers': theaders, 'rows': trows})
                    continue
                if IMAGE_PATTERN.match(pp):
                    body.append({'type': 'image', 'text': pp})
                    i += 1
                    continue
                body.append({'type': 'para', 'text': pp})
                i += 1
            while body and body[-1].get('type') == 'scene_break':
                body.pop()
            blocks.append({'type': 'chapter', 'title': title, 'source_level': 2,
                'subtitle': '', 'body': body})
            continue
        
        i += 1
    
    return apply_marked_blocks(blocks, _marked)


# âââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââ
# GENERIC BOOK BUILDER â works with any manuscript structure
# âââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââ

class GenericBookBuilder:
    """Builds print-ready PDFs from any markdown manuscript.
    Uses parse_manuscript_generic for structure detection."""
    
    def __init__(self, md_path, output_path, title='Untitled', author='Unknown',
                 subtitle='', publisher='D&H Publishing International',
                 publisher_url='www.dandhpublishing.com',
                 chapter_end_ornament='fleuron',
                 language='en_GB',
                 template='narrative',
                 interior_overrides=None,
                 isbn=''):
        self.md_path = md_path
        self.output_path = output_path
        self.title = title
        self.subtitle = subtitle
        self.author = author
        self.publisher = publisher
        self.publisher_url = publisher_url
        self.chapter_end_ornament = chapter_end_ornament
        self.language = language
        self.template = template
        self.isbn = (isbn or '').strip()
        self.chapter_start = 'recto'
        self.page_offset = 0
        self.toc_entries = []
        self.toc_pages = set()
        self.verso_counter = 0
        # Copy the template so per-book interior overrides never mutate the
        # shared registry (the service is long-running and serves many books).
        self.tpl = dict(TEMPLATES.get(template, TEMPLATES['narrative']))
        if interior_overrides:
            for _key, _val in interior_overrides.items():
                if _val is None or _val == '':
                    continue
                self.tpl[_key] = _val
        self.toc_title = get_toc_title(language)
        # Cookbook-style templates treat ## as recipe titles, not subtitles.
        self.blocks = parse_manuscript_generic(
            md_path, use_subtitles=self.tpl.get('chapter_subtitles', True),
            blockquote_pullquotes=bool(self.tpl.get('pull_quote_from_blockquote', False)))
        for _blk in self.blocks:
            if 'body' in _blk:
                for _item in _blk['body']:
                    if _item.get('type') == 'para':
                        _item['text'] = convert_quotation_marks(_item['text'], language)
                    elif _item.get('type') == 'pull_quote':
                        _item['text'] = convert_quotation_marks(_item.get('text', ''), language)
                        if _item.get('attribution'):
                            _item['attribution'] = convert_quotation_marks(_item['attribution'], language)
                    elif _item.get('type') == 'callout':
                        _item['lines'] = [convert_quotation_marks(_l, language)
                                          for _l in _item.get('lines', [])]
            elif _blk.get('type') == 'para':
                _blk['text'] = convert_quotation_marks(_blk['text'], language)
        self.image_base_dir = os.path.dirname(os.path.abspath(md_path))
    
    def _render(self, path, toc_entries=None):
        r = BookRenderer(path)
        r.page_num = int(getattr(self, 'page_offset', 0) or 0)
        r.template_name = self.template
        r.image_base_dir = self.image_base_dir
        r.header_text = self.title
        r.chapter_end_ornament = self.chapter_end_ornament
        r.toc_title = self.toc_title
        r.tpl = self.tpl
        r.author_name = self.author
        r.current_chapter_title = ''
        r.chapter_count = 0
        r.chapter_start = getattr(self, 'chapter_start', 'recto')
        
        # ââ Front matter (generic, driven by title/author) ââ
        # Title page
        r._new_page(suppress=True)
        y = PAGE_H - 2.2 * inch
        
        # Auto-size title to fit within page margins
        # Start at 42pt, reduce until it fits (single or multi-line)
        tw = r._tw()
        title_sz = 42
        title_lines = [self.title]
        
        title_font = cjk_aware_font(self.title, 'GarB')
        while title_sz >= 18:
            r.c.setFont(title_font, title_sz)
            single_w = r.c.stringWidth(self.title, title_font, title_sz)
            
            if single_w <= tw:
                # Fits on one line
                title_lines = [self.title]
                break
            
            # Try splitting into two lines
            words = self.title.split()
            best_split = None
            best_max_w = single_w
            for split_at in range(1, len(words)):
                line1 = ' '.join(words[:split_at])
                line2 = ' '.join(words[split_at:])
                w1 = r.c.stringWidth(line1, title_font, title_sz)
                w2 = r.c.stringWidth(line2, title_font, title_sz)
                max_w = max(w1, w2)
                if max_w < best_max_w:
                    best_max_w = max_w
                    best_split = (line1, line2)
            
            if best_split and best_max_w <= tw:
                title_lines = [best_split[0], best_split[1]]
                break
            
            title_sz -= 2
        
        # Render title lines
        for tl in title_lines:
            r._ctxt(y, tl, cjk_aware_font(tl, 'GarB'), title_sz, C_BODY)
            y -= title_sz + 8
        
        y -= 8
        
        # Subtitle (if provided)
        if self.subtitle:
            # Auto-size subtitle too
            sub_sz = 16
            while sub_sz >= 10:
                if r.c.stringWidth(self.subtitle, 'GarI', sub_sz) <= tw:
                    break
                sub_sz -= 1
            r._ctxt(y, self.subtitle, 'GarI', sub_sz, C_BROWN)
            y -= sub_sz + 14
        
        r._divider(y, 'star'); y -= 35
        r._ctxt(y, self.author, 'GarI', 14, C_DARK); y -= 35
        r._divider(y, 'star'); y -= 50
        r._ctxt(y, get_front_text(self.language, 'published_by'), 'Gar', 9, C_DARK); y -= 18
        r._ctxt(y, self.publisher, 'Gar', 11, C_BODY); y -= 35
        r._ornament(y)
        r._finish_page()
        
        # Blank verso
        r._new_page(suppress=True)
        r._finish_page()
        
        # Copyright page
        r._new_page(suppress=True)
        cx = PAGE_W / 2

        def _pc(py, ptext, pfont, psz, pcolor):
            pf = cjk_aware_font(ptext, pfont)
            r.c.setFont(pf, psz)
            r.c.setFillColor(pcolor)
            r.c.drawCentredString(cx, py, ptext)

        y = PAGE_H - 2.3 * inch
        r._ornament(y)
        y -= 34
        for wl in r._wrap(self.title, 'GarB', 13.5, r._tw()):
            _pc(y, wl, 'GarB', 13.5, C_BODY)
            y -= 18
        y -= 2
        for wl in r._wrap(self.author, 'GarI', 10.5, r._tw()):
            _pc(y, wl, 'GarI', 10.5, C_BROWN)
            y -= 14
        y -= 16
        r.c.setStrokeColor(C_BROWN)
        r.c.setLineWidth(0.4)
        r.c.line(cx - 26, y, cx + 26, y)
        y -= 24
        for line in [
            get_front_text(self.language, 'first_published', year=2026, publisher=self.publisher),
            get_front_text(self.language, 'rights_reserved', year=2026, author=self.author),
            '',
            get_front_text(self.language, 'rights_paragraph'),
        ]:
            if not line:
                y -= 10
                continue
            for wl in r._wrap(line, 'Gar', 8.8, r._tw()):
                if y < MARGIN_BOTTOM + 60:
                    break
                _pc(y, wl, 'Gar', 8.8, C_MID)
                y -= 12.5
            y -= 7
        if self.isbn and y > MARGIN_BOTTOM + 46:
            _pc(y, get_front_text(self.language, 'isbn_label', isbn=self.isbn), 'Gar', 8.8, C_MID)
            y -= 12.5
        r.c.setStrokeColor(C_BROWN)
        r.c.setLineWidth(0.4)
        r.c.line(cx - 18, MARGIN_BOTTOM + 36, cx + 18, MARGIN_BOTTOM + 36)
        _pc(MARGIN_BOTTOM + 22, self.publisher_url, 'GarI', 8.5, C_BROWN)
        r._finish_page()
        
        # TOC placeholder or real TOC
        if toc_entries:
            r.render_toc(toc_entries)
        else:
            r._ensure_recto()
            r._ctxt(PAGE_H - MARGIN_TOP - 30, r.toc_title,
                    cjk_aware_font(r.toc_title, 'GarB'), 22, C_BODY)
            r._finish_page()
            r._new_page(suppress=True)
            r._finish_page()
        
        # ââ Body content ââ
        for i, blk in enumerate(self.blocks):
            t = blk['type']
            
            if t == 'part':
                # Part title page â centred, recto, no body text
                r._start_chapter_page()
                r.is_front_matter = False
                r._heading_source_level = blk.get('source_level', 1)
                r._start_heading(r._heading_tag(blk['title']), blk['title'], blk['title'], 0)
                y = PAGE_H / 2 + 30
                y = r._ctxt_wrapped(y, blk['title'].upper(), 'GarB', 24, C_BODY)
                if blk.get('subtitle'):
                    y -= 28; y = r._ctxt_wrapped(y, blk['subtitle'], 'GarI', 14, C_BROWN)
                r._end_heading(); r._finish_page()
            
            elif t == 'chapter':
                # Build TOC entry with subtitle if available
                toc_title = blk['title']
                if blk.get('subtitle'):
                    toc_title = f"{blk['title']}: {blk['subtitle']}"
                # The page number is recorded when the heading is drawn, after
                # any blank verso has been inserted.
                r._toc_label = toc_title; r._heading_source_level = blk.get('source_level', 1)
                r._toc_level = 1 if any(b['type'] == 'part' for b in self.blocks[:i]) else 0
                r.render_chapter_opener(blk['title'], blk.get('subtitle', ''))
                
                # Render body content
                for item in blk.get('body', []):
                    if item['type'] == 'para':
                        r._draw_content(item['text'])
                    elif item['type'] == 'pull_quote':
                        r.render_pull_quote(item.get('text', ''), item.get('attribution'))
                    elif item['type'] == 'callout':
                        r.render_callout(item.get('kind', 'callout'), item.get('heading', ''),
                                         item.get('lines', []))
                    elif item['type'] == 'subheading':
                        # Sub-heading styling comes from the active template.
                        r.render_subheading(item['text'], item.get('level', 1))
                    elif item['type'] == 'scene_break':
                        _sb = r.scene_break_style_name()
                        # A template can suppress scene breaks entirely (cookbook).
                        if _sb == 'none':
                            continue
                        # Rules 3 & 4: Skip scene break if at top of page
                        # (nothing drawn yet on this page, or after a page break).
                        top_y = PAGE_H - MARGIN_TOP - 10
                        if r.current_y >= top_y - 5:
                            continue
                        # Rule 3: Skip if not enough space for break + 2 lines after
                        _ss = r._page_scale()
                        if r.current_y - 64 * _ss < MARGIN_BOTTOM:
                            continue
                        r._check_page(40 * _ss)
                        if r.current_y >= top_y - 5:
                            continue
                        if r.current_y - 64 * _ss < MARGIN_BOTTOM:
                            continue
                        r.current_y -= 14 * _ss
                        cx = r._lm() + r._tw() / 2
                        r.render_scene_break(_sb)
                    elif item['type'] == 'image':
                        r._draw_content(item['text'])
                    elif item['type'] == 'table':
                        r.render_table(item['headers'], item['rows'])
                
                # Chapter end divider if next block is a part or it's the last
                if i + 1 < len(self.blocks):
                    nt = self.blocks[i + 1]['type']
                    if nt == 'part':
                        r.render_chapter_end()
                if i == len(self.blocks) - 1:
                    r.render_chapter_end()
        
        # ââ Back page ââ
        r._ensure_recto()
        y = PAGE_H / 2 + 20
        r._ctxt(y, self.publisher_url, 'GarB', 13, C_BODY); y -= 22
        r._ctxt(y, self.title, 'GarI', 11, C_DARK); y -= 30
        r._divider(y, 'star'); y -= 25
        r._ctxt(y, self.publisher, 'Gar', 10, C_DARK); y -= 18
        _rights = get_front_text(self.language, 'rights_reserved', year=2026, author=self.author)
        r.c.setFont(cjk_aware_font(_rights, 'Gar'), 8.5)
        r.c.setFillColor(C_GREY)
        r.c.drawCentredString(r._lm() + r._tw() / 2, y, _rights)
        r._finish_page()
        
        r.c.save(); self._last_pdf_headings = list(getattr(r, 'pdf_headings', []))
        self._last_image_log = r.image_log; self.toc_pages = set(r._toc_pages); self.toc_entries = r.toc_entries
        return r.toc_entries
    
    def build(self):
        print(f"Building: {self.title} by {self.author}")
        # Lay out the whole book, collect the real page numbers, write the
        # contents, then lay out again until no page number changes (the
        # contents may itself run to an extra page and move everything after).
        toc = None
        entries = []
        settled = False
        for attempt in range(1, 6):
            tmp = self.output_path.replace('.pdf', f'_p{attempt}.pdf')
            if toc is None:
                print(f"Pass {attempt}: Collecting page numbers...")
            else:
                print(f"Pass {attempt}: Rendering with contents...")
            entries = self._render(tmp, toc)
            print(f"  {len(entries)} TOC entries")
            if toc is not None and entries == toc:
                os.replace(tmp, self.output_path)
                settled = True
                break
            toc = entries
            if os.path.exists(tmp):
                os.remove(tmp)
        if not settled:
            raise RuntimeError(
                "Contents page numbers did not settle after five passes: "
                + ", ".join(f"'{e[0]}' on page {e[1]}" for e in entries))
        self.toc_entries = entries
        self._set_trimbox()
        problems = verify_toc_pages(self.output_path, entries, self.toc_pages, offset=-int(getattr(self, 'page_offset', 0) or 0))
        if problems:
            raise RuntimeError("Contents check failed: " + format_toc_problems(problems))
        
        if self._last_image_log:
            print(f"\nIMAGES")
            print(f"------")
            placed = warnings = errors = 0
            for fname, page, hint, dpi, status in self._last_image_log:
                if status == 'OK':
                    print(f"  {fname:40s} placed p.{page} ({hint}, {dpi} DPI) \u2713")
                    placed += 1
                elif status == 'LOW RES':
                    print(f"  {fname:40s} placed p.{page} ({hint}, {dpi} DPI) \u26a0 LOW RES")
                    placed += 1; warnings += 1
                else:
                    print(f"  {fname:40s} {status} \u2717")
                    errors += 1
            print(f"\n  Total: {len(self._last_image_log)}, Placed: {placed}, Warnings: {warnings}, Errors: {errors}")
        
        print(f"Done: {self.output_path}")
        return self.output_path
    
    def _set_trimbox(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import ArrayObject, FloatObject, NameObject
        reader = PdfReader(self.output_path)
        # Use clone_from to preserve font embedding from the original ReportLab PDF.
        # Manually adding pages via add_page() loses subsetted font resources,
        # causing KDP/IngramSpark to reject the PDF for unembedded fonts (Helvetica).
        writer = PdfWriter(clone_from=reader)
        strip_link_annotations(writer)
        for page in writer.pages:
            page[NameObject('/TrimBox')] = ArrayObject([FloatObject(0), FloatObject(0), FloatObject(PAGE_W), FloatObject(PAGE_H)])
        writer.add_metadata({'/Title': self.title, '/Author': self.author,
            '/Creator': 'Layout Perfect Typesetting Engine', '/Producer': 'ReportLab + pypdf'})
        from pdf_structure import apply_heading_structure, check_heading_counts
        apply_heading_structure(writer, getattr(self, '_last_pdf_headings', []), getattr(self, 'language', 'en_GB'))
        with open(self.output_path, 'wb') as f:
            writer.write(f)
        self.heading_warning = check_heading_counts(self.output_path, getattr(self, 'md_path', ''))
        if self.heading_warning: print(self.heading_warning)

def strip_link_annotations(writer):
    """Remove clickable link annotations from interior pages."""
    from pypdf.generic import ArrayObject, NameObject
    for page in writer.pages:
        try:
            if '/Annots' not in page:
                continue
            annots = page['/Annots']
            keep = []
            for ref in annots:
                obj = ref.get_object() if hasattr(ref, 'get_object') else ref
                if str(obj.get('/Subtype', '')) == '/Link':
                    continue
                keep.append(ref)
            if keep:
                page[NameObject('/Annots')] = ArrayObject(keep)
            else:
                del page['/Annots']
        except Exception:
            pass


class BookRenderer(InteriorFeatures):
    def __init__(self, output_path):
        # initialFontName keeps ReportLab's default Helvetica preamble out of
        # the page streams, so every font listed in the PDF is embedded.
        self.c = canvas.Canvas(output_path, pagesize=(PAGE_W, PAGE_H), pdfVersion=(1, 7),
                               initialFontName='Gar')
        self.c.setTitle("From These Streets")
        self.c.setAuthor("David Oldham")
        self.page_num = 0
        self._pages_started = False
        self.toc_entries = []
        self.suppress_hdr = False
        self.is_front_matter = True  # suppress folios in front matter
        self.current_y = PAGE_H - MARGIN_TOP - 10
        self.output_path = output_path
        self.image_base_dir = ''  # set by BookBuilder
        self.image_log = []  # [(filename, page, size_hint, dpi, status)]
        self.header_text = ''  # set by builder
        self.toc_title = 'Table of Contents'  # localised by builder
        self.chapter_end_ornament = 'fleuron'
        self._toc_label = None; self._toc_level = 0; self._toc_pages = set(); self._in_toc = False
        self.chapter_start = 'recto'
        self.pdf_headings = []; self._page_mcid = 0; self._open_heading_tag = False
        self._outline_index = 0; self._heading_source_level = 1; self._record_toc = True
        self.verso_counter = 0  # fleuron | divider | none â used in running header
        
    def _margins(self):
        if self.page_num % 2 == 1:  # Recto: gutter left
            return MARGIN_INSIDE, MARGIN_OUTSIDE
        return MARGIN_OUTSIDE, MARGIN_INSIDE
    
    def _tw(self):
        l, r = self._margins()
        return PAGE_W - l - r
    
    def _lm(self):
        return self._margins()[0]
    
    def _draw_header(self):
        tpl = getattr(self, 'tpl', {})
        if self.render_running_header():
            return
        style = tpl.get('header_style', 'centered')
        if self.suppress_hdr or self.is_front_matter or style == 'none':
            return
        hdr_font = tpl.get('header_font', 'GarI')
        # CJK safety net: switch font when header/chapter text contains CJK
        _hdr_txt = (self.header_text or '') + (getattr(self, 'current_chapter_title', '') or '')
        hdr_font = cjk_aware_font(_hdr_txt, hdr_font)
        l, r = self._margins()
        
        self.c.setFont(hdr_font, HDR_SZ)
        self.c.setFillColor(C_GREY)
        
        if style == 'centered':
            txt = self.header_text or 'Layout Perfect'
            self.c.drawCentredString(self._lm() + self._tw() / 2, HEADER_Y, txt)
        elif style == 'title_left_chapter_right':
            self.c.drawString(l, HEADER_Y, self.header_text or '')
            if getattr(self, 'current_chapter_title', ''):
                self.c.drawRightString(PAGE_W - r, HEADER_Y, self.current_chapter_title)
        elif style == 'author_left_chapter_right':
            self.c.drawString(l, HEADER_Y, getattr(self, 'author_name', '') or '')
            ch = getattr(self, 'chapter_count', 0)
            if ch:
                self.c.drawRightString(PAGE_W - r, HEADER_Y, str(ch))
        elif style == 'chapter_left_section_right':
            if getattr(self, 'current_chapter_title', ''):
                self.c.drawString(l, HEADER_Y, self.current_chapter_title)
        
        if tpl.get('header_rule', True):
            self.c.setStrokeColor(HexColor('#D0C8B8'))
            self.c.setLineWidth(0.3)
            self.c.line(l, HEADER_Y - 6, PAGE_W - r, HEADER_Y - 6)
    
    def _draw_folio(self):
        tpl = getattr(self, 'tpl', {})
        if self.render_styled_page_number():
            return
        if self.is_front_matter:
            return
        if getattr(self, '_suppress_folio_this_page', False):
            self._suppress_folio_this_page = False
            return
        pos = tpl.get('folio_position', 'centered')
        folio_font = tpl.get('folio_font', 'Gar')
        self.c.setFont(folio_font, FTR_SZ)
        self.c.setFillColor(C_GREY)
        l, r = self._margins()
    
        if pos == 'centered' or pos == 'centered_with_dots':
            num_str = str(self.page_num)
            self.c.drawCentredString(self._lm() + self._tw() / 2, FOOTER_Y, num_str)
            if pos == 'centered_with_dots':
                w = self.c.stringWidth(num_str, folio_font, FTR_SZ)
                cx = self._lm() + self._tw() / 2
                self.c.setFillColor(C_MID)
                self.c.circle(cx - w/2 - 6, FOOTER_Y + 2, 1, fill=1, stroke=0)
                self.c.circle(cx + w/2 + 6, FOOTER_Y + 2, 1, fill=1, stroke=0)
        elif pos == 'bottom_outside':
            if self.page_num % 2 == 0:
                self.c.drawString(l, FOOTER_Y, str(self.page_num))
            else:
                self.c.drawRightString(PAGE_W - r, FOOTER_Y, str(self.page_num))
        elif pos == 'top_outside':
            hdr_style = tpl.get('header_style', 'centered')
            y_pos = HEADER_Y if hdr_style == 'none' else FOOTER_Y
            if self.page_num % 2 == 0:
                self.c.drawString(l, y_pos, str(self.page_num))
            else:
                self.c.drawRightString(PAGE_W - r, y_pos, str(self.page_num))
        else:
            self.c.drawCentredString(self._lm() + self._tw() / 2, FOOTER_Y, str(self.page_num))

    def _new_page(self, suppress=False):
        if getattr(self, '_open_heading_tag', False): self._end_heading()
        if getattr(self, '_pages_started', self.page_num > 0): self.c.showPage()
        self._pages_started = True
        self.page_num += 1; self._page_mcid = 0
        if self._in_toc: self._toc_pages.add(self.page_num)
        self.suppress_hdr = suppress; self.current_y = PAGE_H - MARGIN_TOP - 10

    def _finish_page(self):
        self._draw_header()
        self._draw_folio()
    
    def _fill_verso(self):
        """Fill a blank verso page with the configured content."""
        ct = VERSO_CONTENT
        if ct == 'none':
            return
        if ct in ('single_quote', 'rotating_quotes'):
            self._draw_verso_quote()
        elif ct in ('single_image', 'rotating_images'):
            self._draw_verso_image()
        elif ct == 'ornamental':
            self._draw_verso_ornament()

    def _draw_verso_quote(self):
        quotes = VERSO_QUOTES
        if not quotes:
            return
        if VERSO_CONTENT == 'single_quote':
            q = quotes[0]
        else:
            q = quotes[self.verso_counter % len(quotes)]
        self.verso_counter += 1
        tw = self._tw()
        cx = self._lm() + tw / 2
        font = 'GarI' if VERSO_QUOTE_STYLE == 'italic' else 'Gar'
        sz = VERSO_QUOTE_SIZE or 14
        lines = self._wrap(q.get('text', ''), font, sz, tw * 0.7)
        total_h = len(lines) * sz * 1.5
        if q.get('attribution'):
            total_h += 24
        y = PAGE_H / 2 + total_h / 2
        for line in lines:
            self.c.setFont(font, sz)
            self.c.setFillColor(C_BODY)
            self.c.drawCentredString(cx, y, line)
            y -= sz * 1.5
        if q.get('attribution'):
            y -= 12
            self.c.setFont('Gar', 10)
            self.c.setFillColor(C_BROWN)
            self.c.drawCentredString(cx, y, q['attribution'].upper())

    def _draw_verso_image(self):
        images = VERSO_IMAGES
        if not images:
            return
        if VERSO_CONTENT == 'single_image':
            img_url = images[0]
            cap_idx = 0
        else:
            img_url = images[self.verso_counter % len(images)]
            cap_idx = self.verso_counter % len(images)
        caption = VERSO_IMAGE_CAPTIONS[cap_idx] if VERSO_IMAGE_CAPTIONS and cap_idx < len(VERSO_IMAGE_CAPTIONS) else ''
        self.verso_counter += 1
        try:
            from reportlab.lib.utils import ImageReader
            import urllib.request, tempfile
            req = urllib.request.Request(img_url, headers={'User-Agent': 'LayoutPerfectEngine/1.0'})
            with urllib.request.urlopen(req) as response:
                img_data = response.read()
            with tempfile.NamedTemporaryFile(delete=False, suffix='.img') as f:
                f.write(img_data)
                img_path = f.name
            img = ImageReader(img_path)
            iw, ih = img.getSize()
            tw = self._tw()
            th = PAGE_H - MARGIN_TOP - MARGIN_BOTTOM
            size_map = {'small': (0.5, 0.4), 'medium': (0.7, 0.6), 'large': (0.85, 0.75)}
            mw_f, mh_f = size_map.get(VERSO_IMAGE_SIZE, (0.7, 0.6))
            max_w = tw * mw_f
            max_h = th * mh_f
            scale = min(max_w / iw, max_h / ih)
            draw_w = iw * scale
            draw_h = ih * scale
            cx = self._lm() + tw / 2
            cy = PAGE_H / 2 + 20
            self.c.drawImage(img, cx - draw_w / 2, cy - draw_h / 2, draw_w, draw_h)
            if caption:
                self.c.setFont('GarI', 9)
                self.c.setFillColor(C_BROWN)
                self.c.drawCentredString(cx, cy - draw_h / 2 - 20, caption)
            os.unlink(img_path)
        except Exception as e:
            print(f'Verso image error: {e}')

    def _draw_verso_ornament(self):
        ornaments = ['fleuron', 'diamond', 'botanical', 'geometric', 'dots', 'rules']
        ornament = ornaments[self.verso_counter % len(ornaments)]
        self.verso_counter += 1
        cx = self._lm() + self._tw() / 2
        cy = PAGE_H / 2
        color = C_BROWN
        if ornament == 'fleuron':
            self._ornament(cy, sz=24, color=color)
        elif ornament == 'diamond':
            self.c.setFillColor(color)
            self.c.saveState()
            self.c.translate(cx, cy)
            self.c.rotate(45)
            self.c.rect(-8, -8, 16, 16, fill=1, stroke=0)
            self.c.restoreState()
        elif ornament == 'botanical':
            self.c.setStrokeColor(color)
            self.c.setLineWidth(1)
            self.c.line(cx, cy - 30, cx, cy + 30)
            for i in range(-2, 3):
                yy = cy + i * 12
                self.c.line(cx, yy, cx - 15, yy + 8)
                self.c.line(cx, yy, cx + 15, yy + 8)
        elif ornament == 'geometric':
            self.c.setStrokeColor(color)
            self.c.setLineWidth(0.5)
            for r in [8, 16, 24]:
                self.c.circle(cx, cy, r, stroke=1, fill=0)
        elif ornament == 'dots':
            self.c.setFillColor(color)
            for dx in [-12, 0, 12]:
                self.c.circle(cx + dx, cy, 2, fill=1, stroke=0)
        elif ornament == 'rules':
            self.c.setStrokeColor(color)
            self.c.setLineWidth(0.5)
            self.c.line(cx - 30, cy + 5, cx + 30, cy + 5)
            self.c.line(cx - 30, cy - 5, cx + 30, cy - 5)

    def _ensure_recto(self):
        """Finish current page and ensure next is recto (odd)."""
        self._finish_page()
        if self.page_num % 2 == 0:  # on verso, add blank recto? No â need blank verso
            # Actually: if on even page (verso), next page is odd (recto) â good
            pass
        else:
            # On odd (recto), need to add a blank verso first
            self._new_page(suppress=True)
            self._fill_verso()
            self._finish_page()
        self._new_page(suppress=True)

    def _start_chapter_page(self):
        """Start a new chapter: on a recto page, or on the next page when the
        chapter_start setting is 'any'."""
        if str(getattr(self, 'chapter_start', 'recto') or 'recto').lower() == 'any':
            self._finish_page()
            self._new_page(suppress=True)
        else:
            self._ensure_recto()

    def _ctxt(self, y, text, font, sz, color=C_BODY):
        font = cjk_aware_font(text, font)
        self.c.setFont(font, sz)
        self.c.setFillColor(color)
        self.c.drawCentredString(self._lm() + self._tw() / 2, y, text)

    def _ctxt_block(self, y, text, font, sz, color=C_BODY):
        """Center text within the text block (accounts for gutter/inside-outside margins)."""
        font = cjk_aware_font(text, font)
        self.c.setFont(font, sz)
        self.c.setFillColor(color)
        self.c.drawCentredString(self._lm() + self._tw() / 2, y, text)
    
    def _ctxt_wrapped(self, y, text, font, sz, color=C_BODY, leading=None):
        """Draw centered text, wrapped to fit within the text block."""
        if leading is None:
            leading = sz * 1.2
        tw = self._tw()
        self.c.setFont(font, sz)
        words = text.split()
        lines = []
        cur = ''
        for w in words:
            test = f'{cur} {w}'.strip()
            if self.c.stringWidth(test, font, sz) <= tw:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        for line in lines:
            self.c.setFont(font, sz)
            self.c.setFillColor(color)
            self.c.drawCentredString(self._lm() + tw / 2, y, line)
            y -= leading
        return y
    
    def _ornament(self, y, sz=18, color=C_BROWN):
        """Draw a decorative ornament: short rules flanking a filled diamond."""
        cx = self._lm() + self._tw() / 2
        self.c.setStrokeColor(color)
        self.c.setFillColor(color)
        self.c.setLineWidth(0.5)
        self.c.line(cx - 35, y, cx - 8, y)
        self.c.line(cx + 8, y, cx + 35, y)
        self.c.saveState()
        self.c.translate(cx, y)
        self.c.rotate(45)
        self.c.rect(-3, -3, 6, 6, fill=1, stroke=0)
        self.c.restoreState()
    
    def _divider(self, y, style='end'):
        """Draw a divider: short rules flanking a filled circle."""
        cx = self._lm() + self._tw() / 2
        self.c.setStrokeColor(C_BROWN)
        self.c.setFillColor(C_BROWN)
        self.c.setLineWidth(0.5)
        self.c.line(cx - 30, y, cx - 5, y)
        self.c.line(cx + 5, y, cx + 30, y)
        self.c.circle(cx, y, 2, fill=1, stroke=0)
    
    def _dot_sep(self, y):
        """Draw three small filled circles as a section separator."""
        cx = self._lm() + self._tw() / 2
        self.c.setFillColor(C_MID)
        for dx in (-12, 0, 12):
            self.c.circle(cx + dx, y, 1.5, fill=1, stroke=0)
        return y - 8
    
    def _wrap(self, text, font, sz, max_w):
        font = cjk_aware_font(text, font)
        self.c.setFont(font, sz)
        if has_cjk(text):
            # CJK-aware wrapping: break by character for CJK text since
            # Chinese/Japanese don't use spaces between words.
            lines = []
            cur = ''
            for ch in text:
                test = cur + ch
                if self.c.stringWidth(test, font, sz) <= max_w:
                    cur = test
                else:
                    if cur:
                        lines.append(cur)
                    cur = ch
            if cur:
                lines.append(cur)
            return lines or ['']
        words = text.split()
        lines = []
        cur = ''
        for w in words:
            clean_w = w.replace(SOFT_HYPHEN, '')
            clean_cur = cur.replace(SOFT_HYPHEN, '')
            test = f'{clean_cur} {clean_w}'.strip()
            if self.c.stringWidth(test, font, sz) <= max_w:
                cur = test
            else:
                if clean_cur:
                    lines.append(clean_cur)
                    cur = ''
                if SOFT_HYPHEN in w and HYPHENATE:
                    cur = self._fit_hyphenated(w, font, sz, max_w, lines)
                else:
                    cur = clean_w
        if cur:
            lines.append(cur.replace(SOFT_HYPHEN, ''))
        return lines or ['']
    
    def _fit_hyphenated(self, word, font, sz, max_w, lines):
        """Try to fit a word by breaking at soft hyphens."""
        parts = word.split(SOFT_HYPHEN)
        fitted = ''
        for i, part in enumerate(parts):
            candidate = fitted + part
            if i < len(parts) - 1:
                width = self.c.stringWidth(candidate + '-', font, sz)
            else:
                width = self.c.stringWidth(candidate, font, sz)
            if width <= max_w:
                fitted = candidate
            else:
                if fitted:
                    lines.append(fitted + '-')
                    return SOFT_HYPHEN.join(parts[i:])
                else:
                    return word.replace(SOFT_HYPHEN, '')
        return fitted
    
    def _check_page(self, needed=20):
        """If not enough room, finish page and start new one."""
        if self.current_y < MARGIN_BOTTOM + needed:
            self._finish_page()
            self._new_page()
            self.current_y = PAGE_H - MARGIN_TOP - 10
    
    def _draw_para(self, text, centered=False, font=None, sz=None, 
                   leading=None, color=C_BODY, indent=0, align=None):
        """Draw a wrapped paragraph. Updates self.current_y."""
        tpl = getattr(self, 'tpl', {})
        if font is None:
            font = tpl.get('body_font', 'Gar')
        if sz is None:
            sz = tpl.get('body_size', BODY_SZ)
        if leading is None:
            leading = tpl.get('leading', BODY_LD)
        if align is None:
            align = 'center' if centered else tpl.get('text_alignment', TEXT_ALIGNMENT)
        if indent == 0 and tpl.get('first_line_indent', 0):
            indent = tpl.get('first_line_indent', 0)
        font = cjk_aware_font(text, font)
        # A paragraph that is only a bold run (**text**) is a sub-heading (H2).
        _bold_heading = bool(re.fullmatch(r'\*\*[^*\n]{1,160}\*\*', (text or '').strip()))
        _bold_text = (text or '').strip().strip('*').strip()
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
        text = re.sub(r'\*([^*]+)\*', r'\1', text)
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
        text = strip_link_markup(text)
        text = text.replace('\\"', '"').replace("\\'", "'")
        text = re.sub(r'__([^_]+)__', r'\1', text); text = re.sub(r'`([^`]+)`', r'\1', text)
        text = re.sub(r'^\s*#{1,6}\s+', '', text)  # never print leftover heading markers
        
        # Apply hyphenation for justified text
        if align == 'justified' and HYPHENATE:
            text = add_soft_hyphens(text, HYPHEN_LANGUAGE)
        
        # Word-wrap using the NARROWER margin to be safe across page breaks
        min_tw = PAGE_W - MARGIN_INSIDE - MARGIN_OUTSIDE
        lines = self._wrap(text, font, sz, min_tw - indent)
        
        # Quality pass: Orphan control — if fewer than 2 lines fit,
        # start a new page so the paragraph isn't stranded with 1 line.
        if len(lines) >= 2:
            space_left = self.current_y - MARGIN_BOTTOM
            if space_left < leading * 2:
                self._finish_page()
                self._new_page()
                self.current_y = PAGE_H - MARGIN_TOP - 10
        
        if _bold_heading: self._start_heading('H2', _bold_text)
        for i, line_text in enumerate(lines):
            # Quality pass: Widow control — if this is the second-to-last
            # line and the last line would be alone at the top of a new
            # page, push this line to the next page too (keep 2 together).
            if (i == len(lines) - 2 and len(lines) >= 3 and
                self.current_y - leading < MARGIN_BOTTOM + leading):
                self._finish_page()
                self._new_page()
                self.current_y = PAGE_H - MARGIN_TOP - 10
            
            self._check_page(); lm = self._lm() + indent; self.c.setFont(font, sz); self.c.setFillColor(color)
            if align == 'center':
                self.c.drawCentredString(self._lm() + self._tw() / 2, self.current_y, line_text)
            elif align == 'right':
                line_w = self.c.stringWidth(line_text, font, sz)
                self.c.drawString(PAGE_W - MARGIN_OUTSIDE - line_w, self.current_y, line_text)
            elif align == 'justified' and i < len(lines) - 1:
                self._draw_justified_line(line_text, lm, self.current_y, font, sz, min_tw - indent)
            else:
                self.c.drawString(lm, self.current_y, line_text)
            self.current_y -= leading
        if _bold_heading: self._end_heading()
        self.current_y -= 2 + getattr(self, 'tpl', {}).get('paragraph_spacing', 0)
    
    def _draw_justified_line(self, line_text, x, y, font, sz, max_w):
        """Draw a line justified to fill max_w (not the last line)."""
        words = line_text.split()
        if len(words) <= 1:
            self.c.drawString(x, y, line_text)
            return
        self.c.setFont(font, sz)
        total_words_w = sum(self.c.stringWidth(w, font, sz) for w in words)
        space_w = self.c.stringWidth(' ', font, sz)
        natural_w = total_words_w + space_w * (len(words) - 1)
        extra = max_w - natural_w
        if extra <= 0:
            self.c.drawString(x, y, line_text)
            return
        gap = space_w + extra / (len(words) - 1)
        cur_x = x
        for w in words:
            self.c.drawString(cur_x, y, w)
            cur_x += self.c.stringWidth(w, font, sz) + gap
    
    def _draw_image(self, caption, img_path, size_hint='full'):
        """Render an image with caption. Supports six placement modes:
        full    â spans text width, inline in flow (default)
        half    â half text width, centred, inline
        quarter â quarter text width, centred, inline
        page    â full page, no header/folio, caption overlaid at bottom
        bleed   â edge-to-edge, no margins/header/folio
        facing  â full page on next recto/verso to face the text
        """
        # Resolve path
        full_path = os.path.join(self.image_base_dir, img_path) if self.image_base_dir else img_path
        
        # Check file exists
        if not os.path.exists(full_path):
            self._check_page(30)
            lm = self._lm()
            self.c.setFont('Gar', BODY_SZ)
            self.c.setFillColor(HexColor('#CC0000'))
            self.c.drawString(lm, self.current_y, f'[IMAGE NOT FOUND: {img_path}]')
            self.current_y -= BODY_LD
            self.image_log.append((img_path, self.page_num, size_hint, 0, 'NOT FOUND'))
            return
        
        # Check format
        ext = os.path.splitext(full_path)[1].lower()
        if ext not in SUPPORTED_IMG:
            self._check_page(30)
            lm = self._lm()
            self.c.setFont('Gar', BODY_SZ)
            self.c.setFillColor(HexColor('#CC0000'))
            self.c.drawString(lm, self.current_y, f'[UNSUPPORTED FORMAT: {img_path} â use JPG, PNG or TIFF]')
            self.current_y -= BODY_LD
            self.image_log.append((img_path, self.page_num, size_hint, 0, 'UNSUPPORTED'))
            return
        
        # Read image dimensions
        try:
            img_reader = ImageReader(full_path)
            native_w, native_h = img_reader.getSize()
        except Exception as e:
            self._check_page(30)
            lm = self._lm()
            self.c.setFont('Gar', BODY_SZ)
            self.c.setFillColor(HexColor('#CC0000'))
            self.c.drawString(lm, self.current_y, f'[IMAGE ERROR: {img_path} â {str(e)}]')
            self.current_y -= BODY_LD
            self.image_log.append((img_path, self.page_num, size_hint, 0, 'ERROR'))
            return
        
        # ââ FULL PAGE mode ââ
        if size_hint == 'page':
            self._draw_image_page(full_path, caption, native_w, native_h, bleed=False)
            return
        
        # ââ BLEED mode (edge to edge, no margins) ââ
        if size_hint == 'bleed':
            self._draw_image_page(full_path, caption, native_w, native_h, bleed=True)
            return
        
        # ââ FACING mode (full page on facing page) ââ
        if size_hint == 'facing':
            self._draw_image_facing(full_path, caption, native_w, native_h)
            return
        
        # ââ INLINE modes (full, half, quarter) ââ
        tw = self._tw()
        text_height = PAGE_H - MARGIN_TOP - MARGIN_BOTTOM
        
        if size_hint == 'half':
            target_w = tw / 2
        elif size_hint == 'quarter':
            target_w = tw / 4
        else:  # full
            target_w = tw
        
        # Scale maintaining aspect ratio
        scale = target_w / native_w
        render_w = target_w
        render_h = native_h * scale
        
        # Height cap at 60% of text block
        max_h = text_height * IMG_HEIGHT_CAP
        if render_h > max_h:
            render_h = max_h
            render_w = native_w * (max_h / native_h)
        
        # DPI check
        render_w_inches = render_w / 72
        effective_dpi = native_w / render_w_inches if render_w_inches > 0 else 0
        dpi_status = 'OK'
        if effective_dpi < 200:
            dpi_status = 'LOW RES'
            print(f"WARNING: {img_path} will print at {effective_dpi:.0f} DPI â minimum recommended is 300 DPI")
        
        # Calculate caption height
        caption_sz = BODY_SZ - CAPTION_SZ_OFFSET
        caption_lines = self._wrap(caption, 'GarI', caption_sz, render_w) if caption else []
        caption_height = len(caption_lines) * (caption_sz + 2) + CAPTION_GAP if caption_lines else 0
        
        # Total space needed
        total_needed = IMG_SPACING + render_h + caption_height + IMG_SPACING
        
        # Check if it fits on current page
        if self.current_y - total_needed < MARGIN_BOTTOM:
            self._finish_page()
            self._new_page()
            self.current_y = PAGE_H - MARGIN_TOP - 10
        
        # Top spacing
        self.current_y -= IMG_SPACING
        
        # Draw image centred
        lm = self._lm()
        img_x = lm + (tw - render_w) / 2
        img_y = self.current_y - render_h
        
        self.c.drawImage(full_path, img_x, img_y, render_w, render_h,
                        preserveAspectRatio=True, anchor='c')
        self.current_y = img_y
        
        # Draw caption
        if caption_lines:
            self.current_y -= CAPTION_GAP
            self.c.setFont('GarI', caption_sz)
            self.c.setFillColor(C_CAPTION)
            cap_x = lm + (tw - render_w) / 2 + render_w / 2
            for cap_line in caption_lines:
                self.c.drawCentredString(cap_x, self.current_y, cap_line)
                self.current_y -= (caption_sz + 2)
        
        # Bottom spacing
        self.current_y -= IMG_SPACING
        
        self.image_log.append((img_path, self.page_num, size_hint,
                              round(effective_dpi), dpi_status))
    
    def _draw_image_page(self, full_path, caption, native_w, native_h, bleed=False):
        """Render a full-page image. No running header, no folio.
        If bleed=True, image extends to page edges (trimmed at TrimBox).
        If bleed=False, image fills within margins."""
        
        # Finish current page if we have content on it
        if self.current_y < PAGE_H - MARGIN_TOP - 20:
            self._finish_page()
        else:
            # We're at the top of a fresh page already â just need to
            # suppress the header that _finish_page would draw
            pass
        
        # Start a dedicated image page â suppress header and folio
        self._new_page(suppress=True)
        self._suppress_folio_this_page = True
        
        if bleed:
            # Edge to edge â fill entire page
            target_w = PAGE_W
            target_h = PAGE_H
        else:
            # Within margins
            target_w = self._tw()
            target_h = PAGE_H - MARGIN_TOP - MARGIN_BOTTOM
        
        # Scale to cover the target area (cover fit, may crop)
        scale_w = target_w / native_w
        scale_h = target_h / native_h
        scale = max(scale_w, scale_h)  # cover fit
        render_w = native_w * scale
        render_h = native_h * scale
        
        # Centre the image
        if bleed:
            img_x = (PAGE_W - render_w) / 2
            img_y = (PAGE_H - render_h) / 2
        else:
            lm = self._lm()
            tw = self._tw()
            img_x = lm + (tw - render_w) / 2
            img_y = MARGIN_BOTTOM + (target_h - render_h) / 2
        
        # Clip to target area and draw image
        self.c.saveState()
        if bleed:
            p = self.c.beginPath()
            p.rect(0, 0, PAGE_W, PAGE_H)
            self.c.clipPath(p, stroke=0, fill=0)
        else:
            lm = self._lm()
            p = self.c.beginPath()
            p.rect(lm, MARGIN_BOTTOM, self._tw(), target_h)
            self.c.clipPath(p, stroke=0, fill=0)
        
        self.c.drawImage(full_path, img_x, img_y, render_w, render_h,
                        preserveAspectRatio=False)
        self.c.restoreState()
        
        # Caption overlay at bottom (semi-transparent background)
        if caption:
            caption_sz = BODY_SZ - CAPTION_SZ_OFFSET
            cap_lines = self._wrap(caption, 'GarI', caption_sz, self._tw() * 0.8)
            if cap_lines:
                cap_h = len(cap_lines) * (caption_sz + 3) + 12
                cap_y_start = MARGIN_BOTTOM + 15 if not bleed else 20
                
                # Semi-transparent background for readability
                self.c.setFillColor(HexColor('#00000080'))
                bg_x = self._lm() + self._tw() / 2 - self._tw() * 0.42
                self.c.rect(bg_x, cap_y_start - 4, self._tw() * 0.84, cap_h,
                           stroke=0, fill=1)
                
                self.c.setFont('GarI', caption_sz)
                self.c.setFillColor(HexColor('#FFFFFF'))
                cy = cap_y_start + cap_h - (caption_sz + 3) - 4
                for cap_line in cap_lines:
                    self.c.drawCentredString(self._lm() + self._tw() / 2, cy, cap_line)
                    cy -= (caption_sz + 3)
        
        # DPI check
        render_w_inches = render_w / 72
        effective_dpi = native_w / render_w_inches if render_w_inches > 0 else 0
        dpi_status = 'OK'
        if effective_dpi < 200:
            dpi_status = 'LOW RES'
            print(f"WARNING: {os.path.basename(full_path)} will print at {effective_dpi:.0f} DPI")
        
        mode_str = 'bleed' if bleed else 'page'
        self.image_log.append((os.path.basename(full_path), self.page_num,
                              mode_str, round(effective_dpi), dpi_status))
        
        # This image page is complete â start a fresh page for following text
        # (no header/folio on the image page since suppress_hdr is True
        # and _suppress_folio_this_page is True)
        self._finish_page()
        self._new_page()
        self.current_y = PAGE_H - MARGIN_TOP - 10
    
    def _draw_image_facing(self, full_path, caption, native_w, native_h):
        """Place a full-page image on the next page so it faces the current text.
        The image goes on the next verso (left page) if we're on a recto,
        or next recto (right page) if we're on a verso, so it faces the text."""
        
        # Finish the current text page
        self._finish_page()
        
        # If we're on a recto (odd), the facing page is the next verso (even)
        # If we're on a verso (even), we need to add a blank recto first,
        # then the image goes on the following verso
        if self.page_num % 2 == 0:
            # Currently on verso â add blank recto, then image on next verso
            self._new_page(suppress=True)
            self._draw_folio()
            self._finish_page()
        
        # Now render the image as a full page
        self._draw_image_page(full_path, caption, native_w, native_h, bleed=False)
    
    def _draw_drop_cap(self, text, cap_lines=3):
        """Render the first letter of text as a drop cap spanning cap_lines lines.
        Used for children's book and novel chapter openers."""
        if not text or len(text) < 2:
            self._draw_para(text)
            return
        
        # Strip markdown
        clean = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
        clean = re.sub(r'\*([^*]+)\*', r'\1', clean)
        clean = clean.replace('\\"', '"').replace("\\'", "'")
        
        if not clean:
            return
        
        self._check_page(60)
        
        first_char = clean[0]
        rest_text = clean[1:].strip()
        
        lm = self._lm()
        tw = self._tw()
        
        # Drop cap sizing: spans cap_lines of body text
        drop_sz = BODY_SZ * cap_lines * 0.85
        drop_leading = BODY_LD * cap_lines
        
        # Measure the drop cap width
        self.c.setFont('GarB', drop_sz)
        drop_w = self.c.stringWidth(first_char, 'GarB', drop_sz) + 4  # 4pt gap
        
        # Draw the drop cap
        drop_y = self.current_y - (drop_sz * 0.72)  # baseline offset
        self.c.setFillColor(C_BROWN)
        self.c.drawString(lm, drop_y, first_char)
        
        # Draw the first few lines of text indented around the drop cap
        indent_tw = tw - drop_w
        indent_lm = lm + drop_w
        
        # Wrap text for the indented region
        min_tw_safe = PAGE_W - MARGIN_INSIDE - MARGIN_OUTSIDE
        indent_lines = self._wrap(rest_text, 'Gar', BODY_SZ, 
                                  min(indent_tw, min_tw_safe - drop_w))
        
        # Draw lines next to the drop cap
        lines_beside = min(cap_lines, len(indent_lines))
        for j in range(lines_beside):
            self.c.setFont('Gar', BODY_SZ)
            self.c.setFillColor(C_BODY)
            self.c.drawString(indent_lm, self.current_y, indent_lines[j])
            self.current_y -= BODY_LD
        
        # Remaining lines at full width
        for j in range(lines_beside, len(indent_lines)):
            self._check_page()
            lm = self._lm()
            self.c.setFont('Gar', BODY_SZ)
            self.c.setFillColor(C_BODY)
            self.c.drawString(lm, self.current_y, indent_lines[j])
            self.current_y -= BODY_LD
        
        self.current_y -= 2
    
    def _tpl_color(self, key, default=C_BROWN):
        """Resolve a template colour key (hex string) to a ReportLab colour."""
        val = getattr(self, 'tpl', {}).get(key)
        if isinstance(val, str) and val.startswith('#'):
            try:
                return HexColor(val)
            except Exception:
                return default
        return default

    def _draw_accent_rule(self, y, width=None, lw=0.6):
        """Hairline rule drawn in the template's accent colour."""
        tpl = getattr(self, 'tpl', {})
        self.c.setStrokeColor(self._tpl_color('accent_color', C_BROWN))
        self.c.setLineWidth(tpl.get('accent_rule_width', lw))
        w = width if width is not None else self._tw()
        self.c.line(self._lm(), y, self._lm() + w, y)

    def render_subheading(self, text, level=1):
        """Sub-heading inside a chapter. Styling is template-driven; the defaults
        keep the classic centred serif treatment used by the older templates."""
        tpl = getattr(self, 'tpl', {})
        if level == 1:
            font = tpl.get('subhead_font', 'GarB')
            sz = tpl.get('subhead_size', 15)
            align = tpl.get('subhead_align', 'center')
            color = self._tpl_color('subhead_color', C_BODY)
            rule = tpl.get('subhead_rule_above', 'none')
            need = tpl.get('subhead_break_need', 80)
            before = tpl.get('subhead_space_before', 16)
            after = tpl.get('subhead_space_after', 4)
        else:
            font = tpl.get('subhead2_font', 'GarI')
            sz = tpl.get('subhead2_size', 14)
            align = tpl.get('subhead2_align', 'center')
            color = self._tpl_color('subhead2_color', C_BROWN)
            rule = 'none'
            need = tpl.get('subhead2_break_need', 80)
            before = tpl.get('subhead2_space_before', 16)
            after = tpl.get('subhead2_space_after', 4)
        plain = text.strip()
        plain = re.sub(r'\*\*([^*]+)\*\*', r'\1', plain)
        plain = re.sub(r'\*([^*]+)\*', r'\1', plain)
        # Quality pass: keep a heading with at least a couple of lines after it.
        self._check_page(need)
        self.current_y -= before
        if rule and rule != 'none':
            self._draw_accent_rule(self.current_y)
            self.current_y -= tpl.get('rule_gap', 10)
        font = cjk_aware_font(plain, font)
        lines = self._wrap(plain, font, sz, self._tw())
        self._start_heading('H2', plain)
        for line in lines:
            self._check_page(sz * 1.4); self.c.setFont(font, sz); self.c.setFillColor(color)
            if align == 'left':
                self.c.drawString(self._lm(), self.current_y, line)
            else:
                self.c.drawCentredString(self._lm() + self._tw() / 2, self.current_y, line)
            self.current_y -= sz * 1.3
        self._end_heading(); self.current_y -= after

    def _draw_list_item(self, text):
        """Ingredient / bullet item, styled from the active template."""
        tpl = getattr(self, 'tpl', {})
        sz = tpl.get('list_size', tpl.get('body_size', BODY_SZ))
        leading = tpl.get('list_leading', sz * 1.4)
        indent = tpl.get('list_indent', 0)
        marker = tpl.get('list_marker', '')
        font = cjk_aware_font(text, tpl.get('list_font', tpl.get('body_font', 'Gar')))
        body = re.sub(r'^[-*\u2022]\s*', '', text.strip())
        body = re.sub(r'\*\*([^*]+)\*\*', r'\1', body)
        body = re.sub(r'\*([^*]+)\*', r'\1', body)
        self.c.setFont(font, sz)
        mw = self.c.stringWidth(marker + ' ', font, sz) if marker else 0
        lines = self._wrap(body, font, sz, self._tw() - indent - mw) or ['']
        for k, line in enumerate(lines):
            self._check_page(leading)
            if k == 0 and marker:
                self.c.setFont(font, sz)
                self.c.setFillColor(self._tpl_color('accent_color', C_BROWN))
                self.c.drawString(self._lm() + indent, self.current_y, marker)
            self.c.setFont(font, sz)
            self.c.setFillColor(C_BODY)
            self.c.drawString(self._lm() + indent + mw, self.current_y, line)
            self.current_y -= leading
        self.current_y -= tpl.get('list_space_after', 1)

    def _draw_sublabel(self, text):
        """Sub-label such as Ingredients / Method / Butcher's Tip."""
        tpl = getattr(self, 'tpl', {})
        label = text.strip().strip('*').strip()
        font = cjk_aware_font(label, tpl.get('sublabel_font', 'SansB'))
        sz = tpl.get('sublabel_size', 10)
        self._check_page(tpl.get('sublabel_break_need', 30))
        self.current_y -= tpl.get('sublabel_space_before', 8)
        self.c.setFont(font, sz); self.c.setFillColor(self._tpl_color('sublabel_color', self._tpl_color('accent_color', C_BROWN)))
        if text.strip().startswith('**'): self._start_heading('H2', label)
        self.c.drawString(self._lm(), self.current_y, label)
        self._end_heading(); self.current_y -= sz + tpl.get('sublabel_space_after', 5)

    def _draw_meta_line(self, label, value):
        """Compact metadata line such as **Cut:** Beef cheek (joue de boeuf)."""
        tpl = getattr(self, 'tpl', {})
        sz = tpl.get('meta_size', 9)
        leading = tpl.get('meta_leading', sz * 1.3)
        font = cjk_aware_font(value, tpl.get('meta_font', 'Sans'))
        bold = tpl.get('meta_label_font', 'SansB')
        self._check_page(leading)
        self.c.setFont(bold, sz)
        lbl = label.strip().rstrip(':')
        lw_ = self.c.stringWidth(lbl + ': ', bold, sz)
        self.c.setFillColor(self._tpl_color('meta_label_color', self._tpl_color('accent_color', C_BROWN)))
        self.c.drawString(self._lm(), self.current_y, lbl + ':')
        vals = self._wrap(value.strip(), font, sz, self._tw() - lw_) or ['']
        for k, v in enumerate(vals):
            if k:
                self._check_page(leading)
            self.c.setFont(font, sz)
            self.c.setFillColor(C_BODY)
            self.c.drawString(self._lm() + lw_, self.current_y, v)
            self.current_y -= leading
        self.current_y -= tpl.get('meta_space_after', 1)

    def _draw_content(self, text):
        """Route content: image, styled list item, sub-label, metadata line,
        otherwise a normal paragraph."""
        stripped = text.strip()
        m = IMAGE_PATTERN.match(stripped)
        if m:
            caption = m.group(1)
            img_path = m.group(2)
            size_hint = m.group(3) or 'full'
            self._draw_image(caption, img_path, size_hint)
            return
        tpl = getattr(self, 'tpl', {})
        if tpl.get('list_size') and (stripped.startswith('- ') or stripped.startswith('* ')
                                     or stripped.startswith('\u2022 ')):
            self._draw_list_item(stripped)
            return
        if tpl.get('sublabel_size') and re.fullmatch(r'\*{1,2}[^*]{1,40}\*{1,2}', stripped):
            self._draw_sublabel(stripped)
            return
        meta = re.match(r'^\*\*([^*]{1,32}):\*\*\s*(.*)$', stripped)
        if meta and tpl.get('meta_size'):
            self._draw_meta_line(meta.group(1), meta.group(2))
            return
        if self.draw_drop_cap_paragraph(stripped):
            return
        self._draw_para(text)

    def render_table(self, headers, rows):
        """Render a markdown table as a formatted grid on the canvas.
        Handles page breaks within the table and repeats the header row
        on continuation pages so columns stay labelled."""
        if not headers:
            return
        HEADER_BG = HexColor('#2C3E50')
        HEADER_TEXT = HexColor('#FFFFFF')
        ROW_EVEN_BG = HexColor('#F8F9FA')
        ROW_ODD_BG = HexColor('#FFFFFF')
        GRID_COLOR = HexColor('#DEE2E6')
        HEADER_BORDER = HexColor('#1A252F')
        TBL_FONT = 'Gar'
        TBL_FONT_BOLD = 'GarB'
        TBL_SZ = 9
        TBL_LD = 12
        PAD = 5
        MIN_COL_W = 36

        def clean_cell(text):
            text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
            text = re.sub(r'\*([^*]+)\*', r'\1', text)
            text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
            return text.strip()

        num_cols = len(headers)
        norm_headers = [clean_cell(h) for h in headers]
        norm_rows = []
        for row in rows:
            cells = [clean_cell(c) for c in row[:num_cols]]
            while len(cells) < num_cols:
                cells.append('')
            norm_rows.append(cells)

        tw = self._tw()
        max_lengths = [0] * num_cols
        for i, h in enumerate(norm_headers):
            max_lengths[i] = max(max_lengths[i], len(h))
        for row in norm_rows:
            for i, cell in enumerate(row):
                if i < num_cols:
                    max_lengths[i] = max(max_lengths[i], len(cell))
        total = sum(max_lengths) or 1
        col_widths = [max((l / total) * tw, MIN_COL_W) for l in max_lengths]
        scale = tw / sum(col_widths)
        col_widths = [w * scale for w in col_widths]

        def draw_row(cells, is_header, row_idx):
            font = TBL_FONT_BOLD if is_header else TBL_FONT
            text_color = HEADER_TEXT if is_header else C_BODY
            wrapped = []
            for ci, cell in enumerate(cells):
                cw = col_widths[ci] - 2 * PAD
                wl = self._wrap(cell, font, TBL_SZ, max(cw, 4))
                wrapped.append(wl)
            max_lines = max([len(wl) for wl in wrapped] or [1])
            row_h = max_lines * TBL_LD + 2 * PAD

            if self.current_y - row_h < MARGIN_BOTTOM:
                self._finish_page()
                self._new_page()
                self.current_y = PAGE_H - MARGIN_TOP - 10
                if not is_header:
                    draw_row(norm_headers, True, 0)

            lm = self._lm()
            rect_top = self.current_y
            rect_bottom = rect_top - row_h

            if is_header:
                bg = HEADER_BG
            else:
                bg = ROW_EVEN_BG if row_idx % 2 == 0 else ROW_ODD_BG
            self.c.setFillColor(bg)
            self.c.rect(lm, rect_bottom, tw, row_h, fill=1, stroke=0)

            for ci, wl in enumerate(wrapped):
                cx = lm + sum(col_widths[:ci]) + PAD
                self.c.setFont(cjk_aware_font(cells[ci], font), TBL_SZ)
                self.c.setFillColor(text_color)
                baseline = rect_top - PAD - TBL_SZ * 0.75
                for li, line in enumerate(wl):
                    self.c.drawString(cx, baseline - li * TBL_LD, line)

            self.c.setStrokeColor(GRID_COLOR)
            self.c.setLineWidth(0.5)
            self.c.line(lm, rect_top, lm + tw, rect_top)
            self.c.line(lm, rect_bottom, lm + tw, rect_bottom)
            x = lm
            for ci in range(num_cols + 1):
                self.c.line(x, rect_top, x, rect_bottom)
                if ci < num_cols:
                    x += col_widths[ci]

            if is_header:
                self.c.setStrokeColor(HEADER_BORDER)
                self.c.setLineWidth(1.5)
                self.c.line(lm, rect_bottom, lm + tw, rect_bottom)

            self.current_y = rect_bottom

        self._check_page(40)
        self.current_y -= 12
        draw_row(norm_headers, True, 0)
        for ri, row in enumerate(norm_rows):
            draw_row(row, False, ri + 1)
        self.current_y -= 12
    
    # âââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââ
    # PAGE TYPES
    # âââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââ
    
    def render_title(self):
        self._new_page(suppress=True)
        y = PAGE_H - 2.2*inch
        self._ctxt(y, 'FROM THESE', 'GarB', 42, C_BODY); y -= 50
        self._ctxt(y, 'STREETS', 'GarB', 42, C_BODY); y -= 40
        self._divider(y, 'star'); y -= 30
        self._ctxt(y, 'Salfordians who Changed the World', 'GarI', 14, C_BROWN); y -= 30
        self._divider(y, 'star'); y -= 50
        self._ctxt(y, 'David Oldham', 'GarI', 12, C_DARK); y -= 40
        self._ctxt(y, 'published by:', 'Gar', 9, C_DARK); y -= 18
        self._ctxt(y, 'D&H Publishing International', 'Gar', 11, C_BODY); y -= 35
        self._ornament(y)
        self._finish_page()
    
    def render_copyright(self, lines, isbn=''):
        self._new_page(suppress=True)
        y = PAGE_H - 2.0*inch
        self._ctxt(y, 'FROM THESE STREETS', 'GarB', 14, C_BODY); y -= 20
        self._ctxt(y, 'Salfordians who Changed the World', 'GarI', 11, C_BROWN); y -= 30
        
        # Join the copyright lines into paragraphs
        paras = join_paragraphs(lines)
        lm = self._lm()
        tw = self._tw()
        
        for para in paras:
            para = para.strip()
            if not para:
                continue
            # Clean markdown artifacts
            para = re.sub(r'\*([^*]+)\*', r'\1', para)
            para = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', para)
            
            centered_markers = ['Paperback', 'www.']
            is_centered = any(m in para for m in centered_markers)
            
            wrapped = self._wrap(para, 'Gar', 9.5, tw)
            for wl in wrapped:
                if y < MARGIN_BOTTOM + 30:
                    break
                self.c.setFont('Gar', 9.5)
                self.c.setFillColor(C_BODY)
                if is_centered:
                    self.c.drawCentredString(self._lm() + self._tw() / 2, y, wl)
                else:
                    self.c.drawString(lm, y, wl)
                y -= 13
            y -= 5
        
        if isbn:
            y -= 4
            self._ctxt(y, f'ISBN: {isbn}', 'Gar', 9.5, C_MID)
            y -= 13
        y -= 10
        self._ornament(y)
        self._finish_page()
    
    def render_dedication(self):
        self._ensure_recto()
        y = PAGE_H/2 + 30
        self.c.setFont('GarI', 12)
        self.c.setFillColor(C_DARK)
        self.c.drawCentredString(self._lm() + self._tw() / 2, y, '"For anyone who\'s ever said:')
        y -= 18
        self.c.drawCentredString(self._lm() + self._tw() / 2, y, 'I\'m not from Manchester, I\'m from Salford."')
        self._finish_page()
    
    def render_note(self, paras):
        self._ensure_recto()
        self.current_y = PAGE_H - MARGIN_TOP - 40
        self._ctxt(self.current_y, 'A Note on Inclusion', 'GarB', 14, C_BODY)
        self.current_y -= 28
        for para in paras:
            self._draw_para(para, align='left')
        self._finish_page()
    
    def render_toc(self, entries):
        self._ensure_recto()
        self._in_toc = True
        self._toc_pages.add(self.page_num)
        self.current_y = PAGE_H - MARGIN_TOP - 30
        self._ctxt(self.current_y, self.toc_title,
                   cjk_aware_font(self.toc_title, 'GarB'), 22, C_BODY)
        self.current_y -= 40

        lm = self._lm()
        tw = self._tw()

        # Reserve space for page number on the right (e.g. "210" max width)
        pg_num_reserve = 28  # points â enough for a 3-digit page number
        title_max_w = tw - pg_num_reserve - 12  # 12pt gap between title and leaders

        for title, page, level in entries:
            if level == 0:
                font, sz = cjk_aware_font(title, 'GarB'), 11
                indent = 0
                line_h = 16
                pre_gap = 6
            else:
                font, sz = cjk_aware_font(title, 'Gar'), 10
                indent = 18
                line_h = 14
                pre_gap = 0

            self.c.setFont(font, sz)

            pg_str = str(page)
            x_start = lm + indent
            x_end = lm + tw

            # Wrap title into lines that fit within title_max_w
            max_title_w = title_max_w - indent

            # For CJK text, split into characters since Japanese/Chinese
            # have no spaces between words; any character is a valid break.
            if has_cjk(title) and ' ' not in title.strip():
                # Pure CJK title (no spaces) - wrap character by character
                wrapped_lines = []
                current_line = ''
                for ch in title:
                    test = current_line + ch
                    if self.c.stringWidth(test, font, sz) <= max_title_w:
                        current_line = test
                    else:
                        if current_line:
                            wrapped_lines.append(current_line)
                        current_line = ch
                if current_line:
                    wrapped_lines.append(current_line)
            else:
                # Space-separated text (Latin or mixed) - wrap by word
                words = title.split()
                wrapped_lines = []
                current_line = ''
                for word in words:
                    test = (current_line + ' ' + word).strip()
                    if self.c.stringWidth(test, font, sz) <= max_title_w:
                        current_line = test
                    else:
                        if current_line:
                            wrapped_lines.append(current_line)
                        # If a single word is still too wide (CJK mixed in),
                        # break it character by character
                        if has_cjk(word) and self.c.stringWidth(word, font, sz) > max_title_w:
                            sub_line = ''
                            for ch in word:
                                sub_test = sub_line + ch
                                if self.c.stringWidth(sub_test, font, sz) <= max_title_w:
                                    sub_line = sub_test
                                else:
                                    if sub_line:
                                        wrapped_lines.append(sub_line)
                                    sub_line = ch
                            current_line = sub_line
                        else:
                            current_line = word
                if current_line:
                    wrapped_lines.append(current_line)
            if not wrapped_lines:
                wrapped_lines = [title]

            total_h = len(wrapped_lines) * line_h + pre_gap + 2
            self._check_page(total_h + 10)
            # Re-set font after potential page break — showPage() resets canvas font to Helvetica
            self.c.setFont(font, sz)

            self.current_y -= pre_gap
            self.c.setFillColor(C_BODY)

            # Draw all lines except the last — setFont before EVERY drawString
            for line in wrapped_lines[:-1]:
                self.c.setFont(font, sz)
                self.c.drawString(x_start, self.current_y, line)
                self.current_y -= line_h

            # Last line: draw title text, dot leaders, and page number on same baseline
            last_line = wrapped_lines[-1]
            self.c.setFont(font, sz)
            self.c.setFillColor(C_BODY)
            self.c.drawString(x_start, self.current_y, last_line)
            self.c.setFont(font, sz)
            self.c.drawRightString(x_end, self.current_y, pg_str)

            # Dot leaders on last line
            last_w = self.c.stringWidth(last_line, font, sz)
            pg_w = self.c.stringWidth(pg_str, font, sz)
            dot_s = x_start + last_w + 6
            dot_e = x_end - pg_w - 6
            if dot_e > dot_s + 10:
                self.c.setFont('Gar', sz)
                self.c.setFillColor(C_GREY)
                dot_w = self.c.stringWidth('.', 'Gar', sz) + 1
                x = dot_s
                while x + dot_w <= dot_e:
                    self.c.drawString(x, self.current_y, '.')
                    x += dot_w

            self.current_y -= line_h + 2

        self.current_y -= 20
        self._ornament(self.current_y)
        self._finish_page()
        self._in_toc = False
    
    def render_chapter_opener(self, title, subtitle=''):
        """Start chapter on recto page, return with current_y set."""
        label = getattr(self, '_toc_label', None) or title
        level = getattr(self, '_toc_level', 0)
        if self.render_ornamental_chapter_opener(title, subtitle):
            return
        tpl = getattr(self, 'tpl', {})
        self._start_chapter_page()
        self.is_front_matter = False
        self._start_heading(self._heading_tag(title), title, label, level)
        
        self.chapter_count = getattr(self, 'chapter_count', 0) + 1
        self.current_chapter_title = title
        
        offset = tpl.get('chapter_start_offset', 80)
        self.current_y = PAGE_H - MARGIN_TOP - offset

        # Optional hairline rule above the title (cookbook recipe openers).
        above = tpl.get('ornament_above_title', 'none')
        if above and above != 'none':
            self._draw_accent_rule(self.current_y)
            self.current_y -= tpl.get('ornament_above_gap', 12)
        
        tw = self._tw()
        cx = self._lm() + tw / 2
        
        # Chapter number
        num_style = tpl.get('chapter_number_style', 'none')
        num_text = format_chapter_number(self.chapter_count, num_style)
        title_pos = tpl.get('chapter_title_position', 'centered')
        align_left = title_pos in ('left', 'left_below', 'left_above')
        # The number always agrees with the title: a left title takes a left
        # number, a centred title a centred one. Templates that print no title
        # keep their designed numeral position.
        num_left = align_left if title_pos != 'none' else num_style in (
            'large_sans_topleft', 'sans_medium')

        def _draw_num(text, font, size, color):
            self.c.setFont(font, size)
            self.c.setFillColor(color)
            if num_left:
                self.c.drawString(self._lm(), self.current_y, text)
            else:
                self.c.drawCentredString(cx, self.current_y, text)

        if num_text:
            num_font = cjk_aware_font(num_text, tpl.get('heading_font', 'GarB'))
            if num_style == 'large_sans_topleft':
                num_sz = tpl.get('chapter_title_size', 48)
                _draw_num(num_text, num_font, num_sz, C_BODY)
                self.current_y -= num_sz + 16
            elif num_style == 'smallcaps_spaced':
                _draw_num(num_text, num_font, 11, C_BROWN)
                self.current_y -= 20
            elif num_style == 'italic_centered':
                _draw_num(num_text, 'GarI', 16, C_BROWN)
                self.current_y -= 24
            elif num_style == 'sans_medium':
                _draw_num(num_text, 'SansB', 11, C_MID)
                self.current_y -= 22
            elif num_style == 'large_centered':
                _draw_num(num_text, 'GarB', 26, C_BROWN)
                self.current_y -= 34
            elif num_style == 'centered_caps':
                _draw_num(num_text, 'MonoB', 14, C_BODY)
                self.current_y -= 26
        
        # Chapter title
        title_font = cjk_aware_font(title, tpl.get('chapter_title_font', 'GarB'))
        title_sz = tpl.get('chapter_title_size', CH_TITLE_SZ)
        title_color = self._tpl_color('chapter_title_color', C_BODY)
        
        if title_pos != 'none' and title:
            if title_pos == 'centered_caps_spaced':
                title_text = ' '.join(title.upper())
            else:
                title_text = title
            
            title_w = self.c.stringWidth(title_text, title_font, title_sz)
            
            if title_w > tw:
                words = title_text.split()
                mid = len(words) // 2
                l1 = ' '.join(words[:mid])
                l2 = ' '.join(words[mid:])
                if title_pos in ('left', 'left_below'):
                    for tl in self._wrap(title_text, title_font, title_sz, tw):
                        self.c.setFont(title_font, title_sz)
                        self.c.setFillColor(title_color)
                        self.c.drawString(self._lm(), self.current_y, tl)
                        self.current_y -= title_sz + 4
                    self.current_y -= 4
                else:
                    self.current_y = self._ctxt_wrapped(self.current_y, l1, title_font, title_sz, C_BODY)
                    self.current_y -= 8
                    self.current_y = self._ctxt_wrapped(self.current_y, l2, title_font, title_sz, C_BODY)
                    self.current_y -= 8
            else:
                if title_pos in ('left', 'left_below'):
                    self.c.setFont(title_font, title_sz)
                    self.c.setFillColor(title_color)
                    self.c.drawString(self._lm(), self.current_y, title_text)
                    self.current_y -= title_sz + 12
                else:
                    self._ctxt(self.current_y, title_text, title_font, title_sz, title_color)
                    self.current_y -= 25
        
        # Subtitle (template-driven font, size, colour and alignment)
        sub_font = tpl.get('subtitle_font', 'GarI')
        sub_sz = tpl.get('subtitle_size', CH_SUB_SZ)
        sub_color = self._tpl_color('subtitle_color', C_BROWN)
        if subtitle and title_pos != 'none':
            sub_align = tpl.get('subtitle_align', 'left' if align_left else 'center')
            if sub_align == 'left':
                for sl in self._wrap(subtitle, sub_font, sub_sz, tw):
                    self.c.setFont(sub_font, sub_sz)
                    self.c.setFillColor(sub_color)
                    self.c.drawString(self._lm(), self.current_y, sl)
                    self.current_y -= sub_sz + 4
                self.current_y -= tpl.get('subtitle_gap_after', 12)
            else:
                sub_w = self.c.stringWidth(subtitle, sub_font, sub_sz)
                if sub_w > tw:
                    for sl in self._wrap(subtitle, sub_font, sub_sz, tw):
                        self.current_y = self._ctxt_wrapped(self.current_y, sl, sub_font, sub_sz, sub_color)
                        self.current_y -= 18
                    self.current_y -= 12
                else:
                    self.current_y = self._ctxt_wrapped(self.current_y, subtitle, sub_font, sub_sz, sub_color)
                    self.current_y -= 30
        else:
            self.current_y -= 10
        
        # Ornament below title
        ornament_style = tpl.get('ornament_below_title', 'rule')
        if ornament_style and ornament_style != 'none':
            draw_ornament(self.c, self.current_y, cx, ornament_style, C_BROWN)
            self.current_y -= 30
        
        self._end_heading(); self.arm_drop_cap()  # close the heading tag, arm the drop cap
    
    def render_chapter_end(self):
        self._check_page(50)
        self.current_y -= 15
        tpl = getattr(self, 'tpl', {})
        ornament = tpl.get('chapter_end_ornament', getattr(self, 'chapter_end_ornament', 'fleuron'))
        if ornament == 'none' or not ornament:
            pass
        elif ornament == 'divider':
            self._divider(self.current_y)
        else:
            cx = self._lm() + self._tw() / 2
            draw_ornament(self.c, self.current_y, cx, ornament, C_BROWN)
        self._finish_page()

    def render_profile(self, name, tagline, body, is_first=False, record_toc=False):
        if not is_first:
            self._check_page(80)
            self._dot_sep(self.current_y)
            self.current_y -= 22

        self._check_page(60)
        self._start_heading('H2', name)  # a bold sub-heading, not a '# ' heading

        # Name
        lm = self._lm()
        self.c.setFont('GarB', PROF_NAME_SZ)
        self.c.setFillColor(C_BODY)
        self.c.drawString(lm, self.current_y, name)
        self._end_heading()
        self.current_y -= 18

        # Tagline
        if tagline:
            tag = tagline.replace('--', '\u2013')
            self.c.setFont('GarI', PROF_TAG_SZ)
            self.c.setFillColor(C_MID)
            self.c.drawString(lm, self.current_y, tag)
            self.current_y -= 20
        else:
            self.current_y -= 6

        # Body
        for para in body:
            self._draw_content(para)

    def render_also_available(self):
        """Also available page â nod to Not Manchester."""
        self._ensure_recto()
        y = PAGE_H / 2 + 80
        
        self._ctxt(y, 'Also available from', 'Gar', 10, C_DARK)
        y -= 16
        self._ctxt(y, 'D&H Publishing International', 'GarI', 11, C_DARK)
        y -= 35
        
        # Decorative rule above title
        cx = self._lm() + self._tw() / 2
        self.c.setStrokeColor(C_BROWN)
        self.c.setLineWidth(0.5)
        self.c.line(cx - 60, y, cx + 60, y)
        y -= 30
        
        self._ctxt(y, 'NOT MANCHESTER', 'GarB', 20, C_BODY)
        y -= 26
        self._ctxt(y, 'The Proud Story of Salford', 'GarI', 13, C_BROWN)
        y -= 30
        
        # Rule below
        self.c.setStrokeColor(C_BROWN)
        self.c.setLineWidth(0.5)
        self.c.line(cx - 60, y, cx + 60, y)
        y -= 28
        
        self._ctxt(y, 'David Oldham', 'GarI', 11, C_DARK)
        y -= 35
        
        self._ctxt(y, 'www.dandhpublishing.com', 'Gar', 9.5, C_GREY)
        y -= 30
        
        self._ornament(y)
        self._finish_page()
    
    def render_back_page(self):
        self._ensure_recto()
        y = PAGE_H/2 + 20
        self._ctxt(y, 'www.dandhpublishing.com', 'GarB', 13, C_BODY); y -= 22
        self._ctxt(y, 'Salfordians who Changed the World', 'GarI', 11, C_DARK); y -= 30
        self._divider(y, 'star'); y -= 25
        self._ctxt(y, 'D&H Publishing International', 'Gar', 10, C_DARK); y -= 18
        self.c.setFont('Gar', 8.5)
        self.c.setFillColor(C_GREY)
        self.c.drawCentredString(self._lm() + self._tw() / 2, y, '\u00a9 2026 David Oldham. All rights reserved.')
        self._finish_page()


# âââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââ
# TWO-PASS BUILDER
# âââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââââ

class BookBuilder:
    def __init__(self, md_path, output_path, language='en_GB', isbn=''):
        self.md_path = md_path
        self.output_path = output_path
        self.language = language
        self.isbn = (isbn or '').strip()
        self.chapter_start = 'recto'
        self.page_offset = 0
        self.toc_entries = []
        self.toc_pages = set()
        self.toc_title = get_toc_title(language)
        self.blocks = parse_manuscript(md_path)
        for _blk in self.blocks:
            if 'body' in _blk:
                for _item in _blk['body']:
                    if _item.get('type') == 'para':
                        _item['text'] = convert_quotation_marks(_item['text'], language)
            elif _blk.get('type') == 'para':
                _blk['text'] = convert_quotation_marks(_blk['text'], language)
        # Image base directory: same folder as the manuscript
        self.image_base_dir = os.path.dirname(os.path.abspath(md_path))
    
    def _render(self, path, toc_entries=None):
        r = BookRenderer(path)
        r.page_num = int(getattr(self, 'page_offset', 0) or 0)
        r.image_base_dir = self.image_base_dir
        r.header_text = 'FROM THESE STREETS \u2013 Salfordians who Changed the World'
        r.toc_title = self.toc_title
        r.chapter_start = getattr(self, 'chapter_start', 'recto')
        first_in_ch = True
        
        for i, blk in enumerate(self.blocks):
            t = blk['type']
            
            if t == 'title_page':
                r.render_title()
            elif t == 'copyright_page':
                # blank verso
                r._new_page(suppress=True)
                r._finish_page()
                r.render_copyright(blk['lines'], isbn=self.isbn)
            elif t == 'dedication_page':
                r.render_dedication()
            elif t == 'note_on_inclusion':
                r.render_note(blk['paras'])
            elif t == 'toc':
                if toc_entries:
                    r.render_toc(toc_entries)
                else:
                    # Placeholder pages
                    r._ensure_recto()
                    r._ctxt(PAGE_H - MARGIN_TOP - 30, r.toc_title, 'GarB', 22, C_BODY)
                    r._finish_page()
                    r._new_page(suppress=True)
                    r._finish_page()
            elif t in ('chapter', 'afterword'):
                # The page number is recorded when the heading is drawn, after
                # any blank verso has been inserted.
                r._toc_label = blk['title']; r._heading_source_level = blk.get('source_level', 1)
                r._toc_level = 0
                r.render_chapter_opener(blk['title'], blk.get('subtitle', ''))
                first_in_ch = True
                for para in blk.get('intro', []):
                    r._draw_content(para)
                if t == 'afterword':
                    r.render_chapter_end()
            elif t == 'profile':
                r.render_profile(blk['name'], blk.get('tagline',''),
                                blk.get('body',[]), is_first=first_in_ch,
                                record_toc=True)
                first_in_ch = False
                
                # Check if next block starts a new chapter or afterword
                if i+1 < len(self.blocks):
                    nt = self.blocks[i+1]['type']
                    if nt in ('chapter', 'afterword'):
                        r.render_chapter_end()
                elif i == len(self.blocks) - 1:
                    r.render_chapter_end()
        
        r.render_also_available()
        r.render_back_page()
        r.c.save(); self._last_pdf_headings = list(getattr(r, 'pdf_headings', []))
        self._last_image_log = r.image_log; self.toc_pages = set(r._toc_pages); self.toc_entries = r.toc_entries
        return r.toc_entries
    
    def build(self):
        # Lay out the whole book, collect the real page numbers, write the
        # contents, then lay out again until no page number changes.
        toc = None
        entries = []
        settled = False
        for attempt in range(1, 6):
            tmp = self.output_path.replace('.pdf', f'_p{attempt}.pdf')
            if toc is None:
                print(f"Pass {attempt}: Collecting page numbers...")
            else:
                print(f"Pass {attempt}: Rendering with contents...")
            entries = self._render(tmp, toc)
            print(f"  {len(entries)} TOC entries, last page ~{entries[-1][1] if entries else '?'}")
            if toc is not None and entries == toc:
                os.replace(tmp, self.output_path)
                settled = True
                break
            toc = entries
            if os.path.exists(tmp):
                os.remove(tmp)
        if not settled:
            raise RuntimeError(
                "Contents page numbers did not settle after five passes: "
                + ", ".join(f"'{e[0]}' on page {e[1]}" for e in entries))
        self.toc_entries = entries
        # Set TrimBox
        self._set_trimbox()
        problems = verify_toc_pages(self.output_path, entries, self.toc_pages, offset=-int(getattr(self, 'page_offset', 0) or 0))
        if problems:
            raise RuntimeError("Contents check failed: " + format_toc_problems(problems))
        
        # Print image log
        if self._last_image_log:
            print(f"\nIMAGES")
            print(f"------")
            placed = 0
            warnings = 0
            errors = 0
            for fname, page, hint, dpi, status in self._last_image_log:
                if status == 'OK':
                    print(f"  {fname:40s} placed p.{page} ({hint} width, {dpi} DPI) â")
                    placed += 1
                elif status == 'LOW RES':
                    print(f"  {fname:40s} placed p.{page} ({hint} width, {dpi} DPI) â  LOW RES")
                    placed += 1
                    warnings += 1
                else:
                    print(f"  {fname:40s} {status} â")
                    errors += 1
            print(f"\n  Total images: {len(self._last_image_log)}")
            print(f"  Placed: {placed}")
            if warnings:
                print(f"  Warnings: {warnings} (low resolution)")
            if errors:
                print(f"  Errors: {errors}")
        
        print(f"\nDone: {self.output_path}")
    
    def _set_trimbox(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import ArrayObject, FloatObject, NameObject
        
        reader = PdfReader(self.output_path)
        # Use clone_from to preserve font embedding from the original ReportLab PDF.
        writer = PdfWriter(clone_from=reader)
        strip_link_annotations(writer)
        for page in writer.pages:
            page[NameObject('/TrimBox')] = ArrayObject([FloatObject(0), FloatObject(0), FloatObject(PAGE_W), FloatObject(PAGE_H)])
        writer.add_metadata({'/Title': getattr(self, 'title', 'Untitled'), '/Author': getattr(self, 'author', 'Unknown'),
            '/Creator': 'Layout Perfect Typesetting Engine', '/Producer': 'ReportLab + pypdf'})
        from pdf_structure import apply_heading_structure, check_heading_counts
        apply_heading_structure(writer, getattr(self, '_last_pdf_headings', []), getattr(self, 'language', 'en_GB'))
        with open(self.output_path, 'wb') as f:
            writer.write(f)
        self.heading_warning = check_heading_counts(self.output_path, getattr(self, 'md_path', ''))
        if self.heading_warning: print(self.heading_warning)


# ═══════════════════════════════════════════════════════════════════════════
# CONTENTS CHECK + BLANK LAST PAGE
# ═══════════════════════════════════════════════════════════════════════════

def _norm_for_match(text):
    """Whitespace-free, case-folded text, so wrapped headings still match."""
    return re.sub(r'\s+', '', str(text or '')).casefold()


def _pdf_page_texts(pdf_path):
    from pypdf import PdfReader
    reader = PdfReader(pdf_path)
    return [(page.extract_text() or '') for page in reader.pages]


def verify_toc_pages(pdf_path, entries, toc_pages=None, offset=0):
    """Confirm every contents entry's heading really is on the page listed.

    Returns a list of {entry, listed_page, found_page}; empty when every entry
    matches. Wrapped headings are matched with all whitespace removed, so a
    title that runs over two lines is still found.
    """
    if not entries:
        return []
    pages = _pdf_page_texts(pdf_path)
    norm_pages = [_norm_for_match(t) for t in pages]
    if not any(norm_pages):
        print('Contents check skipped: no text could be extracted from the PDF.')
        return []
    skip = set((p + offset) for p in (toc_pages or []))
    problems = []
    for label, page, level in entries:
        candidates = [label]
        if ': ' in str(label):
            candidates.append(str(label).split(': ', 1)[0])
        needles = [n for n in (_norm_for_match(c) for c in candidates) if n]

        def present(haystack, needles=needles):
            return any(n in haystack for n in needles)

        idx = int(page) - 1 + offset
        if 0 <= idx < len(norm_pages) and present(norm_pages[idx]):
            continue
        found = None
        for i, hay in enumerate(norm_pages):
            if (i + 1) in skip:
                continue
            if present(hay):
                found = i + 1 - offset
                break
        problems.append({'entry': label, 'listed_page': page, 'found_page': found})
    return problems


def format_toc_problems(problems):
    parts = []
    for problem in problems:
        found = f"page {problem['found_page']}" if problem['found_page'] else 'no page'
        parts.append(f"'{problem['entry']}' is listed on page {problem['listed_page']} "
                     f"but the heading is on {found}")
    return '; '.join(parts)


def _page_has_content(page):
    """True when a page carries text, an image or a drawing — not just the
    ReportLab text-object preamble every page starts with."""
    try:
        if (page.extract_text() or '').strip():
            return True
    except Exception:
        pass
    try:
        res = page.get('/Resources')
        res = res.get_object() if hasattr(res, 'get_object') else res
        if res:
            xobj = res.get('/XObject')
            xobj = xobj.get_object() if hasattr(xobj, 'get_object') else xobj
            if xobj and len(xobj) > 0:
                return True
    except Exception:
        pass
    try:
        contents = page.get_contents()
        raw = contents.get_data() if contents is not None else b''
        ops = raw.decode('latin-1', 'ignore')
        ops = re.sub(r'BT.*?ET', ' ', ops, flags=re.S)
        if re.search(r'(?:^|\s)(re|Do)(?:\s|$)', ops):
            return True
        if re.search(r'[\d.]\s+(?:l|m)(?:\s|$)', ops):
            return True
        if re.search(r'(?:^|\s)(S|f|f\*|B|b)(?:\s|$)', ops):
            return True
    except Exception:
        pass
    return False


def ensure_blank_last_page(pdf_path, page_w, page_h):
    """Make the last page truly blank and the page count even.

    Odd count  -> add one blank page.
    Even count -> add two blank pages when the last page has any content;
                  add nothing when the last page is already completely blank.
    Returns (final_page_count, pages_added).
    """
    from pypdf import PdfReader, PdfWriter
    reader = PdfReader(pdf_path)
    writer = PdfWriter(clone_from=reader)
    count = len(writer.pages)
    if count % 2 == 1:
        writer.add_blank_page(width=page_w, height=page_h)
        added = 1
    elif _page_has_content(writer.pages[-1]):
        writer.add_blank_page(width=page_w, height=page_h)
        writer.add_blank_page(width=page_w, height=page_h)
        added = 2
    else:
        added = 0
    if added:
        with open(pdf_path, 'wb') as handle:
            writer.write(handle)
    return count + added, added


if __name__ == '__main__':
    builder = BookBuilder(
        '/mnt/user-data/uploads/From_These_Streets_-_Revised_Manuscript.md',
        '/mnt/user-data/outputs/From_These_Streets_PRINT.pdf'
    )
    builder.build()