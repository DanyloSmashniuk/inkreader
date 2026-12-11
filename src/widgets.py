"""Загальні віджети Kivy: фон, лінії, кнопки, повзунок, картинки, кеш текстур слів."""
import logging
import math
import os
import sys

from kivy.core.image import Image as CoreImage
from kivy.core.text import Label as CoreLabel
from kivy.effects.scroll import ScrollEffect
from kivy.graphics import Color, Ellipse, Line, Mesh, Rectangle, RenderContext, RoundedRectangle
from kivy.lang import Builder
from kivy.metrics import dp, sp
from kivy.properties import ListProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.utils import escape_markup, get_hex_from_color

log = logging.getLogger(__name__)


class Bg:
    def init_bg(self, color):
        with self.canvas.before:
            self._bgc = Color(*color)
            self._bgr = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._upd_bg, size=self._upd_bg)

    def _upd_bg(self, *_):
        self._bgr.pos = self.pos
        self._bgr.size = self.size

    def set_bg(self, color):
        self._bgc.rgba = color


class BgBox(Bg, BoxLayout):
    def __init__(self, color=(0, 0, 0, 1), **kw):
        BoxLayout.__init__(self, **kw)
        self.init_bg(color)


class BgFloat(Bg, FloatLayout):
    def __init__(self, color=(0, 0, 0, 1), **kw):
        FloatLayout.__init__(self, **kw)
        self.init_bg(color)


class Rule(Widget):
    """Тонка лінія-розділювач (замість заливки великих областей)."""

    def __init__(self, color=(0, 0, 0, 1), thick=2, **kw):
        kw.setdefault('size_hint_y', None)
        kw['height'] = max(1, int(dp(thick)))
        super().__init__(**kw)
        with self.canvas:
            self._c = Color(*color)
            self._r = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._upd, size=self._upd)

    def _upd(self, *_):
        self._r.pos, self._r.size = self.pos, self.size

    def set_color(self, color):
        self._c.rgba = color


def flat_button(text, cb, color=(0, 0, 0, 1), **kw):
    """Плоска кнопка: без фону, анімацій і підсвічування натискання."""
    b = Button(text=text, background_normal='', background_down='',
               background_color=(0, 0, 0, 0), color=color, halign='center',
               on_release=lambda *_: cb(), **kw)
    return b


def make_scroll(fg):
    """Список, який гортається колесом, пальцем і перетягуванням смуги справа (важливо для DeX)."""
    return ScrollView(effect_cls=ScrollEffect, bar_width=dp(10), bar_color=fg,
                      bar_inactive_color=(fg[0], fg[1], fg[2], 0.45),
                      scroll_type=['bars', 'content'], scroll_wheel_distance=dp(90))


def scroll_by(sv, px):
    """Зсуває список на px пікселів: додатне значення вгору, від'ємне вниз."""
    child = sv.children[0] if sv.children else None
    room = (child.height - sv.height) if child else 0
    if room > 0:
        sv.scroll_y = min(1.0, max(0.0, sv.scroll_y + px / room))


class RowButton(Button):
    def __init__(self, **kw):
        super().__init__(markup=True, halign='left', valign='middle',
                         background_normal='', background_down='',
                         background_color=(0, 0, 0, 0), **kw)
        self.bind(size=lambda w, s: setattr(w, 'text_size', (s[0] - dp(36), s[1])))
        self.padding_x = dp(24)


class ClampLabel(Label):
    """Підпис, що переноситься максимум на `lines` рядків; зайве замінює «…» (у Kivy max_lines не працює)."""

    def __init__(self, text, lines=2, **kw):
        kw.setdefault('halign', 'left')
        super().__init__(**kw)
        self.full, self.lines = text, lines
        self.bind(width=self._fit, font_size=self._fit)
        self._fit()

    def _height(self, text, width):
        lb = CoreLabel(text=text, font_size=self.font_size, bold=self.bold, text_size=(width, None))
        lb.refresh()
        return lb.texture.height if lb.texture else 0

    def _fit(self, *_):
        w = self.width
        if w <= 1:
            self.text = self.full
            return
        self.text_size = (w, self.height if self.height > 1 else None)
        one = self._height('Ay', w)
        limit = one * self.lines + 1
        if self._height(self.full, w) <= limit:
            self.text = self.full
            return
        lo, hi = 0, len(self.full)
        while lo < hi:                       # найдовший початок, що вміщується разом із «…»
            mid = (lo + hi + 1) // 2
            if self._height(self.full[:mid].rstrip() + '…', w) <= limit:
                lo = mid
            else:
                hi = mid - 1
        self.text = self.full[:lo].rstrip() + '…'


