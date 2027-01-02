# ruff: noqa: F811  (фікстура app імпортована з test_ui_smoke і використана як аргумент)
"""Файл стану: атомарний запис, копія .bak, відновлення, злиття змін двох вікон."""
import json
import os

import pytest

import statefile as sf


def _data(n=1, **prefs):
    return {'prefs': prefs, 'library': [{'path': 'p%d' % i, 't': i} for i in range(n)]}


def test_write_and_load_roundtrip(tmp_path):
    p = str(tmp_path / 'state.json')
    assert sf.load(p) == (None, 'none')
    sf.write(p, _data(2, font=20))
    data, src = sf.load(p)
    assert src == 'main' and data['prefs'] == {'font': 20} and len(data['library']) == 2
    assert not [f for f in os.listdir(tmp_path) if f.endswith('.tmp')]


def test_interrupted_write_keeps_old_file(tmp_path, monkeypatch):
    p = str(tmp_path / 'state.json')
    sf.write(p, _data(1, a=1))
    real = os.replace

    def boom(src, dst):
        if dst == p:
            raise OSError('kill -9')
        return real(src, dst)
    monkeypatch.setattr(os, 'replace', boom)
    with pytest.raises(OSError):
        sf.write(p, _data(5, a=2))
    monkeypatch.setattr(os, 'replace', real)
    assert sf.load(p)[0]['prefs'] == {'a': 1}                 # старий файл цілий
    assert not [f for f in os.listdir(tmp_path) if f.endswith('.tmp')]


def test_unserializable_data_touches_nothing(tmp_path):
    p = str(tmp_path / 'state.json')
    sf.write(p, _data(1))
    with pytest.raises(TypeError):
        sf.write(p, {'prefs': {'x': object()}, 'library': []})
    assert sf.load(p)[1] == 'main'


def test_truncated_main_restored_from_backup_and_kept(tmp_path):
    p = str(tmp_path / 'state.json')
    sf.write(p, _data(3, a=1), now=1000)
    sf.write(p, _data(3, a=2), now=2000)                      # тепер .bak = перший стан
    with open(p, 'w', encoding='utf-8') as f:
        f.write('{"prefs": {"a": 2}, "libr')                 # обірваний файл
    data, src = sf.load(p)
    assert src == 'backup' and data['prefs'] == {'a': 1} and len(data['library']) == 3
    sf.write(p, data, now=3000)                               # наступне збереження
    assert sf.load(p)[1] == 'main'
    assert os.path.exists(p + '.corrupt')                     # пошкоджений файл не стертий
    assert open(p + '.corrupt', encoding='utf-8').read().startswith('{"prefs"')


def test_both_corrupt_reported(tmp_path):
    p = str(tmp_path / 'state.json')
    for name in (p, p + '.bak'):
        open(name, 'w').write('{oops')
    assert sf.load(p) == (None, 'corrupt')
    sf.write(p, _data(1))                                     # програма може почати з нуля
    assert sf.load(p)[1] == 'main' and os.path.exists(p + '.corrupt')


def test_not_an_object_is_corrupt(tmp_path):
    p = str(tmp_path / 'state.json')
    open(p, 'w').write('[1, 2]')
    assert sf.load(p)[1] == 'corrupt'


def test_backup_refreshed_at_most_once_a_minute(tmp_path):
    p = str(tmp_path / 'state.json')
    sf.write(p, _data(1, v=1), now=10**9)
    sf.write(p, _data(1, v=2), now=10**9)                     # перший запис без .bak: його немає з чого робити
    bak = json.load(open(p + '.bak', encoding='utf-8'))
    assert bak['prefs'] == {'v': 1}
    os.utime(p + '.bak', (10**9, 10**9))
    sf.write(p, _data(1, v=3), now=10**9 + 30)                # менше хвилини: .bak не змінюється
    assert json.load(open(p + '.bak', encoding='utf-8'))['prefs'] == {'v': 1}
    sf.write(p, _data(1, v=4), now=10**9 + 90)                # більше хвилини: оновлюється
    assert json.load(open(p + '.bak', encoding='utf-8'))['prefs'] == {'v': 3}


def test_locked_is_reentrant_across_calls(tmp_path):
    p = str(tmp_path / 'state.json')
    with sf.locked(p):
        pass
    with sf.locked(p):
        pass


# ----------------------------------------------------------------------- злиття двох вікон

@pytest.fixture
def books(tmp_path):
    out = []
    for n in 'abc':
        f = tmp_path / n
        f.write_text(n)
        out.append(str(f))
    return out


def entry(path, t, **kw):
    return dict(path=path, t=t, block=0, **kw)


def test_merge_keeps_book_added_by_other_window(books):
    a, b, c = books
    mine = [entry(a, 1)]
    disk = {'prefs': {}, 'library': [entry(a, 1), entry(b, 2)]}       # друге вікно додало b
    known = {a}
    out = sf.merge(disk, {}, {}, mine, known)
    assert {e['path'] for e in mine} == {a, b} and b in known and out == {}


def test_merge_does_not_resurrect_book_removed_here(books):
    a, b, _ = books
    mine = [entry(a, 1)]                                              # b ми видалили
    disk = {'prefs': {}, 'library': [entry(a, 1), entry(b, 2)]}
    sf.merge(disk, {}, {}, mine, {a, b})
    assert [e['path'] for e in mine] == [a]


