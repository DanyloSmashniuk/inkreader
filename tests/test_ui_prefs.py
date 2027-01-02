# ruff: noqa: F811  (фікстури app/shown імпортовано з test_ui_smoke і використано як аргументи)
"""Нижнє меню з одним рядком, вікно «Налаштування» і режими підпису прогресу (xvfb)."""
import json

import pytest

pytest.importorskip('kivy')
from test_ui_notes import long_paras, reading  # noqa: E402,F401  (фікстури)
from test_ui_smoke import app, shown, tick  # noqa: E402,F401

from config import MARGIN_NAMES  # noqa: E402


def buttons(widget):
    from kivy.uix.button import Button
    return [w for w in widget.walk() if isinstance(w, Button)]


def test_bottom_bar_has_three_tabs_and_info(reading):
    app, r = reading
    r.show_menu(True)
    assert set(r.btns) == {'bookmark', 'search', 'toc', 'notes', 'settings'}
    assert r.btns['toc'].text == 'Зміст' and r.btns['settings'].text == 'Вигляд'
    assert r.btns['notes'].text.startswith('Нотатки')
    assert r.info_r.text == '%d з %d' % (r.idx + 1, len(r.pages))
    assert r.info_l.text
    assert r.bottom_bar.height < 170 * 3 and r.top_bar.height < 60 * 3


def segs(r, key):
    """Сегментований вибір із вікна налаштувань за ключем (назва групи -> Choice)."""
    names = {k: n for _g, k, n, _o, _v in r.pref_spec()}
    for box in r.sheet.walk():
        if type(box).__name__ == 'BoxLayout' and len(box.children) == 2:
            lbl = [c for c in box.children if type(c).__name__ == 'Label']
            if lbl and lbl[0].text == names[key]:
                return [c for c in box.children if type(c).__name__ == 'Choice'][0]
    raise AssertionError(key)


def pick(choice, label):
    for row in choice.rows:
        for b in row.segs.values():
            if b.text == label:
                b.dispatch('on_release')
                return
    raise AssertionError(label)


def test_settings_sheet_taps_and_keys(reading):
    app, r = reading
    start = app.prefs['margin']
    assert app._on_key(None, 115) is True                 # S відкриває панель
    assert r.sheet is not None
    spec = r.pref_spec()
    assert [x[0] for x in spec].count('Текст') == 6 and [x[0] for x in spec].count('Екран') == 4
    target = 'широкі' if start != 2 else 'вузькі'
    pick(segs(r, 'margin'), target)                       # «Поля»: значення змінилось, панель лишилась
    assert MARGIN_NAMES[app.prefs['margin']] == target and r.sheet is not None
    pick(segs(r, 'spacing'), '1.60')
    assert app.prefs['spacing'] == 1.6
    pick(segs(r, 'counter'), '%')
    assert app.prefs['counter'] == 'pct'
    size = app.prefs['font_size']
    plus = [w for w in r.sheet.walk() if type(w).__name__ == 'Tile' and w.text == '[b]A+[/b]'][0]
    plus.dispatch('on_release')
    assert app.prefs['font_size'] == size + 2
    theme, old = app.prefs['theme'], r.sheet
    pick(segs(r, 'theme'), 'темна' if theme == 'light' else 'світла')   # палітра змінилась, панель перебудована
    tick(2)
    assert app.prefs['theme'] != theme and r.sheet is not None and r.sheet is not old
    assert app._on_key(None, 27) is True                  # Esc закриває
    assert r.sheet is None


def test_toggle_hyphenation(reading):
    app, r = reading
    r.show_settings()
    tick(6)
    tg = [w for w in r.sheet.walk() if type(w).__name__ == 'Toggle'][0]
    before = app.prefs['hyph']
    from test_ui_smoke import drag
    x, y = tg.to_window(tg.center_x, tg.center_y)
    for sy in (1.0, 0.5, 0.0):
        r._sheet_scroll.scroll_y = sy
        tick(2)
        x, y = tg.to_window(tg.center_x, tg.center_y)
        if r._sheet_scroll.collide_point(x, y):
            break
    drag(x, y, x, y, steps=1)
    tick(2)
    assert app.prefs['hyph'] != before