class Tile(Button):
    """Плитка параметра: дрібна назва зверху, значення нижче; рамка, підсвітка при натисканні."""

    def __init__(self, fg, **kw):
        kw.setdefault('halign', 'left')
        super().__init__(markup=True, valign='middle', background_normal='',
                         background_down='', background_color=(0, 0, 0, 0), color=fg, **kw)
        self.fg = fg
        with self.canvas.before:
            self._fill_c = Color(fg[0], fg[1], fg[2], 0)
            self._fill = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        with self.canvas.after:
            Color(fg[0], fg[1], fg[2], 0.55)
            self._edge = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(10)),
                              width=1.1)
        self.bind(pos=self._upd, size=self._upd, state=self._press)

    def set_texts(self, name, value):
        hexa = get_hex_from_color((self.fg[0], self.fg[1], self.fg[2], 0.7))
        self.text = '[size=%d][color=%s]%s[/color][/size]\n[b]%s[/b]' % (
            int(sp(12)), hexa, escape_markup(name), escape_markup(value))

    def _upd(self, *_):
        self._fill.pos, self._fill.size = self.pos, self.size
        self._edge.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(10))
        self.text_size = (self.width - dp(20), self.height)

    def _press(self, _w, state):
        self._fill_c.a = 0.16 if state == 'down' else 0


def _line_w():
    return max(1.4, dp(1.7))


def draw_icon(name, cx, cy, size, filled=False):
    """Малює іконку лініями в поточному кольорі (Color має бути вже задано). Сітка 24×24, як в SVG."""
    u = size / 24.0
    x0, y0 = cx - size / 2.0, cy + size / 2.0

    def P(*pts):
        out = []
        for i in range(0, len(pts), 2):
            out += [x0 + pts[i] * u, y0 - pts[i + 1] * u]
        return out
    w = _line_w()
    if name == 'back':
        Line(points=P(15, 5, 8, 12, 15, 19), width=w, cap='round', joint='round')
    elif name == 'list':
        for a, b, y in ((4, 20, 6), (4, 20, 12), (4, 14, 18)):
            Line(points=P(a, y, b, y), width=w, cap='round')
    elif name == 'notes':
        Line(points=P(6, 4, 15, 4, 18, 7, 18, 20, 6, 20), width=w, close=True, joint='round')
        Line(points=P(9, 11, 15, 11), width=w, cap='round')
        Line(points=P(9, 15, 15, 15), width=w, cap='round')
    elif name == 'bookmark':
        pts = P(7, 4, 17, 4, 17, 20, 12, 16, 7, 20)
        if filled:
            fan = P(12, 2) + [0, 0]
            verts = []
            for px, py in [(fan[0], fan[1])] + list(zip(pts[0::2], pts[1::2])) + [(pts[0], pts[1])]:
                verts += [px, py, 0, 0]
            Mesh(vertices=verts, indices=list(range(len(verts) // 4)), mode='triangle_fan')
        Line(points=pts, width=w, close=True, joint='round')
    elif name == 'sun':
        Line(circle=(cx, cy, 4.2 * u), width=w)
        for k in range(8):
            a = k * math.pi / 4
            Line(points=[cx + 7.2 * u * math.cos(a), cy + 7.2 * u * math.sin(a),
                         cx + 10 * u * math.cos(a), cy + 10 * u * math.sin(a)], width=w, cap='round')
    elif name == 'plus':
        Line(points=P(12, 5, 12, 19), width=w, cap='round')
        Line(points=P(5, 12, 19, 12), width=w, cap='round')
    elif name == 'aa':
        Line(points=P(3, 19, 8, 6, 13, 19), width=w, cap='round', joint='round')
        Line(points=P(5, 14, 11, 14), width=w, cap='round')
        Line(points=P(15, 19, 18.5, 11, 22, 19), width=w, cap='round', joint='round')
        Line(points=P(16.2, 16.5, 20.8, 16.5), width=w, cap='round')


class IconTab(Button):
    """Кнопка з іконкою (намальована лініями) і підписом під нею; без підпису іконка по центру."""

    def __init__(self, fg, icon, text='', icon_size=None, **kw):
        kw.setdefault('font_size', sp(12))
        super().__init__(text=text, halign='center', valign='bottom', background_normal='',
                         background_down='', background_color=(0, 0, 0, 0), color=fg, **kw)
        self.fg, self.icon, self.filled = fg, icon, False
        self.icon_size = icon_size or dp(26)
        with self.canvas.before:
            self._fill_c = Color(fg[0], fg[1], fg[2], 0)
            self._fill = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
        self.bind(pos=self._upd, size=self._upd, state=self._press)

    def set_state(self, fg=None, icon=None, filled=None, text=None):
        if fg is not None:
            self.fg = fg
            self.color = fg
            self._fill_c.rgb = fg[:3]
        if icon is not None:
            self.icon = icon
        if filled is not None:
            self.filled = filled
        if text is not None:
            self.text = text
        self._upd()

    def _upd(self, *_):
        self._fill.pos, self._fill.size = self.pos, self.size
        self.text_size = (self.width, self.height - dp(8))
        cy = self.top - dp(10) - self.icon_size / 2.0 if self.text else self.center_y
        self.canvas.after.clear()
        with self.canvas.after:
            Color(*self.fg)
            draw_icon(self.icon, self.center_x, cy, self.icon_size, self.filled)

    def _press(self, _w, state):
        self._fill_c.a = 0.16 if state == 'down' else 0


class PillButton(Button):
    """Кнопка-«пілюля»: суцільна (головна дія) або з рамкою (закрити)."""

    def __init__(self, fg, bg, text, filled=False, **kw):
        kw.setdefault('size_hint', (None, None))
        kw.setdefault('size', (dp(104), dp(44)))
        super().__init__(text=text, font_size=sp(15), bold=True, background_normal='',
                         background_down='', background_color=(0, 0, 0, 0),
                         color=bg if filled else fg, **kw)
        self.fg, self.bg, self.filled = fg, bg, filled
        with self.canvas.before:
            self._fc = Color(fg[0], fg[1], fg[2], 1 if filled else 0)
            self._fr = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(22)])
        with self.canvas.after:
            self._edge_c = Color(fg[0], fg[1], fg[2], 1)
            self._edge = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(22)),
                              width=dp(1.4))
        self.bind(pos=self._upd, size=self._upd, state=self._press)

    def _upd(self, *_):
        self._fr.pos, self._fr.size = self.pos, self.size
        self._edge.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(22))

    def recolor(self, fg, bg):
        self.fg, self.bg = fg, bg
        self.color = bg if self.filled else fg
        self._fc.rgba = (fg[0], fg[1], fg[2], 1 if self.filled else 0)
        self._edge_c.rgba = fg

    def _press(self, _w, state):
        if not self.filled:
            self._fc.a = 0.14 if state == 'down' else 0


