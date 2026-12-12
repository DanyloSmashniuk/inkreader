"""Панель «Налаштування»: нижній аркуш, під яким текст книги видно й змінюється одразу."""
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

import counter
import fonts
from config import BRIGHTNESS, FLASH_CYCLE, MARGIN_NAMES, SPACINGS
from widgets import Choice, RoundCard, Rule, Tile, Toggle, make_scroll, sheet_header


class PrefsMixin:
    """Примішується до ReaderScreen."""

    sheet = None
    _sheet_scroll = None

    def pref_spec(self):
        """[(група, ключ, назва, варіанти[(значення, підпис)] або None для перемикача, поточне)]."""
        p = self.app.prefs
        has_pages = bool(self.book and self.book.pagelist)
        mode = counter.effective(p['counter'], has_pages)
        spacing = min(SPACINGS, key=lambda v: abs(v - p['spacing']))
        flash = p['flash_every'] if p['flash_every'] in FLASH_CYCLE else 0
        spec = [
            ('Текст', 'font', 'Шрифт', [('serif', 'із засічками'), ('sans', 'без засічок')],
             'serif' if p['font'] == 'serif' and fonts.SERIF else 'sans'),
            ('Текст', 'margin', 'Поля', [(i, n) for i, n in enumerate(MARGIN_NAMES)], p['margin']),
            ('Текст', 'spacing', 'Інтервал', [(v, '%.2f' % v) for v in SPACINGS], spacing),
            ('Текст', 'justify', 'Вирівнювання', [(False, 'по лівому'), (True, 'по ширині')],
             bool(p['justify'])),
            ('Текст', 'bold', 'Накреслення', [(False, 'звичайне'), (True, 'жирне')], bool(p['bold'])),
            ('Текст', 'hyph', 'Переноси слів', None, bool(p['hyph'])),
            ('Екран', 'eink', 'Режим', [(False, 'Колір'), (True, 'E-ink')], bool(p['eink'])),
            ('Екран', 'theme', 'Тема', [('light', 'світла'), ('dark', 'темна')], p['theme']),
            ('Екран', 'flash', 'Оновлення екрана',
             [(v, 'вимк.' if v == 0 else 'щоразу' if v == 1 else str(v)) for v in FLASH_CYCLE], flash),
            ('Екран', 'counter', 'Підпис прогресу',
             [(m, counter.SHORT[m]) for m, _ in counter.COUNTERS if m != 'book' or has_pages], mode),
        ]
        if self.app.android:                        # лише на телефоні: яскравість і клавіші гучності
            bright = min(BRIGHTNESS, key=lambda v: abs(v - p.get('brightness', -1)))
            spec.insert(len(spec) - 1, ('Екран', 'brightness', 'Яскравість',
                                        [(v, 'авто' if v < 0 else '%d%%' % round(v * 100))
                                         for v in BRIGHTNESS], bright))
            spec.append(('Керування', 'volkeys', 'Гортати клавішами гучності (+ вперед, − назад)', None,
                         bool(p.get('volkeys', True))))
        return spec

    def show_settings(self):
        """Відкриває (або закриває, якщо вже відкрита) нижню панель налаштувань."""
        if not self.book:
            return
        if self.sheet is not None:
            self.close_settings()
            return
        self.show_menu(False)
        self._open_sheet(1.0)

    def _place_sheet(self):
        """Панель лежить у безпечній зоні: нижня системна панель не перекриває плитки."""
        if self.sheet is None:
            return
        l, _t, r, b = self.inset
        w = max(1, self.width)
        self.sheet.size_hint_x = max(0.1, (w - l - r) / w)
        self.sheet.pos_hint = {'x': l / w, 'y': 0}
        self._sheet_pad.height = b
        self.sheet.height = max(dp(320), self.height * 0.56) + b

    def close_settings(self):
        if self.sheet is not None:
            self.root_f.remove_widget(self.sheet)
            self.sheet = self._sheet_scroll = None

    def _open_sheet(self, scroll_y):
        """Будує панель наново (потрібно лише після зміни палітри)."""
        if self.sheet is not None:
            self.root_f.remove_widget(self.sheet)
        bg, fg = self.app.colors
        sheet = RoundCard(bg, fg, sheet=True, orientation='vertical', size_hint=(1, None),
                          pos_hint={'x': 0, 'y': 0})
        self._sheet_pad = Widget(size_hint_y=None, height=0)     # місце під системну панель навігації
        scroll = make_scroll(fg)
        scroll.do_scroll_x = False
        body = BoxLayout(orientation='vertical', size_hint_y=None, padding=(dp(20), dp(4), dp(20), dp(16)),
                         spacing=dp(14))
        body.bind(minimum_height=body.setter('height'))
        scroll.add_widget(body)

        def caption(text, h=None, size=13, alpha=0.7):
            h = h or dp(20)
            lbl = Label(text=text, color=(fg[0], fg[1], fg[2], alpha), font_size=sp(size),
                        halign='left', valign='bottom', size_hint_y=None, height=h)
            lbl.bind(size=lambda w, s: setattr(w, 'text_size', s))
            return lbl

        size_val = Label(color=fg, font_size=sp(18), bold=True)

        def set_size(delta):
            self.change_font(delta)
            size_val.text = '%d' % self.app.prefs['font_size']

        def pick(key, value):
            self.set_pref(key, value)
            if key in ('eink', 'theme'):              # змінюють палітру: панель будуємо знову
                self._open_sheet(scroll.scroll_y)

        def group_head(text):
            body.add_widget(caption(text.upper(), h=dp(22), size=12, alpha=0.6))

        group = None
        for g, key, name, options, value in self.pref_spec():
            if g != group:
                group = g
                group_head(g)
                if g == 'Текст':
                    row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
                    row.add_widget(caption('Розмір', h=dp(48), size=15, alpha=1))
                    size_val.text = '%d' % self.app.prefs['font_size']
                    minus = Tile(fg, text='[b]A−[/b]', font_size=sp(20), halign='center',
                                 size_hint_x=None, width=dp(64), on_release=lambda *_: set_size(-2))
                    plus = Tile(fg, text='[b]A+[/b]', font_size=sp(20), halign='center',
                                size_hint_x=None, width=dp(64), on_release=lambda *_: set_size(2))
                    size_val.size_hint_x = None
                    size_val.width = dp(48)
                    for w in (minus, size_val, plus):
                        row.add_widget(w)
                    body.add_widget(row)
            if options is None:
                row = BoxLayout(size_hint_y=None, height=dp(40))
                row.add_widget(caption(name, h=dp(40), size=15, alpha=1))
                row.add_widget(Toggle(fg, bg, value, lambda v, k=key: pick(k, v),
                                      pos_hint={'center_y': 0.5}))
                body.add_widget(row)
                continue
            box = BoxLayout(orientation='vertical', size_hint_y=None, spacing=dp(6))
            ctl = Choice(fg, bg, options, value, lambda v, k=key: pick(k, v))
            box.add_widget(caption(name))
            box.add_widget(ctl)
            box.height = dp(26) + ctl.height
            body.add_widget(box)
        for w in (sheet_header('Налаштування', fg, bg, 'Готово', self.close_settings, filled=True),
                  Rule(color=(fg[0], fg[1], fg[2], 0.16), thick=1), scroll, self._sheet_pad):
            sheet.add_widget(w)
        self.sheet, self._sheet_scroll = sheet, scroll
        self._place_sheet()
        self.root_f.add_widget(sheet)
        scroll.scroll_y = scroll_y