def test_settings_sheet_closes_by_tap_on_text_and_done(reading):
    from test_ui_smoke import drag
    app, r = reading
    r.show_settings()
    tick(2)
    assert r.sheet is not None and r.sheet.height < r.height * 0.6   # текст зверху лишається видимим
    r.show_settings()                                     # повторний виклик закриває
    assert r.sheet is None
    r.show_settings()
    x, y = r.width / 2, r.height * 0.9                    # дотик по тексту над панеллю
    drag(x, y, x, y, steps=1)
    tick(2)
    assert r.sheet is None
    r.show_settings()
    done = [w for w in r.sheet.walk() if getattr(w, 'text', '') == 'Готово'][0]
    done.dispatch('on_release')
    assert r.sheet is None
    r.show_settings()
    r.back()                                              # кнопка «Назад» на Android
    assert r.sheet is None


def test_counter_modes_in_footer(reading):
    app, r = reading
    seen = set()
    for _ in range(7):
        r.cycle_counter()
        tick(1)
        text = r.foot_r.text
        mode = app.prefs['counter']
        assert text
        if mode == 'screen':
            assert text.startswith('%d з %d' % (r.idx + 1, len(r.pages)))
        elif mode == 'chapter':
            assert text.startswith('у розділі ')
        elif mode == 'time':
            assert 'до кінця' in text or text.startswith('кінець')
            assert r.foot_r.width > r.width * 0.4            # довгому підпису дано більше місця
        elif mode == 'pct':
            assert text == '%d%%' % r.entry['pct']
        seen.add(mode)
    assert {'screen', 'chapter', 'time', 'pct', 'conv'} <= seen
    r._go(len(r.pages) - 1, flash=False)
    app.prefs['counter'] = 'time'
    r.render()
    assert r.foot_r.text.startswith('кінець') or 'хв' in r.foot_r.text


def test_old_page_pref_migrates(app, tmp_path):
    state = tmp_path / 'old.json'
    state.write_text(json.dumps({'prefs': {'book_pages': False}, 'library': []}), encoding='utf-8')
    app.state_path = str(state)
    app._load_state()
    assert app.prefs['counter'] == 'conv'
    state.write_text(json.dumps({'prefs': {'book_pages': True}, 'library': []}), encoding='utf-8')
    app._load_state()
    assert app.prefs['counter'] == 'book'
    state.write_text(json.dumps({'prefs': {'counter': 'pct'}, 'library': []}), encoding='utf-8')
    app._load_state()
    assert app.prefs['counter'] == 'pct'


def test_every_settings_segment_reacts_to_real_touch(shown, fb2_path):
    """Справжній дотик по сегменту вікна «Налаштування» змінює саме його значення."""
    from test_ui_smoke import drag
    app = shown
    app.add_book(fb2_path)
    tick(3)
    r = app.reader
    r.paginate(r.cur_pos())
    tick(2)
    r.show_menu(True)
    tick(2)
    bx, by = r.btns['settings'].to_window(r.btns['settings'].center_x, r.btns['settings'].center_y)
    drag(bx, by, bx, by, steps=1)                         # вкладка «Вигляд» у нижній панелі
    tick(3)
    assert r.sheet is not None
    for _g, key, _n, options, value in r.pref_spec():
        if options is None or key in ('eink', 'theme', 'font'):   # палітра перебудовує панель
            continue
        want, label = next((v, lb) for v, lb in options if v != value)
        btn = next(b for row in segs(r, key).rows for k, b in row.segs.items() if k == want)
        scr = r._sheet_scroll
        for sy in (1.0, 0.75, 0.5, 0.25, 0.0):             # прокручуємо, доки сегмент не стане видимим
            scr.scroll_y = sy
            tick(2)
            if scr.collide_point(*btn.to_window(btn.center_x, btn.center_y)):
                break
        x, y = btn.to_window(btn.center_x, btn.center_y)
        assert r.sheet.collide_point(x, y) and scr.collide_point(x, y), key
        drag(x, y, x, y, steps=1)
        tick(3)
        now = {k: v for _g, k, _n, _o, v in r.pref_spec()}[key]
        assert now == want, (key, label)


def test_settings_sheet_stays_above_system_bar(reading):
    app, r = reading
    r.set_insets(0, 40, 0, 120)                           # нижня панель навігації Android
    r.show_settings()
    tick(2)
    assert r.sheet.y == 0 and r._sheet_pad.height == 120
    scr = r._sheet_scroll
    assert scr.y >= 120 - 1                               # прокручуваний список починається над панеллю
    r.set_insets(0, 40, 0, 0)
    assert r._sheet_pad.height == 0