class Segmented(BoxLayout):
    """Ряд варіантів в одній рамці: вибраний залитий. Один дотик ставить значення."""

    def __init__(self, fg, bg, options, value, on_pick, **kw):
        kw.setdefault('size_hint_y', None)
        kw.setdefault('height', dp(44))
        super().__init__(orientation='horizontal', **kw)
        self.fg, self.bg, self.options, self.value, self.on_pick = fg, bg, options, value, on_pick
        self.segs = {}
        n = len(options)
        r = dp(12)
        for i, (key, label) in enumerate(options):
            rad = [r if i == 0 else 0, r if i == n - 1 else 0, r if i == n - 1 else 0,
                   r if i == 0 else 0]
            b = Button(text=label, font_size=sp(14), background_normal='', background_down='',
                       background_color=(0, 0, 0, 0), color=fg, halign='center', valign='middle')
            with b.canvas.before:
                b._fc = Color(fg[0], fg[1], fg[2], 0)
                b._fr = RoundedRectangle(pos=b.pos, size=b.size, radius=rad)
            b.bind(pos=lambda w, v: setattr(w._fr, 'pos', v), size=self._sized)
            b.bind(on_release=lambda _w, k=key: self._pick(k))
            self.segs[key] = b
            self.add_widget(b)
        with self.canvas.after:
            Color(fg[0], fg[1], fg[2], 1)
            self._edge = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, r), width=dp(1.4))
            self._sep_c = Color(fg[0], fg[1], fg[2], 0.35)
            self._seps = [Line(points=[0, 0, 0, 0], width=1) for _ in range(n - 1)]
        self.bind(pos=self._upd, size=self._upd)
        self._paint()

    def _sized(self, w, s):
        w._fr.size = s
        w.text_size = (s[0] - dp(4), s[1])

    def _upd(self, *_):
        self._edge.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(12))
        for i, ln in enumerate(self._seps):
            x = self.x + self.width * (i + 1) / len(self.options)
            ln.points = [x, self.y + dp(8), x, self.top - dp(8)]

    def _paint(self):
        for key, b in self.segs.items():
            on = key == self.value
            b._fc.a = 1 if on else 0
            b.color = self.bg if on else self.fg
            b.bold = on

    def set_value(self, key):
        self.value = key
        self._paint()

    def _pick(self, key):
        self.set_value(key)
        self.on_pick(key)


