"""Пошук по тексту книги (без Kivy)."""
import search

BLOCKS = [
    ('h', 'Нічний потяг'),
    ('p', 'Станція називалася Вишневе, хоча жодного вишневого дерева Марта там не побачила.'),
    ('i', 'вишневе.png'),
    ('p', 'Поштова контора містилася в приміщенні\nколишньої водокачки.'),
]


def test_case_insensitive_and_offsets():
    hits, cut = search.find(BLOCKS, 'ВИШНЕВ')
    assert not cut
    text = BLOCKS[1][1].lower()
    assert [(h['b'], h['o']) for h in hits] == [(1, text.find('вишнев')), (1, text.rfind('вишнев'))]
    assert hits[0]['m'] == 'Вишневе'          # збіг у слові: показуємо слово цілим
    assert hits[1]['m'] == 'вишневого'


def test_skips_non_text_blocks():
    hits, _ = search.find(BLOCKS, 'png')
    assert hits == []


def test_short_or_empty_query():
    assert search.find(BLOCKS, 'в') == ([], False)
    assert search.find(BLOCKS, '   ') == ([], False)


def test_whitespace_and_line_breaks_match():
    hits, _ = search.find(BLOCKS, 'приміщенні колишньої')
    assert len(hits) == 1 and hits[0]['b'] == 3
    assert '\n' not in hits[0]['m'] + hits[0]['pre'] + hits[0]['post']


def test_regex_chars_are_literal():
    assert search.find([('p', 'ціна (грн.) 5+5')], '(грн.)')[0]
    assert search.find([('p', 'ціна (грн.) 5+5')], '5+5')[0]
    assert search.find([('p', 'абвгд')], 'а.в')[0] == []


def test_context_is_trimmed_with_ellipses():
    text = 'слово ' * 30 + 'ШУКАНЕ' + ' слово' * 30
    h = search.find([('p', text)], 'шукане')[0][0]
    assert h['pre'].startswith('…') and h['post'].endswith('…')
    assert len(h['pre']) <= search.CTX_BEFORE + 1 and len(h['post']) <= search.CTX_AFTER + 1


def test_limit_truncates():
    hits, cut = search.find([('p', 'аб ' * 500)], 'аб', limit=10)
    assert len(hits) == 10 and cut


def test_apostrophes_are_interchangeable():
    text = 'Маленький м’яч покотився, а м\'ячик ні. І ще ʼ м`яч.'
    blocks = [('p', text)]
    want = [text.index('м’яч'), text.index("м'ячик"), text.index('м`яч')]
    for q in ("м'яч", 'м’яч', 'мʼяч', 'М`ЯЧ'):
        hits, _ = search.find(blocks, q)
        assert [h['o'] for h in hits] == want, q
    hits, _ = search.find(blocks, "м’ячик")                 # інший апостроф у запиті, ніж у тексті
    assert len(hits) == 1 and hits[0]['m'] == "м'ячик"


def test_whole_word_includes_inner_apostrophe_but_not_quotes():
    blocks = [('p', "слово «м’яч» і 'п’ять' та п'ять")]
    h = search.find(blocks, 'яч')[0][0]
    assert h['m'] == 'м’яч'                      # слово ціле, лапки не підхоплено
    assert [x['m'] for x in search.find(blocks, 'ять')[0]] == ['п’ять', "п'ять"]