def test_font_size_caption_fits(reading):
    app, r = reading
    r.show_settings()
    tick(6)
    cap = [w for w in r.sheet.walk() if getattr(w, 'text', '') == 'Розмір'][0]
    cap.text_size = (None, None)                          # природна ширина слова без обмеження
    cap.texture_update()
    assert cap.width >= cap.texture_size[0] + 4


def test_toc_and_message_are_sheets_with_close_button(reading):
    app, r = reading
    r.show_toc()
    tick(3)
    pop = r._modal_popup
    close = [w for w in pop.walk() if getattr(w, 'text', '') == 'Закрити']
    assert len(close) == 1
    close[0].dispatch('on_release')
    for _ in range(30):
        tick(2)
        if pop._window is None:
            break
    assert pop._window is None
    app.message('Привіт', 'Текст повідомлення')
    tick(2)
    from kivy.core.window import Window
    assert any(type(c).__name__ == 'ModalSheet' for c in Window.children)
    for c in list(Window.children):
        if type(c).__name__ == 'ModalSheet':
            c.dismiss()


def test_library_hero_fab_and_plural(shown, fb2_path, epub_path):
    from test_ui_smoke import drag

    from library import plural_books
    assert [plural_books(n) for n in (1, 2, 5, 11, 12, 21, 25)] == [
        '1 книга', '2 книги', '5 книг', '11 книг', '12 книг', '21 книга', '25 книг']
    app = shown
    app.add_book(fb2_path)
    app.add_book(epub_path)
    tick(2)
    app.show_library()
    tick(4)
    lib = app.library_screen
    assert '2 книги' in lib.sub_lbl.text
    assert any(type(w).__name__ == '_Card' for w in lib.listbox.walk())      # «Продовжити»
    fab = lib.fab
    x, y = fab.to_window(fab.center_x, fab.center_y)
    assert fab.y >= 20 and 0 < x < app.sm.width
    lib.set_insets(0, 20, 0, 90)
    tick(3)
    assert lib.fab.y >= 90
    x, y = fab.to_window(fab.center_x, fab.center_y)
    drag(x, y, x, y, steps=1)                             # кнопка «Додати книгу» відкриває вибір книги
    tick(3)
    from kivy.core.window import Window
    assert any(type(c).__name__ == 'ModalSheet' for c in Window.children)


def test_sheet_handle_is_centered(reading):
    app, r = reading
    r.show_toc()
    tick(6)
    h = [w for w in r._modal_popup.walk() if type(w).__name__ == 'HandleBar'][0]
    assert abs(h.center_x - r._modal_popup.center_x) < 2 and h.width == 40


def test_library_titles_are_shown_in_full(shown, fb2_path):
    from kivy.uix.label import Label
    app = shown
    app.add_book(fb2_path)
    tick(2)
    long_title = 'Как построить машину. Автобиография величайшего конструктора «Формулы-1» ' * 6
    app.library[0]['title'] = long_title.strip()
    app.show_library()
    tick(4)
    lib = app.library_screen
    shown_titles = [w for w in lib.listbox.walk() if isinstance(w, Label) and w.text == long_title.strip()]
    assert len(shown_titles) == 2                      # у картці «Продовжити» і в списку
    assert all('…' not in w.text and w.height >= 3 * w.font_size for w in shown_titles)
    row = [w for w in lib.listbox.children if hasattr(w, 'action')][0]
    assert row.height > 112                            # рядок підлаштовано під довгу назву


def test_selection_bar_pills_work_and_restyle(reading):
    from test_ui_notes import center, middle_words, press
    app, r = reading
    i = middle_words(r)
    (x0, y0), (x2, y2) = center(r._words[i]), center(r._words[i + 2])
    t = press(x0, y0, to=(x2, y2))
    t.touch_up()
    tick(2)
    assert r.sel_bar.parent is not None
    hl = r.sel_btns['hl']
    assert type(hl).__name__ == 'PillButton' and hl.filled
    app.prefs['theme'] = 'dark'
    app.restyle()
    tick(2)
    assert list(hl.color)[:3] == list(app.colors[0])[:3]       # текст на суцільній кнопці — колір фону
    hl.dispatch('on_release')
    assert r.entry['hl'] and r.sel is None


def test_volume_keys_turn_pages_plus_forward(reading):
    from config import VOLUME_KEYS
    app, r = reading
    assert VOLUME_KEYS[24] == VOLUME_KEYS[1073741952] == 'up'
    assert VOLUME_KEYS[25] == VOLUME_KEYS[1073741953] == 'down'
    r._go(3, flash=False)
    assert app._on_key(None, 24) is True and r.idx == 4       # «+» — вперед
    assert app._on_key(None, 1073741953) is True and r.idx == 3   # «−» — назад
    app.prefs['volkeys'] = False
    app._on_key(None, 24)
    assert r.idx == 3                                          # вимкнено — ігнорується