class Choice(BoxLayout):
    """Segmented для кількох варіантів: більше чотирьох розкладаються на два ряди."""

    def __init__(self, fg, bg, options, value, on_pick, **kw):
        kw.setdefault('size_hint_y', None)
        super().__init__(orientation='vertical', spacing=dp(8), **kw)
        n = len(options)
        rows = [options] if n <= 4 else [options[:(n + 1) // 2], options[(n + 1) // 2:]]
        self.rows = [Segmented(fg, bg, r, value, self._pick) for r in rows]
        self.on_pick, self.value = on_pick, value
        for r in self.rows:
            self.add_widget(r)
        self.height = len(rows) * dp(44) + (len(rows) - 1) * dp(8)

    def set_value(self, key):
        self.value = key
        for r in self.rows:
            r.set_value(key)

    def _pick(self, key):
        self.set_value(key)
        self.on_pick(key)


class Toggle(Widget):
    """Перемикач «увімкнено/вимкнено» (бігунок із заливкою)."""

    def __init__(self, fg, bg, value, on_change, **kw):
        kw.setdefault('size_hint', (None, None))
        kw.setdefault('size', (dp(52), dp(30)))
        super().__init__(**kw)
        self.fg, self.bg, self.value, self.on_change = fg, bg, bool(value), on_change
        self.bind(pos=self._draw, size=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        h = self.height
        with self.canvas:
            Color(*self.fg)
            if self.value:
                RoundedRectangle(pos=self.pos, size=self.size, radius=[h / 2])
            else:
                Line(rounded_rectangle=(self.x, self.y, self.width, h, h / 2), width=dp(1.4))
            kn = h - dp(8)
            kx = self.right - dp(4) - kn if self.value else self.x + dp(4)
            Color(*(self.bg if self.value else self.fg))
            Ellipse(pos=(kx, self.y + dp(4)), size=(kn, kn))

    def on_touch_down(self, t):
        if self.collide_point(*t.pos):
            t.grab(self)
            return True
        return False

    def on_touch_up(self, t):
        if t.grab_current is self:
            t.ungrab(self)
            if self.collide_point(*t.pos):
                self.value = not self.value
                self._draw()
                self.on_change(self.value)
            return True
        return False


class RoundCard(BoxLayout):
    """Карта із заокругленими кутами й рамкою: аркуш знизу (кути лише зверху) або картка."""

    def __init__(self, bg, fg, sheet=True, **kw):
        super().__init__(**kw)
        self.sheet = sheet
        r = dp(20)
        self._rad = [r, r, 0, 0] if sheet else [r] * 4
        with self.canvas.before:
            self._bc = Color(*bg)
            self._br = RoundedRectangle(pos=self.pos, size=self.size, radius=self._rad)
        with self.canvas.after:
            self._ec = Color(*fg)
            self._edge = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, r, r, r, r),
                              width=dp(1.4))
        self.bind(pos=self._upd, size=self._upd)

    def recolor(self, bg, fg):
        self._bc.rgba, self._ec.rgba = bg, fg

    def _upd(self, *_):
        self._br.pos, self._br.size = self.pos, self.size
        r = dp(20)
        if self.sheet:      # нижня межа за екраном: лінії знизу не видно
            self._edge.rounded_rectangle = (self.x, self.y - dp(8), self.width, self.height + dp(8),
                                            r, r, 0, 0)
        else:
            self._edge.rounded_rectangle = (self.x, self.y, self.width, self.height, r, r, r, r)


Builder.load_string('''
<HandleBar>:
    canvas:
        Color:
            rgba: self.fg[0], self.fg[1], self.fg[2], 0.35
        RoundedRectangle:
            pos: self.x, self.center_y - dp(2)
            size: self.width, dp(4)
            radius: [dp(2)]
''')


class HandleBar(Widget):
    fg = ListProperty([0, 0, 0, 1])


class Handle(BoxLayout):
    """«Ручка» аркуша зверху: смужка 40dp посередині."""

    def __init__(self, fg, **kw):
        kw.setdefault('size_hint_y', None)
        kw.setdefault('height', dp(16))
        super().__init__(orientation='horizontal', **kw)
        self.add_widget(Widget())
        self.add_widget(HandleBar(fg=list(fg), size_hint_x=None, width=dp(40)))
        self.add_widget(Widget())


def sheet_header(title, fg, bg, label, on_close, filled=False):
    """Ручка + рядок «заголовок ліворуч, кнопка праворуч» (спільний вигляд усіх аркушів)."""
    box = BoxLayout(orientation='vertical', size_hint_y=None, height=dp(16) + dp(56))
    box.add_widget(Handle(fg))
    row = BoxLayout(size_hint_y=None, height=dp(56), padding=(dp(24), dp(6), dp(8), dp(6)))
    lbl = Label(text=title, bold=True, color=fg, font_size=sp(18), halign='left', valign='middle')
    lbl.bind(size=lambda w, s: setattr(w, 'text_size', s))
    row.add_widget(lbl)
    row.add_widget(PillButton(fg, bg, label, filled=filled, on_release=lambda *_: on_close()))
    box.add_widget(row)
    return box


class ModalSheet(ModalView):
    """Вікно-аркуш: знизу на всю ширину (sheet) або картка по центру. Те саме API, що в Popup."""

    def __init__(self, title, content, fg, bg, bottom=0, sheet=True, height=0.88, **kw):
        super().__init__(size_hint=(1, height) if sheet else (0.88, None),
                         pos_hint={'x': 0, 'y': 0} if sheet else {'center_x': 0.5, 'center_y': 0.5},
                         background='', background_color=(0, 0, 0, 0), overlay_color=(0, 0, 0, 0.35),
                         auto_dismiss=True, **kw)
        self.content = content
        card = RoundCard(bg, fg, sheet=sheet, orientation='vertical', padding=(0, 0, 0, bottom))
        card.add_widget(sheet_header(title, fg, bg, 'Закрити', self.dismiss))
        card.add_widget(Rule(color=(fg[0], fg[1], fg[2], 0.16), thick=1))
        card.add_widget(content)
        if not sheet:
            card.size_hint_y = None
            card.height = dp(230)
            self.size_hint_y = None
            self.height = dp(230)
        self.add_widget(card)


def _icon_path():
    base = getattr(sys, '_MEIPASS', None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, 'icon.png')


ICON_PATH = _icon_path()
PAGE_CH = 1800   # знаків на одну «сторінку» документа


class SeekBar(Widget):
    """Однотонний повзунок для e-ink: тонка лінія, заповнена частина, квадратний «язичок»."""

    def __init__(self, on_change, on_preview=None, **kw):
        super().__init__(**kw)
        self.on_change, self.on_preview = on_change, on_preview
        self.vmax, self.value = 1, 0
        self.marks = []                       # значення (номери сторінок), де стоять закладки
        self.fg = (0, 0, 0, 1)
        self._drag = False
        self.bind(pos=self._draw, size=self._draw)

    def set(self, value, vmax):
        if not self._drag:
            self.value, self.vmax = value, max(1, vmax)
            self._draw()

    def set_marks(self, marks):
        marks = sorted(set(marks))
        if marks != self.marks:
            self.marks = marks
            self._draw()

    def set_color(self, fg):
        self.fg = fg
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        pad = dp(14)
        w = max(1, self.width - 2 * pad)
        cx = self.x + pad + w * (self.value / self.vmax)
        cy = self.center_y
        th = max(2, int(dp(2)))
        k = dp(16)
        with self.canvas:
            Color(self.fg[0], self.fg[1], self.fg[2], 0.35)
            Rectangle(pos=(self.x + pad, cy - th / 2), size=(w, th))
            Color(*self.fg)
            Rectangle(pos=(self.x + pad, cy - th), size=(cx - self.x - pad, th * 2))
            for m in self.marks:              # закладки: штрихи над лінією, «язичок» їх не закриває
                mx = self.x + pad + w * (m / self.vmax)
                Rectangle(pos=(mx - dp(1.5), cy + dp(9)), size=(dp(3), dp(12)))
            Rectangle(pos=(cx - k / 2, cy - k / 2), size=(k, k))

    def _from_x(self, x):
        pad = dp(14)
        frac = min(1.0, max(0.0, (x - self.x - pad) / max(1, self.width - 2 * pad)))
        return int(round(frac * self.vmax))

    def on_touch_down(self, t):
        if self.collide_point(*t.pos):
            t.grab(self)
            self._drag = True
            self.value = self._from_x(t.x)
            self._draw()
            if self.on_preview:
                self.on_preview(self.value)
            return True
        return False

    def on_touch_move(self, t):
        if t.grab_current is self:
            self.value = self._from_x(t.x)
            self._draw()
            if self.on_preview:
                self.on_preview(self.value)
            return True
        return False

    def on_touch_up(self, t):
        if t.grab_current is self:
            t.ungrab(self)
            self._drag = False
            self.value = self._from_x(t.x)
            self._draw()
            self.on_change(self.value)
            return True
        return False


_GRAY_FS = '''
$HEADER$
uniform float contrast;
void main(void) {
    vec4 c = frag_color * texture2D(texture0, tex_coord0);
    float g = dot(c.rgb, vec3(0.299, 0.587, 0.114));
    g = clamp((g - 0.5) * contrast + 0.5, 0.0, 1.0);
    gl_FragColor = vec4(g, g, g, c.a);
}
'''


class Pic(Widget):
    """Картинка зі збереженням пропорцій. gray=True: чорно-біла з підвищеним контрастом (e-ink)."""

    def __init__(self, source, gray=False, **kw):
        gray_ok = False
        if gray:
            try:
                ctx = RenderContext(use_parent_projection=True,
                                    use_parent_modelview=True,
                                    use_parent_frag_modelview=True)
                ctx.shader.fs = _GRAY_FS
                if ctx.shader.success:
                    self.canvas = ctx
                    gray_ok = True
            except Exception as e:  # noqa: BLE001 — помилки GL/шейдера в Kivy не мають спільного типу
                log.warning('шейдер відтінків сірого недоступний: %s', e)
                gray_ok = False
        super().__init__(**kw)
        try:
            self._tex = CoreImage(source).texture
        except Exception as e:  # noqa: BLE001 — декодери зображень Kivy кидають різні типи
            log.warning('не вдалося завантажити зображення %s: %s', source, e)
            self._tex = None
        with self.canvas:
            Color(1, 1, 1, 1)
            self._r = Rectangle(texture=self._tex, pos=self.pos, size=self.size)
        if gray_ok:
            self.canvas['contrast'] = 1.3
        self.bind(pos=self._upd, size=self._upd)
        self._upd()

    def _upd(self, *_):
        if not self._tex:
            return
        tw, th = self._tex.size
        k = min(self.width / tw, self.height / th)
        w, h = tw * k, th * k
        self._r.size = (w, h)
        self._r.pos = (self.x + (self.width - w) / 2, self.y + (self.height - h) / 2)


class Faces:
    """Шрифти: вимірювання слів і кеш текстур (слова малюємо по одному — це дає
    рівне вирівнювання по ширині й піксель-в-піксель чіткі позиції)."""

    def __init__(self, family, size, bold=False):
        self.family = family
        self.bold = bold
        self.fs = max(8, int(round(size)))
        self.hfs = int(round(self.fs * 1.14))
        self._w, self._t = {}, {}
        self._m = {False: CoreLabel(font_name=family, font_size=self.fs, bold=bold),
                   True: CoreLabel(font_name=family, font_size=self.hfs, bold=True)}
        self.space = {h: max(2.0, self.width('a a', h) - self.width('aa', h))
                      for h in (False, True)}

    def width(self, word, heading=False):
        k = (word, heading)
        v = self._w.get(k)
        if v is None:
            v = self._m[heading].get_extents(word)[0]
            self._w[k] = v
        return v

    def line_height(self):
        return self._m[False].get_extents('Ay')[1]

    def texture(self, word, heading=False):
        k = (word, heading)
        t = self._t.get(k)
        if t is None:
            lbl = CoreLabel(text=word, font_name=self.family,
                            font_size=self.hfs if heading else self.fs,
                            bold=heading or self.bold, color=(1, 1, 1, 1))
            lbl.refresh()
            t = lbl.texture
            if len(self._t) > 8000:
                self._t.clear()
            self._t[k] = t
        return t
