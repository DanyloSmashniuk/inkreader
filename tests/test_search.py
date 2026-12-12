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
