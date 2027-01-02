"""Пошкоджені й дивні книги: жодних аварій, зрозумілі повідомлення українською, терпимість до типових вад."""
import os
import re
import zipfile

import pytest

import book_loader as bl

CONT = ('<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
        '<rootfile full-path="%s" media-type="application/oebps-package+xml"/></rootfiles></container>')
OPF = ('<package xmlns="http://www.idpf.org/2007/opf"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
       '<dc:title>T</dc:title></metadata><manifest>%s</manifest><spine%s>%s</spine></package>')
ITEM = '<item id="c" href="c.xhtml" media-type="application/xhtml+xml"/>'
FB = ('<?xml version="1.0" encoding="%s"?><FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0">'
      '<description><title-info><book-title>Т</book-title></title-info></description><body>%s</body>%s</FictionBook>')
SEC = '<section><p>Привіт, світе</p></section>'


def good(**over):
    files = {'META-INF/container.xml': CONT % 'o.opf', 'o.opf': OPF % (ITEM, '', '<itemref idref="c"/>'),
             'c.xhtml': '<html><body><p>Привіт, світе</p></body></html>'}
    files.update(over)
    return {k: v for k, v in files.items() if v is not None}


def make_zip(tmp_path, name, files, mode=zipfile.ZIP_DEFLATED):
    p = tmp_path / name
    with zipfile.ZipFile(p, 'w', mode) as z:
        for k, v in files.items():
            z.writestr(k, v)
    return str(p)


def raw(tmp_path, name, data):
    p = tmp_path / name
    p.write_bytes(data)
    return str(p)


def text_of(book):
    return ' '.join(str(b) for b in book.blocks)


# ---------- помилки: ValueError зі зрозумілим українським текстом

def _bad_epub(tmp_path):
    good_bytes = open(make_zip(tmp_path, 'g.epub', good()), 'rb').read()
    return {
        'порожній файл': (raw(tmp_path, 'a.epub', b''), 'пошкоджений'),
        'не архів': (raw(tmp_path, 'b.epub', b'not a zip at all'), 'пошкоджений'),
        'обрізаний архів': (raw(tmp_path, 'c.epub', good_bytes[:60]), 'пошкоджений'),
        'порожній архів': (make_zip(tmp_path, 'd.epub', {}), 'немає потрібного файлу'),
        'без container.xml': (make_zip(tmp_path, 'e.epub', good(**{'META-INF/container.xml': None})),
                              'немає потрібного файлу'),
        'container.xml зіпсований': (make_zip(tmp_path, 'f.epub', good(**{'META-INF/container.xml': '<container>'})),
                                     'некоректний XML'),
        'container.xml без rootfile': (make_zip(tmp_path, 'g2.epub', good(**{'META-INF/container.xml': CONT % ''
                                                                              .replace('full-path=""', '')})),
                                       'Некоректний EPUB'),
        'OPF відсутній': (make_zip(tmp_path, 'h.epub', good(**{'o.opf': None})), 'немає потрібного файлу'),
        'OPF зіпсований': (make_zip(tmp_path, 'i.epub', good(**{'o.opf': '<package><manifest>'})), 'некоректний XML'),
        'OPF порожній': (make_zip(tmp_path, 'j.epub', good(**{'o.opf': ''})), 'некоректний XML'),
        'шлях до OPF — тека': (make_zip(tmp_path, 'k.epub', good(**{'META-INF/container.xml': CONT % 'META-INF/'})),
                               'немає потрібного файлу'),
        'spine без розділів': (make_zip(tmp_path, 'l.epub', good(**{'o.opf': OPF % ('', '', '<itemref idref="x"/>')})),
                               'немає тексту|знайти текст'),
        'розділ відсутній': (make_zip(tmp_path, 'm.epub', good(**{'c.xhtml': None})), 'знайти текст'),
        'розділ порожній': (make_zip(tmp_path, 'n.epub', good(**{'c.xhtml': ''})), 'знайти текст'),
    }


def test_broken_epubs_give_clear_errors(tmp_path):
    for label, (path, expect) in _bad_epub(tmp_path).items():
        with pytest.raises(ValueError) as ei:
            bl.load_book(path)
        msg = str(ei.value)
        assert re.search('[а-яіїєґА-Я]', msg), (label, msg)                     # українською
        assert re.search(expect, msg), (label, msg)


