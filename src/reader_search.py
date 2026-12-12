"""Пошук по книзі: поле вводу, список збігів зі сторінкою й розділом, перехід одним дотиком."""
from bisect import bisect_right

from kivy.clock import Clock
from kivy.graphics import Color, Line
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.utils import escape_markup

import search
from widgets import PillButton, Rule, make_scroll

ROW_H = dp(96)


class SearchField(BoxLayout):
    """Однорядкове поле з заокругленою рамкою."""

    def __init__(self, fg, bg, hint, on_submit, **kw):
        super().__init__(padding=(dp(16), dp(2)), **kw)
        self.input = TextInput(multiline=False, hint_text=hint, write_tab=False,
                               font_size=sp(17), background_normal='', background_active='',
                               background_color=(0, 0, 0, 0), foreground_color=fg,
                               hint_text_color=(fg[0], fg[1], fg[2], 0.5), cursor_color=fg,
                               selection_color=(fg[0], fg[1], fg[2], 0.3), padding=(0, dp(12)),
                               input_type='text', keyboard_suggestions=False)
        self.input.bind(on_text_validate=lambda *_: on_submit())
        self.add_widget(self.input)
        with self.canvas.after:
            Color(fg[0], fg[1], fg[2], 0.9)
            self._edge = Line(rounded_rectangle=(0, 0, 10, 10, dp(22)), width=dp(1.4))
        self.bind(pos=self._upd, size=self._upd)

    def _upd(self, *_):
        self._edge.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(22))


class SearchMixin:
    """Примішується до ReaderScreen."""

    _last_query = ''

    def _hit_page(self, hit):
        if not self.page_pos:
            return 0
        return max(0, bisect_right(self.page_pos, (hit['b'], hit['o'])) - 1)

    def run_search(self, query):
        """Повертає (збіги, обрізано) для поточної книги."""
        return search.find(self.book.blocks, query)

    def show_search(self):
        if not self.book:
            return
        bg, fg = self.app.colors
        scroll = make_scroll(fg)
        scroll.do_scroll_x = False
        lst = BoxLayout(orientation='vertical', size_hint_y=None)
        lst.bind(minimum_height=lst.setter('height'))
        scroll.add_widget(lst)
        status = Label(color=(fg[0], fg[1], fg[2], 0.7), font_size=sp(13), size_hint_y=None,
                       height=dp(34), halign='left', valign='middle')
        status.bind(size=lambda w, s: setattr(w, 'text_size', (s[0] - dp(8), s[1])))

        def submit():
            run()

        field = SearchField(fg, bg, 'Слово або фраза', submit, size_hint=(1, None), height=dp(52))
        go = PillButton(fg, bg, 'Знайти', filled=True, on_release=lambda *_: submit())
        bar = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        bar.add_widget(field)
        bar.add_widget(go)
        head = BoxLayout(orientation='vertical', size_hint_y=None, height=dp(52) + dp(34) + dp(16),
                         padding=(dp(16), dp(8), dp(16), 0))
        head.add_widget(bar)
        head.add_widget(status)
        box = BoxLayout(orientation='vertical')
        for w in (head, Rule(color=(fg[0], fg[1], fg[2], 0.16), thick=1), scroll):
            box.add_widget(w)
        popup = self.app.make_popup('Пошук', box, (1, 0.88))

        def jump(hit):
            popup.dismiss()
            self.go_to_pos((hit['b'], hit['o']))
            self.found = (hit['b'], hit['o'], hit['e'])      # підсвічуємо знайдене на сторінці
            self.show_menu(False)
            self.render()

        def row(hit):
            page = self._hit_page(hit) + 1
            where = escape_markup(self.chapter_at(hit['b']) or 'Початок')
            text = '[size=%d]%s  ·  стор. %d[/size]\n%s[b]%s[/b]%s' % (
                int(sp(12)), where, page, escape_markup(hit['pre']), escape_markup(hit['m']),
                escape_markup(hit['post']))
            b = Button(background_normal='', background_down='', background_color=(0, 0, 0, 0),
                       size_hint_y=None, height=ROW_H, markup=True, text=text, color=fg,
                       font_size=sp(15), halign='left', valign='middle',
                       padding=(dp(20), dp(8)))
            b.bind(width=lambda w, v: setattr(w, 'text_size', (v - dp(40), None)))
            b.bind(texture_size=lambda w, ts: setattr(w, 'height', max(dp(64), ts[1] + dp(24))))
            b.bind(on_release=lambda *_: jump(hit))
            return b

        def run():
            q = search.normalize_query(field.input.text)
            self._last_query = field.input.text
            lst.clear_widgets()
            scroll.scroll_y = 1.0
            field.input.focus = False                    # ховає клавіатуру, щоб було видно список
            if len(q) < search.MIN_LEN:
                status.text = 'Введіть щонайменше %d символи' % search.MIN_LEN
                return
            hits, cut = self.run_search(q)
            if not hits:
                status.text = 'Нічого не знайдено'
                return
            status.text = ('Перші %d збігів — уточніть запит' % len(hits) if cut
                           else 'Знайдено: %d' % len(hits))
            for h in hits:
                lst.add_widget(row(h))
                lst.add_widget(Rule(color=(fg[0], fg[1], fg[2], 0.14), thick=1))

        self._modal_popup, self._modal_scroll = popup, scroll
        popup.bind(on_dismiss=lambda *_: setattr(self, '_modal_scroll', None))
        popup.open()
        if self._last_query:
            field.input.text = self._last_query
            run()
        else:
            Clock.schedule_once(lambda _dt: setattr(field.input, 'focus', True), 0.2)
        self._search_ui = {'field': field, 'status': status, 'list': lst, 'run': run}