def test_merge_newer_progress_wins_and_entry_object_is_kept(books):
    a = books[0]
    mine_e = entry(a, 5, off=1)
    mine = [mine_e]
    disk = {'prefs': {}, 'library': [entry(a, 9, off=77, bm=[{'b': 1}])]}
    sf.merge(disk, {}, {}, mine, {a})
    assert mine[0] is mine_e and mine_e['off'] == 77 and mine_e['bm'] == [{'b': 1}]
    older = {'prefs': {}, 'library': [entry(a, 1, off=5)]}
    sf.merge(older, {}, {}, mine, {a})
    assert mine_e['off'] == 77


def test_merge_prefs_only_my_changes_override(books):
    base = {'font': 20, 'theme': 'light'}
    mine = {'font': 24, 'theme': 'light'}                             # я змінив лише шрифт
    disk = {'prefs': {'font': 20, 'theme': 'dark', 'extra': 1}, 'library': []}   # інше вікно змінило тему
    out = sf.merge(disk, mine, base, [], set())
    assert out == {'font': 24, 'theme': 'dark', 'extra': 1}


def test_merge_ignores_junk_entries(books):
    mine = []
    sf.merge({'library': [None, {}, {'path': ''}, 'x']}, {}, {}, mine, set())
    assert mine == []


# ----------------------------------------------------------------------- у застосунку

pytest.importorskip('kivy')
os.environ.setdefault('KIVY_NO_ARGS', '1')
from test_ui_smoke import app  # noqa: E402,F401  (фікстура)


def test_app_survives_truncated_state_and_keeps_library(app, fb2_path):
    import shutil
    app.add_book(fb2_path)
    app.save_state()
    sp = app.state_path
    shutil.copyfile(sp, sp + '.bak')                                   # відомий добрий стан
    open(sp, 'w', encoding='utf-8').write('{"prefs": {"cou')           # обірваний запис
    app._load_state()
    assert len(app.library) == 1                                       # бібліотека не порожня
    app.save_state()
    assert sf.load(sp)[1] == 'main' and os.path.exists(sp + '.corrupt')


def test_app_failed_save_leaves_previous_state(app, fb2_path, monkeypatch):
    app.add_book(fb2_path)
    app.save_state()
    sp = app.state_path
    before = open(sp, encoding='utf-8').read()
    real = os.replace
    monkeypatch.setattr(os, 'replace', lambda s, d: (_ for _ in ()).throw(OSError('kill')) if d == sp else real(s, d))
    app.prefs['font'] = 99
    app.save_state()                                                   # помилка записується в лог, програма живе
    monkeypatch.setattr(os, 'replace', real)
    assert open(sp, encoding='utf-8').read() == before


def test_app_two_windows_do_not_overwrite_each_other(app, fb2_path, tmp_path):
    app.add_book(fb2_path)
    app.save_state()
    # «друге вікно» дописало в той самий файл нову книгу й змінило шрифт
    other = tmp_path / 'other.fb2'
    other.write_text('x')
    disk, _ = sf.load(app.state_path)
    disk['library'].append({'path': str(other), 't': 5, 'title': 'Чужа'})
    disk['prefs']['font'] = 31
    sf.write(app.state_path, disk)
    st = os.stat(app.state_path)
    os.utime(app.state_path, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))    # гарантовано інша сигнатура
    app.prefs['brightness'] = 0.7                                       # а тут змінено інше
    app.save_state()
    final, _ = sf.load(app.state_path)
    assert {e['path'] for e in final['library']} >= {str(other)} and len(final['library']) == 2
    assert final['prefs']['font'] == 31 and final['prefs']['brightness'] == 0.7


def test_picking_same_file_three_times_gives_one_entry(app, fb2_path):
    import time

    from kivy.clock import Clock
    for _ in range(3):
        app._picked([fb2_path])
        end = time.time() + 10
        while app._opening and time.time() < end:       # розбір іде в потоці: дочекатися кінця
            Clock.tick()
            time.sleep(0.01)
        Clock.tick()
    assert len(app.library) == 1


def test_open_entry_migrates_old_data_version_instead_of_wiping(app, fb2_path):
    import config
    import notes
    app.add_book(fb2_path)
    e = app.library[0]
    blocks = app.reader.book.blocks
    i = next(i for i, (k, t) in enumerate(blocks) if k == 'p')
    txt = notes.preview(blocks[i][1])
    e['bm'] = [{'b': i + 1, 'o': 0, 'txt': txt, 'pct': 30, 'ch': '', 't': 1}]   # стара нумерація: ± один блок
    e['hl'] = [{'seg': [[i + 1, 0, 10]], 'txt': blocks[i][1][:10], 't': 1}]
    e['v'] = config.DATA_VERSION - 1                                   # «стара» версія даних
    app.show_library()
    app.open_entry(e)
    assert e['v'] == config.DATA_VERSION
    assert [(b['b'], b['txt']) for b in e['bm']] == [(i, txt)]
    assert e['hl'] and e['hl'][0]['seg'][0][0] == i


def test_other_window_theme_is_adopted_and_not_reverted(app, fb2_path):
    """Вікно B ввімкнуло темну тему; два збереження у вікні A не повертають світлу."""
    from test_ui_smoke import tick
    app.add_book(fb2_path)
    app.prefs['theme'] = 'light'
    app.save_state()
    disk, _ = sf.load(app.state_path)
    disk['prefs']['theme'] = 'dark'
    sf.write(app.state_path, disk)
    app.prefs['margin'] = (app.prefs['margin'] + 1) % 3       # A змінює щось інше
    app.save_state()
    tick()
    assert app.prefs['theme'] == 'dark'
    app.save_state()                                           # друге збереження
    assert sf.load(app.state_path)[0]['prefs']['theme'] == 'dark'
