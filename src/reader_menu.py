"""Меню читалки (верхня й нижня панелі) і зміст."""
from bisect import bisect_right

from kivy.clock import Clock
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.utils import escape_markup

from widgets import BgBox, IconTab, RowButton, Rule, SeekBar, make_scroll


class MenuMixin:
    """Примішується до ReaderScreen."""

    def _build_menu(self):
        fg = (0, 0, 0, 1)
        self.top_bar = BgBox(orientation='vertical', size_hint=(1, None), height=dp(57),
                             pos_hint={'top': 1})
        row = BoxLayout(padding=(dp(4), dp(4)))
        self.back_btn = IconTab(fg, 'back', size_hint_x=None, width=dp(52))
        self.back_btn.bind(on_release=lambda *_: self.leave())
        self.title_lbl = Label(halign='center', valign='middle', shorten=True,
                               shorten_from='right', bold=True, font_size=sp(16))
        self.title_lbl.bind(size=lambda w, s: setattr(w, 'text_size', s))
        self.search_btn = IconTab(fg, 'search', size_hint_x=None, width=dp(52))
        self.search_btn.bind(on_release=lambda *_: self.show_search())
        self.bm_btn = IconTab(fg, 'bookmark', size_hint_x=None, width=dp(52))
        self.bm_btn.bind(on_release=lambda *_: self.toggle_bookmark())
        for w in (self.back_btn, self.title_lbl, self.search_btn, self.bm_btn):
            row.add_widget(w)
        self.top_rule = Rule()
        self.top_bar.add_widget(row)
        self.top_bar.add_widget(self.top_rule)

        self.bottom_bar = BgBox(orientation='vertical', size_hint=(1, None),
                                height=dp(157), pos_hint={'x': 0, 'y': 0})
        self.bottom_rule = Rule()
        info = BoxLayout(size_hint_y=None, height=dp(32), padding=(dp(20), dp(8), dp(20), 0))
        self.info_l = Label(font_size=sp(13), halign='left', valign='middle', shorten=True,
                            shorten_from='right')
        self.info_r = Label(font_size=sp(13), halign='right', valign='middle',
                            size_hint_x=None, width=dp(150))
        for lb in (self.info_l, self.info_r):
            lb.bind(size=lambda w, s: setattr(w, 'text_size', s))
            info.add_widget(lb)
        self.seek = SeekBar(self._seek_done, self._seek_preview, size_hint_y=None,
                            height=dp(44))
        row = BoxLayout(size_hint_y=None, height=dp(68), padding=(dp(12), dp(4)), spacing=dp(8))
        self.btns = {'bookmark': self.bm_btn, 'search': self.search_btn}
        for key, icon, label, cb in (('toc', 'list', 'Зміст', self.show_toc),
                                     ('notes', 'notes', 'Нотатки', self.show_notes),
                                     ('settings', 'aa', 'Вигляд', self.show_settings)):
            b = IconTab(fg, icon, label)
            b.bind(on_release=lambda _w, f=cb: f())
            self.btns[key] = b
            row.add_widget(b)
        for w in (self.bottom_rule, info, self.seek, row):
            self.bottom_bar.add_widget(w)

    def show_menu(self, show):
        if show == self.menu_visible:
            return
        self.menu_visible = show
        if show:
            self.title_lbl.text = self.book.title if self.book else ''
            self._refresh_menu_labels()
            self.seek.set(self.idx, len(self.pages) - 1)
            self.root_f.add_widget(self.top_bar)
            self.root_f.add_widget(self.bottom_bar)
        else:
            self.root_f.remove_widget(self.top_bar)
            self.root_f.remove_widget(self.bottom_bar)

    def _seek_marks(self):
        """Штрихи закладок на повзунку: сторінка, на якій лежить кожна закладка."""
        if not self.page_pos:
            return
        e = self.entry or {}
        self.seek.set_marks(max(0, bisect_right(self.page_pos, (b['b'], b['o'])) - 1)
                            for b in e.get('bm', ()))

    def _refresh_menu_labels(self):
        fg = self.app.colors[1]
        e = self.entry or {}
        self.bm_btn.set_state(fg=fg, filled=self.has_bookmark())
        self.back_btn.set_state(fg=fg)
        self.search_btn.set_state(fg=fg)
        for k in ('toc', 'settings'):
            self.btns[k].set_state(fg=fg)
        n = len(e.get('bm', ())) + len(e.get('hl', ()))
        self.btns['notes'].set_state(fg=fg, text='Нотатки · %d' % n if n else 'Нотатки')
        self._seek_marks()
        self._refresh_info()

    def _refresh_info(self):
        """Підпис над повзунком: розділ ліворуч, прогрес праворуч."""
        if not self.pages or not self.book:
            return
        fg = self.app.colors[1]
        self.info_l.color = self.info_r.color = (fg[0], fg[1], fg[2], 0.75)
        ci = bisect_right(self.chap_blocks, self.page_pos[self.idx][0]) - 1
        n = len(self.book.chapters)
        name = self.chapter_at(self.page_pos[self.idx][0])
        self.info_l.text = ('Розділ %d · %s' % (ci + 1, name) if n > 1 and ci >= 0 else name)
        self.info_r.text = '%d з %d' % (self.idx + 1, len(self.pages))

    def show_toc(self):
        if not self.book:
            return
        bg, fg = self.app.colors
        scroll = make_scroll(fg)
        lst = BoxLayout(orientation='vertical', size_hint_y=None)
        lst.bind(minimum_height=lst.setter('height'))
        popup = self.app.make_popup('Зміст', scroll, (1, 0.8))
        chapters = self.book.chapters or [('Початок', 0)]
        ci = bisect_right(self.chap_blocks, self.page_pos[self.idx][0]) - 1 if self.pages else -1
        for i, (title, block) in enumerate(chapters):
            mark = '[b]%s[/b]' if i == ci else '%s'
            b = RowButton(text=mark % escape_markup(title), size_hint_y=None, height=dp(52),
                          color=fg)
            b.bind(on_release=lambda _w, bl=block: (popup.dismiss(), self.go_to_block(bl),
                                                    self.show_menu(False)))
            lst.add_widget(b)
            lst.add_widget(Rule(color=(fg[0], fg[1], fg[2], 0.14), thick=1))
        scroll.add_widget(lst)
        self._modal_popup, self._modal_scroll = popup, scroll
        popup.bind(on_dismiss=lambda *_: setattr(self, '_modal_scroll', None))

        def focus_current(_dt):
            """Відкриває зміст одразу на поточному розділі."""
            room = lst.height - scroll.height
            if room > 0 and ci > 0:
                y = ci * lst.height / len(chapters) - scroll.height / 2
                scroll.scroll_y = 1.0 - min(1.0, max(0.0, y / room))
        popup.open()
        Clock.schedule_once(focus_current, 0)
