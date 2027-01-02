import pytest
from conftest import CHAPTERS

from book_loader import load_book


def test_fb2_metadata_and_chapters(fb2_path):
    book = load_book(fb2_path)
    assert book.title == "Нічна пошта"
    assert "Верес" in book.author
    assert [title for title, _ in book.chapters] == CHAPTERS


def test_epub_chapter_names_come_from_toc(epub_path):
    book = load_book(epub_path)
    assert book.title == "Нічна пошта"
    assert [title for title, _ in book.chapters] == CHAPTERS


def test_chapter_indexes_point_at_blocks(epub_path):
    book = load_book(epub_path)
    for _title, idx in book.chapters:
        assert 0 <= idx < len(book.blocks)


def test_unknown_format_is_rejected(tmp_path):
    path = tmp_path / "book.txt"
    path.write_text("текст", encoding="utf-8")
    with pytest.raises(ValueError):
        load_book(str(path))


def test_fb2_tables_are_not_lost(tmp_path):
    xml = ('<?xml version="1.0" encoding="utf-8"?><FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0">'
           '<description><title-info><book-title>Т</book-title></title-info></description><body><section>'
           '<p>Перед таблицею</p><table><tr><th>Назва</th><th>Ціна</th></tr>'
           '<tr><td>Яблука</td><td>12</td></tr><tr><td>Груші</td><td></td></tr></table>'
           '<p>Після таблиці</p></section></body></FictionBook>')
    p = tmp_path / 't.fb2'
    p.write_text(xml, encoding='utf-8')
    import book_loader
    texts = [t for k, t in book_loader.load_book(str(p)).blocks if k == 'p']
    assert texts == ['Перед таблицею', 'Назва | Ціна', 'Яблука | 12', 'Груші', 'Після таблиці']


def test_decode_html_encodings():
    import book_loader as bl
    txt = '<?xml version="1.0" encoding="%s"?><html><body><p>Привіт, світе</p></body></html>'
    assert 'Привіт' in bl._decode_html((txt % 'utf-8').encode('utf-8'))
    assert 'Привіт' in bl._decode_html(b'\xef\xbb\xbf' + (txt % 'utf-8').encode('utf-8'))
    assert 'Привіт' in bl._decode_html((txt % 'utf-16').encode('utf-16'))              # з BOM
    assert 'Привіт' in bl._decode_html((txt % 'utf-16').encode('utf-16-le'))           # без BOM
    assert 'Привіт' in bl._decode_html((txt % 'utf-16').encode('utf-16-be'))
    assert 'Привіт' in bl._decode_html((txt % 'windows-1251').encode('cp1251'))
    meta = '<html><head><meta charset="windows-1251"></head><body><p>Привіт</p></body></html>'
    assert 'Привіт' in bl._decode_html(meta.encode('cp1251'))
    assert 'Привіт' in bl._decode_html((txt % 'nonsense').encode('utf-8'))             # невідоме — UTF-8


def test_epub_in_utf16_opens(tmp_path):
    import zipfile

    import book_loader as bl
    p = tmp_path / 'u16.epub'
    with zipfile.ZipFile(p, 'w') as z:
        z.writestr('META-INF/container.xml',
                   '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="o.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr('o.opf', '<package xmlns="http://www.idpf.org/2007/opf"><manifest>'
                   '<item id="c" href="c.xhtml" media-type="application/xhtml+xml"/></manifest>'
                   '<spine><itemref idref="c"/></spine></package>')
        z.writestr('c.xhtml', '<?xml version="1.0" encoding="UTF-16"?><html><body><p>Привіт, світе</p></body></html>'
                   .encode('utf-16'))
    book = bl.load_book(str(p))
    assert any('Привіт, світе' in str(b) for b in book.blocks)
