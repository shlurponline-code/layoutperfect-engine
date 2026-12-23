"""PDF heading structure: bookmarks, H1/H2 tags and the heading-count check.

The source manuscript's '# ' headings are the only section structure:

* each '# ' heading gets one PDF bookmark (exact heading text, source order)
  and an H1 tag in the PDF structure tree;
* a bold sub-heading (**text**) gets an H2 tag;
* no other text is tagged.

The contents page is built from the same '# ' headings, so bookmarks, tags,
contents and the source agree.
"""

import re


def source_h1_headings(md_path):
    """Every '# ' heading in the source manuscript, in order, as written."""
    out = []
    try:
        with open(md_path, 'r', encoding='utf-8') as handle:
            lines = handle.read().split('\n')
    except Exception:
        return out
    # A leading YAML front-matter block is metadata, not headings.
    start = 0
    if lines and lines[0].strip() == '---':
        for j in range(1, len(lines)):
            if lines[j].strip() in ('---', '...'):
                start = j + 1
                break
    for line in lines[start:]:
        s = line.strip()
        if s.startswith('# ') and not s.startswith('##'):
            title = s[2:].strip()
            if title:
                out.append(title)
    return out


def _page_references(writer):
    """Indirect references to the pages of a PdfWriter, in page order."""
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject
    refs = []
    root = writer._root_object.get('/Pages')
    if root is None:
        return refs

    def walk(node):
        ref = node if isinstance(node, IndirectObject) else getattr(node, 'indirect_reference', None)
        try:
            obj = node.get_object() if hasattr(node, 'get_object') else node
        except Exception:
            return
        if not isinstance(obj, DictionaryObject):
            return
        kids = obj.get('/Kids')
        if kids is not None:
            kids = kids.get_object() if hasattr(kids, 'get_object') else kids
            if isinstance(kids, ArrayObject):
                for kid in kids:
                    walk(kid)
                return
        refs.append(ref)

    walk(root)
    return refs


def apply_heading_structure(writer, headings, language='en_GB'):
    """Write the PDF structure tree for the heading marked content already in
    the page streams (BDC ... EMC with /H1 or /H2 and an MCID)."""
    items = [h for h in (headings or []) if h.get('page') and h.get('tag') in ('H1', 'H2')]
    if not items:
        return False
    from pypdf.generic import (ArrayObject, BooleanObject, DictionaryObject,
                               NameObject, NumberObject, TextStringObject)

    pages = list(writer.pages)
    page_refs = _page_references(writer)
    by_page = {}
    for h in items:
        idx = int(h['page']) - 1
        if idx < 0 or idx >= len(pages):
            continue
        by_page.setdefault(idx, []).append(h)
    if not by_page:
        return False

    struct_root = DictionaryObject()
    struct_root[NameObject('/Type')] = NameObject('/StructTreeRoot')
    root_ref = writer._add_object(struct_root)

    doc_elem = DictionaryObject()
    doc_elem[NameObject('/Type')] = NameObject('/StructElem')
    doc_elem[NameObject('/S')] = NameObject('/Document')
    doc_elem[NameObject('/P')] = root_ref
    doc_ref = writer._add_object(doc_elem)

    kids = ArrayObject()
    nums = ArrayObject()
    for idx in sorted(by_page):
        page = pages[idx]
        page_ref = page_refs[idx] if idx < len(page_refs) else getattr(page, 'indirect_reference', None)
        elems = ArrayObject()
        for h in sorted(by_page[idx], key=lambda x: int(x.get('mcid', 0))):
            elem = DictionaryObject()
            elem[NameObject('/Type')] = NameObject('/StructElem')
            elem[NameObject('/S')] = NameObject('/' + str(h.get('tag')))
            elem[NameObject('/P')] = doc_ref
            if page_ref is not None:
                elem[NameObject('/Pg')] = page_ref
            elem[NameObject('/K')] = NumberObject(int(h.get('mcid', 0)))
            text = str(h.get('text') or '').strip()
            if text:
                try:
                    elem[NameObject('/T')] = TextStringObject(text)
                except Exception:
                    pass
            elem_ref = writer._add_object(elem)
            kids.append(elem_ref)
            elems.append(elem_ref)
        page[NameObject('/StructParents')] = NumberObject(idx)
        nums.append(NumberObject(idx))
        nums.append(elems)

    doc_elem[NameObject('/K')] = kids
    struct_root[NameObject('/K')] = ArrayObject([doc_ref])
    parent_tree = DictionaryObject()
    parent_tree[NameObject('/Nums')] = nums
    struct_root[NameObject('/ParentTree')] = writer._add_object(parent_tree)
    struct_root[NameObject('/ParentTreeNextKey')] = NumberObject(max(by_page) + 1)

    root = writer._root_object
    root[NameObject('/StructTreeRoot')] = root_ref
    mark_info = DictionaryObject()
    mark_info[NameObject('/Marked')] = BooleanObject(True)
    root[NameObject('/MarkInfo')] = mark_info
    try:
        root[NameObject('/Lang')] = TextStringObject(str(language or 'en_GB').replace('_', '-'))
    except Exception:
        pass
    return True


def count_pdf_headings(pdf_path):
    """Count the H1 / H2 tags in the PDF's structure tree."""
    counts = {'H1': 0, 'H2': 0}
    try:
        from pypdf import PdfReader
        from pypdf.generic import ArrayObject, DictionaryObject
        reader = PdfReader(pdf_path)
        root = reader.trailer['/Root']
        struct = root.get('/StructTreeRoot')
        if struct is None:
            return counts

        def resolve(obj):
            try:
                return obj.get_object() if hasattr(obj, 'get_object') else obj
            except Exception:
                return None

        def walk(node):
            node = resolve(node)
            if isinstance(node, ArrayObject):
                for kid in node:
                    walk(kid)
                return
            if not isinstance(node, DictionaryObject):
                return
            s = str(node.get('/S') or '')
            if s and not s.startswith('/'):
                s = '/' + s
            if s in counts:
                counts[s] += 1
            if '/K' in node:
                walk(node.get('/K'))

        walk(resolve(struct).get('/K'))
    except Exception as exc:
        print('Heading count check skipped: %s' % exc)
    return counts


def check_heading_counts(pdf_path, md_path):
    """The PDF must carry exactly one H1 tag per '# ' heading in the source."""
    source = source_h1_headings(md_path)
    counts = count_pdf_headings(pdf_path)
    if counts['H1'] != len(source):
        return 'PDF heading count (%d) does not match source heading count (%d).' % (
            counts['H1'], len(source))
    return ''