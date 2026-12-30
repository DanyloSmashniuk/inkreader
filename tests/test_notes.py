import notes

BLOCKS = [('h', 'Розділ'), ('p', 'Перше речення. Друге   речення\nтретє.'), ('p', 'Інший абзац.')]


def mk(b, o):
    return lambda: {'b': b, 'o': o, 't': 1, 'txt': 'x', 'ch': '', 'pct': 0}


def test_toggle_bookmark_adds_and_removes():
    e = {}
    assert notes.toggle_bookmark(e, (1, 0), (2, 0), mk(1, 0)) is True
    assert notes.page_bookmarks(e, (1, 0), (2, 0))
    assert not notes.page_bookmarks(e, (2, 0), None)
    assert notes.toggle_bookmark(e, (1, 0), (2, 0), mk(1, 0)) is False
    assert e['bm'] == []


def test_bookmark_survives_relayout():
    """Після зміни верстки закладка потрапляє на ту сторінку, що містить її позицію."""
    e = {}
    notes.toggle_bookmark(e, (1, 40), (1, 90), mk(1, 40))
    assert notes.page_bookmarks(e, (1, 0), (1, 100))          # нова верстка: сторінка ширша
    assert not notes.page_bookmarks(e, (1, 90), None)


def test_bookmarks_sorted_and_last_page():
    e = {}
    notes.toggle_bookmark(e, (2, 0), None, mk(2, 5))
    notes.toggle_bookmark(e, (0, 0), (1, 0), mk(0, 0))
    assert [(b['b'], b['o']) for b in e['bm']] == [(0, 0), (2, 5)]
    assert notes.page_bookmarks(e, (2, 0), None)
    notes.remove_bookmark(e, e['bm'][0])
    assert len(e['bm']) == 1


def test_preview_is_one_line_and_cut():
    assert notes.preview(BLOCKS[1][1], 0, 200) == 'Перше речення. Друге речення третє.'
    s = notes.preview('слово ' * 100, 0, 20)
    assert len(s) <= 21 and s.endswith('…')
    assert notes.preview('abc', 1) == 'bc'


def test_segments_merge_by_block():
    words = [(1, 0, 6), (1, 7, 15), (2, 0, 5)]
    assert notes.segments(words) == [[1, 0, 15], [2, 0, 5]]
    assert notes.selection_text(BLOCKS, [[1, 0, 15], [2, 0, 5]]) == 'Перше речення.\nІнший'


def test_highlight_add_dedup_overlap_remove():
    e = {}
    assert notes.add_highlight(e, [[1, 0, 14]], 'Перше речення.', now=5)
    assert not notes.add_highlight(e, [[1, 0, 14]], 'Перше речення.', now=6)    # дублікат
    assert not notes.add_highlight(e, [], '')
    notes.add_highlight(e, [[2, 0, 5]], 'Інший')
    idx = notes.hl_index(e)
    assert notes.overlaps(idx, 1, 3, 8) and notes.overlaps(idx, 1, 13, 20)
    assert not notes.overlaps(idx, 1, 14, 20) and not notes.overlaps(idx, 0, 0, 5)
    assert notes.hl_start(e['hl'][0]) == (1, 0)
    assert notes.remove_highlights(e, [[1, 5, 9]]) == 1            # частковий перетин знімає виділення
    assert len(e['hl']) == 1
    notes.remove_highlight(e, e['hl'][0])
    assert e['hl'] == []


# ----------------------------------------------------------------------- міграція при зміні DATA_VERSION

P1 = 'Станція називалася Вишневе, хоча жодного вишневого дерева Марта там не побачила.'
P2 = 'Поштова контора містилася в приміщенні колишньої водокачки.'
P3 = 'Всередині пахло сургучем, мокрою вовною й чаєм із чебрецем.'


def _new_blocks():
    """Нова нумерація: додалися порожні/службові блоки на початку й посередині."""
    return [('h', 'Нічний потяг'), ('s', ''), ('p', P1), ('s', ''), ('i', 'x.png'),
            ('p', P2), ('p', P3), ('h', 'Станція'), ('p', P1)]


def test_migrate_bookmark_found_by_snippet_near_old_position():
    blocks = _new_blocks()
    entry = {'pct': 50, 'block': 3, 'off': 0,
             'bm': [{'b': 8, 'o': 0, 'txt': notes.preview(P1), 'pct': 90, 'ch': 'Станція'},     # в другому розділі
                    {'b': 1, 'o': 0, 'txt': notes.preview(P2), 'pct': 40, 'ch': ''}],
             'hl': []}
    stats = notes.migrate(entry, blocks)
    # відсортовано; P1 є в блоках 2 і 8: беремо той, що ближче до старого b=8
    assert [(b['b'], b['o']) for b in entry['bm']] == [(5, 0), (8, 0)]
    assert stats == {'bm': [2, 0], 'hl': [0, 0]}


def test_migrate_bookmark_without_snippet_falls_back_to_percent():
    blocks = _new_blocks()
    entry = {'pct': 10, 'bm': [{'b': 4, 'o': 0, 'txt': 'Ілюстрація', 'pct': 50}], 'hl': []}
    stats = notes.migrate(entry, blocks)
    b, o = entry['bm'][0]['b'], entry['bm'][0]['o']
    assert blocks[b][0] in 'hpv' and 0 <= o <= len(blocks[b][1])
    assert stats['bm'] == [1, 1]
    assert entry['block'] == notes.pos_at_fraction(blocks, 0.10)[0]       # позиція читання теж не обнулилась


def test_migrate_highlight_single_and_multiline_and_lost():
    blocks = _new_blocks()
    word = P2[:20]
    entry = {'pct': 0, 'bm': [], 'hl': [
        {'seg': [[1, 0, 20]], 'txt': word, 't': 1},
        {'seg': [[4, 0, 5], [5, 0, 9]], 'txt': P2 + '\n' + P3, 't': 2},
        {'seg': [[2, 0, 5]], 'txt': 'Цього тексту в книзі немає взагалі', 't': 3}]}
    stats = notes.migrate(entry, blocks)
    assert stats['hl'] == [3, 1]
    first, second = entry['hl']
    assert first['seg'] == [[5, 0, 20]] and blocks[5][1][0:20] == word
    assert second['seg'] == [[5, 0, len(P2)], [6, 0, len(P3)]]


def test_migrate_keeps_empty_lists_and_sets_keys():
    entry = {'pct': 0}
    assert notes.migrate(entry, _new_blocks()) == {'bm': [0, 0], 'hl': [0, 0]}
    assert entry['bm'] == [] and entry['hl'] == [] and entry['block'] == 0


def test_pos_at_fraction_edges():
    blocks = _new_blocks()
    assert notes.pos_at_fraction(blocks, 0) == (0, 0)
    b, o = notes.pos_at_fraction(blocks, 1.0)
    assert b == 8 and o <= len(P1)
    assert notes.pos_at_fraction([], 0.5) == (0, 0)