def test_encrypted_zip_entries_reported(tmp_path):
    p = bytearray(open(make_zip(tmp_path, 'g.epub', good()), 'rb').read())
    for sig, off in ((b'PK\x03\x04', 6), (b'PK\x01\x02', 8)):                     # прапор «зашифровано»
        i = p.find(sig)
        while i != -1:
            p[i + off] |= 1
            i = p.find(sig, i + 1)
    with pytest.raises(ValueError, match='зашифрована'):
        bl.load_book(raw(tmp_path, 'enc.epub', bytes(p)))


def test_broken_fb2_give_clear_errors(tmp_path):
    cases = {
        'порожній': b'',
        'не XML': b'hello world',
        'зіпсований тег': (FB % ('utf-8', '<section><p>Привіт</section>', '')).encode(),
        'обірваний': (FB % ('utf-8', SEC, '')).encode()[:200],
    }
    for label, data in cases.items():
        with pytest.raises(ValueError, match='некоректний XML'):
            bl.load_book(raw(tmp_path, label.replace(' ', '_') + '.fb2', data))
    with pytest.raises(ValueError, match='знайти текст'):
        bl.load_book(raw(tmp_path, 'nobody.fb2', (FB % ('utf-8', '', '')).encode()))


def test_fb2_too_deep_nesting_is_reported_not_crash(tmp_path):
    data = (FB % ('utf-8', '<section>' * 3000 + '<p>x</p>' + '</section>' * 3000, '')).encode()
    with pytest.raises(ValueError, match='надто складна'):
        bl.load_book(raw(tmp_path, 'deep.fb2', data))


def test_fb2_zip_edge_cases(tmp_path):
    for label, files, expect in (('порожній', {}, 'немає .fb2'),
                                 ('без fb2', {'readme.txt': 'hi'}, 'немає .fb2'),
                                 ('зіпсований fb2', {'b.fb2': '<FictionBook><body><p>'}, 'некоректний XML')):
        with pytest.raises(ValueError, match=expect):
            bl.load_book(make_zip(tmp_path, label.replace(' ', '_') + '.zip', files))
    with pytest.raises(ValueError, match='пошкоджений'):
        bl.load_book(raw(tmp_path, 'junk.zip', b'junk'))
    ok = bl.load_book(make_zip(tmp_path, 'ok.zip', {'b.fb2': FB % ('utf-8', SEC, '')}))
    assert 'Привіт' in text_of(ok)


def test_wrong_extension_rejected(tmp_path):
    with pytest.raises(ValueError, match='лише EPUB та FB2'):
        bl.load_book(raw(tmp_path, 'x.txt', b'hi'))


# ---------- терпимість: книга відкривається попри вади

def test_fb2_tolerates_wrong_declared_encoding(tmp_path):
    data = (FB % ('windows-1251', SEC, '')).encode('utf-8')                         # декларація бреше
    assert 'Привіт, світе' in text_of(bl.load_book(raw(tmp_path, 'a.fb2', data)))
    data = (FB % ('windows-1251', SEC, '')).encode('cp1251')                        # чесна windows-1251
    assert 'Привіт, світе' in text_of(bl.load_book(raw(tmp_path, 'b.fb2', data)))


def test_fb2_tolerates_control_chars_and_bom(tmp_path):
    data = (FB % ('utf-8', '<section><p>Привіт\x00, \x0bсвіте</p></section>', '')).encode()
    assert 'Привіт' in text_of(bl.load_book(raw(tmp_path, 'nul.fb2', data)))
    data = b'\xef\xbb\xbf' + (FB % ('utf-8', SEC, '')).encode()
    assert 'Привіт' in text_of(bl.load_book(raw(tmp_path, 'bom.fb2', data)))


def test_fb2_unknown_declared_encoding_falls_back(tmp_path):
    data = (FB % ('klingon', SEC, '')).encode()
    assert 'Привіт' in text_of(bl.load_book(raw(tmp_path, 'k.fb2', data)))


def test_fb2_entity_bomb_is_harmless(tmp_path):
    bomb = ('<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">'
            '<!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;"><!ENTITY d "&c;&c;&c;&c;&c;&c;&c;&c;&c;&c;">]>'
            '<FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0"><body><section>'
            '<p>&d;&d;&d;</p></section></body></FictionBook>')
    try:
        bl.load_book(raw(tmp_path, 'bomb.fb2', bomb.encode()))
    except ValueError:
        pass                                                                         # відмова теж припустима


