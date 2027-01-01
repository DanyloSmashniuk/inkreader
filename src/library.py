"""Екран бібліотеки: список книг з обкладинками, вибір вигляду, додавання."""
import os

from kivy.clock import Clock
from kivy.effects.scroll import ScrollEffect
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.utils import escape_markup

from swipe import SwipeRow
from widgets import BgBox, IconTab, Pic, PillButton, Rule, text_height


def plural_books(n):
    if n % 10 == 1 and n % 100 != 11:
        return '%d книга' % n
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return '%d книги' % n
    return '%d книг' % n


class ReadBar(Widget):
    """Тонка смужка прогресу: рамка-доріжка і заливка до відсотка."""

    def __init__(self, fg, pct, **kw):
        kw.setdefault('size_hint_y', None)
        kw.setdefault('height', dp(4))
        super().__init__(**kw)
        self.fg, self.pct = fg, max(0, min(100, pct))
        self.bind(pos=self._draw, size=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(self.fg[0], self.fg[1], self.fg[2], 0.18)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(2)])
            Color(*self.fg)
            RoundedRectangle(pos=self.pos, size=(self.width * self.pct / 100.0, self.height), radius=[dp(2)])


class LibraryScreen(Screen):
    def set_insets(self, l, t, r, b):
        """Відступи під системні панелі Android: padding всередині екрана (сам екран не зсуваємо:
        у зсунутому RelativeLayout Kivy віддає кнопкам «відпускання» у координатах вікна.)"""
        self.root_box.padding = (l, t, r, b)       # BoxLayout.padding: left, TOP, right, BOTTOM
        self._inset = (l, t, r, b)
        self._place_fab()

    _inset = (0, 0, 0, 0)
    _built_w = 0

    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        self.float = FloatLayout()
        self.add_widget(self.float)
        self.root_box = BgBox(orientation='vertical')
        self.float.add_widget(self.root_box)

        self.bar = BoxLayout(size_hint_y=None, height=dp(76), padding=(dp(20), dp(10), dp(12), 0))
        titles = BoxLayout(orientation='vertical')
        self.title_lbl = Label(text='Бібліотека', bold=True, halign='left', valign='bottom',
                               font_size=sp(30))
        self.sub_lbl = Label(halign='left', valign='top', font_size=sp(13), size_hint_y=None,
                             height=dp(20))
        for lb in (self.title_lbl, self.sub_lbl):
            lb.bind(size=lambda w, s: setattr(w, 'text_size', s))
            titles.add_widget(lb)
        self.view_btn = IconTab((0, 0, 0, 1), 'sun', size_hint_x=None, width=dp(52),
                                pos_hint={'center_y': 0.5})
        self.view_btn.bind(on_release=lambda *_: self.app.cycle_view())
        self.bar.add_widget(titles)
        self.bar.add_widget(self.view_btn)
        self.root_box.add_widget(self.bar)

        self.open_rows = []          # рядки зі свайпом, що зараз відкриті
        self.scroll = ScrollView(effect_cls=ScrollEffect, bar_width=dp(10), do_scroll_x=False,
                                 scroll_type=['bars', 'content'], scroll_wheel_distance=dp(90))
        self.listbox = BoxLayout(orientation='vertical', size_hint_y=None)
        self.listbox.bind(minimum_height=self.listbox.setter('height'))
        self.scroll.add_widget(self.listbox)
        self.root_box.add_widget(self.scroll)

        self.fab = PillButton((0, 0, 0, 1), (1, 1, 1, 1), '+  Додати книгу', filled=True,
                              size=(dp(200), dp(52)), pos_hint={'center_x': 0.5, 'y': 0})
        self.fab.font_size = sp(16)
        self.fab.bind(on_release=lambda *_: self.app.pick_file())
        self.float.add_widget(self.fab)
        self.bind(size=lambda *_: self._place_fab())
        self.bind(width=lambda *_: Clock.schedule_once(self._rewrap, 0.2))
        self._place_fab()

    def _rewrap(self, *_):
        """Ширина змінилась (поворот, DeX): перебудовуємо список, щоб назви влізли повністю."""
        if self.manager and self.manager.current == self.name and abs(self.width - self._built_w) > dp(2):
            self.refresh()

    def _place_fab(self):
        h = max(1, self.height)
        self.fab.pos_hint = {'center_x': 0.5, 'y': (self._inset[3] + dp(20)) / h}

    def _recolor_fab(self, bg, fg):
        f = self.fab
        f.fg, f.bg = fg, bg
        f.color = bg
        f._fc.rgba = fg
        f.canvas.after.clear()
        with f.canvas.after:
            Color(*fg)
            f._edge = Line(rounded_rectangle=(f.x, f.y, f.width, f.height, dp(26)), width=dp(1.4))
        f._upd()

    def refresh(self):
        bg, fg = self.app.colors
        self.root_box.set_bg(bg)
        self.scroll.bar_color = fg
        self.scroll.bar_inactive_color = (fg[0], fg[1], fg[2], 0.4)
        self.title_lbl.color = fg
        self.sub_lbl.color = (fg[0], fg[1], fg[2], 0.7)
        self.view_btn.set_state(fg=fg)
        self._recolor_fab(bg, fg)
        p = self.app.prefs
        n = len(self.app.library)
        self.sub_lbl.text = '%s  ·  %s, %s' % (plural_books(n) if n else 'порожньо',
                                               'E-ink' if p['eink'] else 'Колір',
                                               'темна' if p['theme'] == 'dark' else 'світла')
        self._built_w = self.width
        self.open_rows.clear()
        self.listbox.clear_widgets()
        if not self.app.library:
            hint = Label(text='Порожньо.\nНатисни «Додати книгу» і обери EPUB або FB2.\n'
                              'Книгу видаляє свайп ліворуч.',
                         color=fg, halign='center', size_hint_y=None, height=dp(200))
            hint.bind(size=lambda w, s: setattr(w, 'text_size', (s[0], None)))
            self.listbox.add_widget(hint)
            return
        last = max(self.app.library, key=lambda e: e.get('t', 0))
        if last.get('t'):
            self.listbox.add_widget(self._hero(last, bg, fg))
        self.listbox.add_widget(self._caption('ВСІ КНИГИ', fg))
        for entry in self.app.library:
            self.listbox.add_widget(self._row(entry, bg, fg))
            self.listbox.add_widget(Rule(color=(fg[0], fg[1], fg[2], 0.14), thick=1))
        self.listbox.add_widget(Widget(size_hint_y=None, height=dp(100) + self._inset[3]))   # під кнопку

    def _title_h(self, text, size, margin):
        """Висота повної назви (без обрізання) у колонці тексту: екран мінус поля, обкладинка тощо."""
        l, _t, r, _b = self._inset
        return text_height(text, size, self.width - l - r - margin - dp(4), bold=True) + dp(2)

    def _caption(self, text, fg):
        lbl = Label(text=text, color=(fg[0], fg[1], fg[2], 0.65), font_size=sp(12), halign='left',
                    valign='bottom', size_hint_y=None, height=dp(36))
        lbl.bind(size=lambda w, s: setattr(w, 'text_size', (s[0], s[1])))
        lbl.padding_x = dp(20)
        return lbl

    def _cover(self, entry, fg, w, h):
        cover = entry.get('cover')
        if cover and os.path.exists(cover):
            return Pic(cover, gray=self.app.prefs['eink'], size_hint=(None, None), size=(w, h))
        thumb = BgBox(color=(fg[0], fg[1], fg[2], 0.15), size_hint=(None, None), size=(w, h))
        thumb.add_widget(Label(
            text='[b]%s[/b]' % escape_markup((entry['title'] or '?')[:1].upper()),
            markup=True, color=fg, font_size=sp(26)))
        return thumb

    def _hero(self, entry, bg, fg):
        """Картка «Продовжити»: остання відкрита книга одним дотиком."""
        th = self._title_h(entry['title'], sp(17), dp(142))
        card_h = max(dp(124), dp(28) + dp(18) + th + dp(20) + dp(4) + dp(12))
        wrap = BoxLayout(size_hint_y=None, height=card_h + dp(16), padding=(dp(16), dp(6), dp(16), dp(10)))
        card = _Card(fg, on_tap=lambda: self.app.open_entry(entry, background=True), orientation='horizontal',
                     padding=dp(14), spacing=dp(14))
        card.add_widget(self._cover(entry, fg, dp(64), dp(96)))
        col = BoxLayout(orientation='vertical', spacing=dp(4))
        cap = Label(text='ПРОДОВЖИТИ', color=(fg[0], fg[1], fg[2], 0.65), font_size=sp(12),
                    halign='left', valign='top', size_hint_y=None, height=dp(18))
        title = Label(text=entry['title'], bold=True, color=fg, font_size=sp(17), halign='left',
                      valign='middle', size_hint_y=None, height=th)
        sub = Label(text='%s  ·  %d%%' % (entry.get('author') or '—', entry.get('pct', 0)),
                    color=(fg[0], fg[1], fg[2], 0.75), font_size=sp(13), halign='left',
                    valign='middle', size_hint_y=None, height=dp(20), shorten=True)
        for lb in (cap, title, sub):
            lb.bind(size=lambda w, s: setattr(w, 'text_size', (s[0], s[1])))
            col.add_widget(lb)
        col.add_widget(ReadBar(fg, entry.get('pct', 0)))
        card.add_widget(col)
        wrap.add_widget(card)
        return wrap

    def _row(self, entry, bg, fg):
        """Рядок книги: обкладинка, назва, автор, смужка прогресу; свайп ліворуч — «Видалити»."""
        content = BgBox(color=bg, padding=(dp(20), dp(10), dp(16), dp(10)), spacing=dp(16))
        cover = self._cover(entry, fg, dp(48), dp(72))
        cover.pos_hint = {'top': 1}
        content.add_widget(cover)
        col = BoxLayout(orientation='vertical', spacing=dp(3))
        th = self._title_h(entry['title'], sp(15), dp(100))
        title = Label(text=entry['title'], bold=True, color=fg, font_size=sp(15), halign='left',
                      valign='top', size_hint_y=None, height=th)
        author = Label(text=escape_markup(entry.get('author') or '—'),
                       color=(fg[0], fg[1], fg[2], 0.7), font_size=sp(13), halign='left',
                       valign='top', size_hint_y=None, height=dp(20), shorten=True)
        for lb in (title, author):
            lb.bind(size=lambda w, s: setattr(w, 'text_size', (s[0], s[1])))
            col.add_widget(lb)
        pct = entry.get('pct', 0)
        prog = BoxLayout(size_hint_y=None, height=dp(18), spacing=dp(10), padding=(0, dp(7), 0, dp(7)))
        prog.add_widget(ReadBar(fg, pct, pos_hint={'center_y': 0.5}))
        num = Label(text='%d%%' % pct, color=(fg[0], fg[1], fg[2], 0.7), font_size=sp(12),
                    size_hint_x=None, width=dp(40), halign='right')
        num.bind(size=lambda w, s: setattr(w, 'text_size', (s[0], None)))
        prog.add_widget(num)
        col.add_widget(prog)
        content.add_widget(col)
        return SwipeRow(content, on_tap=lambda: self.app.open_entry(entry, background=True),
                        on_delete=lambda: self.app.remove_entry(entry), colors=(bg, fg),
                        group=self.open_rows,
                        height=max(dp(100), dp(20) + th + dp(3) + dp(20) + dp(3) + dp(18)))


class _Card(Button, BoxLayout):
    """Картка з рамкою, що відкриває книгу дотиком."""

    def __init__(self, fg, on_tap, **kw):
        super().__init__(background_normal='', background_down='', background_color=(0, 0, 0, 0), **kw)
        self._tap = on_tap
        with self.canvas.before:
            Color(fg[0], fg[1], fg[2], 0.07)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(16)])
        with self.canvas.after:
            Color(fg[0], fg[1], fg[2], 0.2)
            self._ed = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(16)), width=dp(1.2))
        self.bind(pos=self._upd, size=self._upd, on_release=lambda *_: self._tap())

    def _upd(self, *_):
        self._bg.pos, self._bg.size = self.pos, self.size
        self._ed.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(16))
