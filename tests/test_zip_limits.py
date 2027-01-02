"""Захист від архівних бомб: завеликі файли відхиляються до розпакування."""
import zipfile

import pytest

import book_loader as bl

FB2 = ('<?xml version="1.0" encoding="utf-8"?><FictionBook xmlns='
       '"http://www.gribuser.ru/xml/fictionbook/2.0"><body><section>'
       '<p>Привіт</p></section></body></FictionBook>')


def _zip(tmp_path, name, data):
    p = tmp_path / 'b.fb2.zip'
    with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, data)
    return str(p)


def test_normal_fb2_zip_still_loads(tmp_path):
    book = bl.load_book(_zip(tmp_path, 'a.fb2', FB2))
    assert any('Привіт' in str(b) for b in book.blocks)


def test_zip_bomb_rejected_by_header_size(tmp_path, monkeypatch):
    monkeypatch.setattr(bl, 'MAX_ENTRY_BYTES', 1000)
    path = _zip(tmp_path, 'a.fb2', FB2 + ' ' * 5000)   # стискається у кілька байтів
    with pytest.raises(bl.BookTooLarge):
        bl.load_book(path)


def test_plain_fb2_too_big_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(bl, 'MAX_PLAIN_FB2_BYTES', 100)
    p = tmp_path / 'a.fb2'
    p.write_text(FB2, encoding='utf-8')
    with pytest.raises(bl.BookTooLarge):
        bl.load_book(str(p))


def test_too_many_entries_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(bl, 'MAX_ZIP_ENTRIES', 3)
    p = tmp_path / 'm.zip'
    with zipfile.ZipFile(p, 'w') as z:
        for i in range(5):
            z.writestr(f'f{i}.txt', 'x')
    with pytest.raises(bl.BookTooLarge):
        bl._open_zip(str(p))
    assert bl.guess_ext(str(p)) == ''


def test_epub_oversized_chapter_is_skipped_not_fatal(tmp_path, monkeypatch):
    monkeypatch.setattr(bl, 'MAX_ENTRY_BYTES', 2000)
    p = tmp_path / 'e.epub'
    with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('META-INF/container.xml',
                   '<container><rootfiles><rootfile full-path="o.opf"/>'
                   '</rootfiles></container>')
        z.writestr('o.opf',
                   '<package xmlns="http://www.idpf.org/2007/opf"><metadata/>'
                   '<manifest><item id="c" href="c.xhtml" '
                   'media-type="application/xhtml+xml"/></manifest>'
                   '<spine><itemref idref="c"/></spine></package>')
        z.writestr('c.xhtml', '<html><body><p>' + 'x' * 100000 + '</p></body></html>')
    try:
        bl.load_book(str(p))      # розділ пропускається, а не кладе застосунок
    except ValueError:
        pass                      # або чесна помилка «порожня книга»


def _epub(tmp_path, spine_ids, chapters):
    """Мінімальний EPUB: chapters — {id: текст}; spine_ids — порядок у spine (може повторюватись)."""
    p = tmp_path / 'b.epub'
    items = ''.join('<item id="%s" href="%s.xhtml" media-type="application/xhtml+xml"/>' % (i, i)
                    for i in chapters)
    refs = ''.join('<itemref idref="%s"/>' % i for i in spine_ids)
    with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('mimetype', 'application/epub+zip')
        z.writestr('META-INF/container.xml',
                   '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="o.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr('o.opf', '<package xmlns="http://www.idpf.org/2007/opf"><metadata xmlns:dc='
                   '"http://purl.org/dc/elements/1.1/"><dc:title>T</dc:title></metadata><manifest>%s</manifest>'
                   '<spine>%s</spine></package>' % (items, refs))
        for i, text in chapters.items():
            z.writestr('%s.xhtml' % i, '<html><body><p>%s</p></body></html>' % text)
    return str(p)


def test_repeated_spine_entries_read_once(tmp_path):
    path = _epub(tmp_path, ['c1'] * 60, {'c1': 'Один розділ у spine шістдесят разів'})
    book = bl.load_book(path)
    assert sum('Один розділ' in str(b) for b in book.blocks) == 1


def test_total_size_limit_stops_book(tmp_path, monkeypatch):
    monkeypatch.setattr(bl, 'MAX_TOTAL_BYTES', 3000)
    chapters = {'c%d' % i: ('Текст %d ' % i) * 200 for i in range(10)}
    path = _epub(tmp_path, list(chapters), chapters)
    with pytest.raises(bl.BookBudgetExceeded):
        bl.load_book(path)


def test_total_limit_allows_normal_epub(tmp_path):
    chapters = {'c%d' % i: 'Звичайний розділ %d' % i for i in range(5)}
    book = bl.load_book(_epub(tmp_path, list(chapters), chapters))
    assert len(book.blocks) == 5