def test_fb2_bad_or_missing_images_do_not_break_book(tmp_path):
    ns = 'xmlns:xlink="http://www.w3.org/1999/xlink"'
    body = '<section><p>Привіт</p><image xlink:href="#zzz" %s/><image xlink:href="#a" %s/></section>' % (ns, ns)
    tail = '<binary id="a" content-type="image/png">!!!не base64!!!</binary>'
    book = bl.load_book(raw(tmp_path, 'img.fb2', (FB % ('utf-8', body, tail)).encode()), str(tmp_path / 'cache'))
    assert 'Привіт' in text_of(book)


def test_epub_images_missing_corrupt_or_escaping(tmp_path):
    html = ('<html><body><p>Текст</p><img src="nope.png"/><img src="a.png"/><img src="../../../etc/passwd"/>'
            '<img src="data:image/png;base64,AAAA"/><p>Ще текст</p></body></html>')
    path = make_zip(tmp_path, 'i.epub', good(**{'c.xhtml': html, 'a.png': b'\x89PNG not really'}))
    cache = tmp_path / 'cache'
    book = bl.load_book(path, str(cache))
    assert 'Текст' in text_of(book) and 'Ще текст' in text_of(book)
    written = [os.path.join(r, f) for r, _d, fs in os.walk(tmp_path) for f in fs]
    assert not any('passwd' in w for w in written)                                    # поза кешем нічого не пишеться


def test_epub_missing_cover_toc_and_nav(tmp_path):
    opf = ('<package xmlns="http://www.idpf.org/2007/opf"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
           '<dc:title>T</dc:title><meta name="cover" content="cv"/></metadata><manifest>%s'
           '<item id="cv" href="cover.jpg" media-type="image/jpeg"/>'
           '<item id="n" href="toc.ncx" media-type="application/x-dtbncx+xml"/>'
           '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/></manifest>'
           '<spine toc="n"><itemref idref="c"/></spine></package>') % ITEM
    files = good(**{'o.opf': opf, 'toc.ncx': '<ncx><navMap><navPoint', 'nav.xhtml': '<nav><ol><li><a href="c.xhtml"'})
    assert 'Привіт' in text_of(bl.load_book(make_zip(tmp_path, 'm.epub', files)))


def test_epub_broken_chapter_html_and_binary_garbage(tmp_path):
    garbage = b'\xff\xfe\x00\x01\x80\x81<p>' + 'Привіт'.encode()
    for i, html in enumerate(('<html><body><p>Привіт<p><b>x</i></body', garbage)):
        book = bl.load_book(make_zip(tmp_path, 'h%d.epub' % i, good(**{'c.xhtml': html})))
        assert book.blocks


def test_epub_zip_edge_cases(tmp_path):
    # пробіл у імені файлу (%20 в href), дивні імена записів, однакові імена
    files = {'META-INF/container.xml': CONT % 'OEBPS/o.opf',
             'OEBPS/o.opf': OPF % (ITEM.replace('c.xhtml', 'ch%201.xhtml'), '', '<itemref idref="c"/>'),
             'OEBPS/ch 1.xhtml': '<html><body><p>Пробіл в імені</p></body></html>',
             '../evil.txt': 'x', '/abs/path.txt': 'y', 'a\\b.txt': 'z'}
    assert 'Пробіл в імені' in text_of(bl.load_book(make_zip(tmp_path, 'w.epub', files)))
    p = tmp_path / 'dup.epub'
    with pytest.warns(UserWarning, match='Duplicate name'):
        with zipfile.ZipFile(p, 'w') as z:
            for k, v in good().items():
                z.writestr(k, v)
            z.writestr('c.xhtml', '<html><body><p>Друга версія</p></body></html>')
    assert bl.load_book(str(p)).blocks


def test_epub_chapter_with_bad_crc_is_skipped(tmp_path):
    files = good(**{'o.opf': OPF % (ITEM + ITEM.replace('"c"', '"d"').replace('c.xhtml', 'd.xhtml'), '',
                                    '<itemref idref="c"/><itemref idref="d"/>'),
                    'd.xhtml': '<html><body><p>Другий розділ</p></body></html>'})
    data = bytearray(open(make_zip(tmp_path, 'g.epub', files, zipfile.ZIP_STORED), 'rb').read())
    data[data.find('Привіт'.encode())] ^= 0xFF                                       # псуємо перший розділ
    book = bl.load_book(raw(tmp_path, 'crc.epub', bytes(data)))
    assert 'Другий розділ' in text_of(book)                                           # решта книги читається
