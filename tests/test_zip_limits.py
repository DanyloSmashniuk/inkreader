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