def test_android_only_rows_and_volume_grab(reading, monkeypatch):
    app, r = reading
    assert 'brightness' not in [k for _g, k, *_ in r.pref_spec()]      # на ПК рядків немає
    grabs, lights = [], []
    monkeypatch.setattr(app, 'android', True, raising=False)
    monkeypatch.setattr(app, '_set_volume_grab', grabs.append, raising=False)
    monkeypatch.setattr(app, '_set_brightness', lights.append, raising=False)
    keys = [k for _g, k, *_ in r.pref_spec()]
    assert 'brightness' in keys and keys[-1] == 'volkeys'
    app.update_volume_grab()
    assert grabs[-1] is True                                   # екран читання — клавіші наші
    r.set_pref('volkeys', False)
    assert grabs[-1] is False and app.prefs['volkeys'] is False
    r.set_pref('volkeys', True)
    assert grabs[-1] is True
    app.show_library()
    assert grabs[-1] is False                                  # у бібліотеці гучність — системна
    r.set_pref('brightness', 0.4)
    assert lights[-1] == 0.4 and app.prefs['brightness'] == 0.4
    r.set_pref('brightness', -1)
    assert lights[-1] == -1


def test_notes_markdown_export(reading, tmp_path, monkeypatch):
    import notes
    app, r = reading
    e = r.entry
    e['bm'] = [{'b': 1, 'o': 0, 't': 0, 'txt': 'Початок сторінки', 'ch': 'Глава 1', 'pct': 7}]
    e['hl'] = [{'seg': [[2, 0, 5]], 'txt': 'Перший рядок\nДругий рядок', 't': 0}]
    md = notes.export_markdown('Книга', 'Автор', e, lambda b: 'Розділ %d' % b, now=0)
    assert md.startswith('# Книга\n*Автор*\n')
    assert '## Закладки' in md and '- **Глава 1** (7%): Початок сторінки' in md
    assert '## Виділення' in md and '> Перший рядок\n> Другий рядок\n>\n> — *Розділ 2*' in md
    assert notes.export_markdown('K', '', {}, lambda b: '').count('##') == 0     # порожні розділи не друкуються
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setattr('os.path.expanduser', lambda p: str(tmp_path) if p == '~' else p)
    r.export_notes()
    files = list(tmp_path.glob('*.md'))
    assert len(files) == 1 and 'Глава 1' in files[0].read_text(encoding='utf-8')
    e['bm'], e['hl'] = [], []
    for f in files:
        f.unlink()
    r.export_notes()                                           # нічого експортувати — файл не створюється
    assert not list(tmp_path.glob('*.md'))


def test_export_falls_back_to_app_folder_when_share_fails(reading, tmp_path, monkeypatch):
    app, r = reading
    monkeypatch.setattr(app, 'android', True, raising=False)
    monkeypatch.setattr(type(app), 'user_data_dir', property(lambda s: str(tmp_path)))

    def boom(title, text):
        raise RuntimeError('нема «Поділитись»')
    monkeypatch.setattr(app, '_android_share', boom, raising=False)
    monkeypatch.setenv('HOME', '/proc/nonexistent')                  # як на телефоні: у домашню теку писати не можна
    r.entry['bm'] = [{'b': 1, 'o': 0, 't': 0, 'txt': 'Фрагмент', 'ch': 'Глава 1', 'pct': 5}]
    r.export_notes()
    files = list((tmp_path / 'exports').glob('*.md'))
    assert len(files) == 1 and 'Фрагмент' in files[0].read_text(encoding='utf-8')


def test_fast_page_turns_with_flash_every_page(app, fb2_path):
    """Режим «оновлення щоразу»: швидке гортання не падає на вже доданому спалаху."""
    app.add_book(fb2_path)
    app.prefs.update(eink=True, flash_every=1)
    r = app.reader
    r.paginate(r.cur_pos())
    r._go(1)
    r._go(2)                                                   # спалах ще на екрані
    r._go(3)
    assert r._flash.parent is r.root_f
    import time

    from kivy.clock import Clock
    end = time.time() + 2
    while r._flash.parent is not None and time.time() < end:
        Clock.tick()
        time.sleep(0.02)
    assert r._flash.parent is None
