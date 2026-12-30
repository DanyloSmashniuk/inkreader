"""Закладки й виділення: чиста логіка без Kivy (легко перевіряється тестами).

Дані лежать у записі книги в бібліотеці:
    entry['bm'] — закладки: {'b': блок, 'o': зсув, 't': час, 'txt': початок сторінки, 'ch': розділ, 'pct': %}
    entry['hl'] — виділення: {'seg': [[блок, від, до], ...], 'txt': текст, 't': час}
Позиція — це (блок, зсув у тексті), а не номер сторінки, тому закладки й виділення
переживають зміну шрифту, полів та розміру екрана.
"""
import re
import time

import search

INF = (float('inf'), 0)


# --------------------------------------------------------------------- закладки

def bookmarks(entry):
    return entry.setdefault('bm', [])


def highlights(entry):
    return entry.setdefault('hl', [])


def page_bookmarks(entry, lo, hi=None):
    """Закладки, що лежать на сторінці [lo, hi): hi=None — остання сторінка."""
    top = hi if hi is not None else INF
    return [b for b in entry.get('bm', ()) if lo <= (b['b'], b['o']) < top]


def toggle_bookmark(entry, lo, hi, make):
    """Є закладка на сторінці — прибирає її, немає — додає (make() повертає новий запис).
    Повертає True, якщо закладку додано."""
    here = page_bookmarks(entry, lo, hi)
    bm = bookmarks(entry)
    if here:
        for b in here:
            bm.remove(b)
        return False
    bm.append(make())
    bm.sort(key=lambda b: (b['b'], b['o']))
    return True


def remove_bookmark(entry, bm):
    if bm in entry.get('bm', ()):
        entry['bm'].remove(bm)


def preview(text, off=0, limit=90):
    """Початок фрагмента одним рядком — підпис до закладки."""
    s = ' '.join(text[off:off + limit * 3].split())
    return s if len(s) <= limit else s[:limit].rstrip() + '…'


# -------------------------------------------------------------------- виділення

def segments(words):
    """words — [(блок, від, до)] у порядку читання → [[блок, від, до]] по одному на блок."""
    out = []
    for b, s, e in words:
        if out and out[-1][0] == b:
            out[-1][1] = min(out[-1][1], s)
            out[-1][2] = max(out[-1][2], e)
        else:
            out.append([b, s, e])
    return out


def selection_text(blocks, segs):
    """Текст виділення: один абзац — один рядок, пробіли нормалізовані."""
    parts = (' '.join(blocks[b][1][s:e].split()) for b, s, e in segs)
    return '\n'.join(p for p in parts if p)


def hl_index(entry):
    """{блок: [(від, до)]} — для швидкої перевірки слів під час малювання сторінки."""
    idx = {}
    for h in entry.get('hl', ()):
        for b, s, e in h['seg']:
            idx.setdefault(b, []).append((s, e))
    return idx


def overlaps(index, b, s, e):
    return any(s < he and e > hs for hs, he in index.get(b, ()))


def _hit(h, segs):
    return any(b == hb and s < he and e > hs
               for b, s, e in segs for hb, hs, he in h['seg'])


def add_highlight(entry, segs, text, now=None):
    """Додає виділення. Точний дублікат ігнорується. Повертає True, якщо додано."""
    segs = [list(s) for s in segs]
    hl = highlights(entry)
    if not segs or any(h['seg'] == segs for h in hl):
        return False
    hl.append({'seg': segs, 'txt': text, 't': now if now is not None else time.time()})
    hl.sort(key=lambda h: (h['seg'][0][0], h['seg'][0][1]))
    return True


def remove_highlights(entry, segs):
    """Знімає всі виділення, що перетинаються з segs. Повертає, скільки знято."""
    hl = entry.get('hl', [])
    gone = [h for h in hl if _hit(h, segs)]
    for h in gone:
        hl.remove(h)
    return len(gone)


def remove_highlight(entry, h):
    if h in entry.get('hl', ()):
        entry['hl'].remove(h)


def hl_start(h):
    b, s, _e = h['seg'][0]
    return (b, s)


# --------------------------------------------------------------------- міграція

def _text_len(blocks):
    return sum(len(t) for k, t in blocks if k in 'hpv')


def pos_at_fraction(blocks, frac):
    """(блок, зсув) на частці `frac` (0..1) довжини тексту книги."""
    total = _text_len(blocks)
    target = int(total * min(max(frac, 0.0), 1.0))
    acc, last = 0, (0, 0)
    for i, (k, t) in enumerate(blocks):
        if k not in 'hpv':
            continue
        last = (i, 0)
        if acc + len(t) > target:
            return i, max(0, target - acc)
        acc += len(t)
    return last


def _queries(txt):
    """Початки уривка, від довшого до коротшого (різати доводиться по межі слова)."""
    s = ' '.join((txt or '').replace('…', ' ').split())
    out = []
    for n in (60, 30, 16):
        if len(s) < 8:
            break
        q = s[:n]
        if len(s) > n and ' ' in q:
            q = q.rsplit(' ', 1)[0]
        if len(q) >= 6 and q not in out:
            out.append(q)
    return out


def locate(blocks, txt, near):
    """Знаходить у новому тексті місце за уривком. Серед збігів бере найближчий до блоку `near`.
    Повертає {'b','o','e'} або None."""
    for q in _queries(txt):
        hits, _cut = search.find(blocks, q, limit=search.MAX_HITS)
        if hits:
            return min(hits, key=lambda h: abs(h['b'] - near))
    return None


def _line_pattern(line):
    return re.compile(r'\s+'.join(re.escape(w) for w in line.split()), re.IGNORECASE)


def _locate_highlight(blocks, txt, near):
    """Нові сегменти виділення за його текстом (рядок = один абзац). None, якщо не знайдено."""
    lines = [ln for ln in (txt or '').split('\n') if ln.strip()]
    if not lines:
        return None
    first = locate(blocks, lines[0], near)
    if not first:
        return None
    b0 = first['b']
    m = _line_pattern(lines[0]).match(blocks[b0][1], first['o'])
    segs = [[b0, first['o'], m.end() if m else first['e']]]
    b = b0
    for ln in lines[1:]:
        pat = _line_pattern(ln)
        for nb in range(b + 1, min(len(blocks), b + 20)):
            if blocks[nb][0] in 'hpv':
                m = pat.search(blocks[nb][1])
                if m:
                    segs.append([nb, m.start(), m.end()])
                    b = nb
                    break
        else:
            break                                    # далі не знайшлося: лишаємо те, що є
    return segs


def migrate(entry, blocks):
    """Переносить позицію читання, закладки й виділення на нову нумерацію блоків (змінилась
    нормалізація тексту). Місце шукаємо за збереженим уривком тексту; закладку без знайденого
    уривка ставимо за відсотком книги, виділення без знайденого тексту прибираємо.
    Повертає {'bm': [усього, не збережено], 'hl': [усього, не збережено]} для повідомлення."""
    top = max(0, len(blocks) - 1)
    pct = entry.get('pct', 0) or 0
    entry['block'], entry['off'] = pos_at_fraction(blocks, pct / 100)
    lost_bm = lost_hl = 0
    old_bm, old_hl = list(entry.get('bm', ())), list(entry.get('hl', ()))
    keep = []
    for b in old_bm:
        hit = locate(blocks, b.get('txt'), min(b.get('b', 0), top))
        if hit:
            b['b'], b['o'] = hit['b'], hit['o']
        else:                                         # уривка не знайшли: за відсотком книги
            b['b'], b['o'] = pos_at_fraction(blocks, (b.get('pct', 0) or 0) / 100)
            lost_bm += 1
        keep.append(b)
    keep.sort(key=lambda x: (x['b'], x['o']))
    entry['bm'] = keep
    kept = []
    for h in old_hl:
        segs = _locate_highlight(blocks, h.get('txt'), min(h['seg'][0][0] if h.get('seg') else 0, top))
        if segs:
            h['seg'] = segs
            kept.append(h)
        else:
            lost_hl += 1
    kept.sort(key=lambda x: (x['seg'][0][0], x['seg'][0][1]))
    entry['hl'] = kept
    return {'bm': [len(old_bm), lost_bm], 'hl': [len(old_hl), lost_hl]}


# ----------------------------------------------------------------------- експорт

def export_markdown(title, author, entry, chapter_of, now=None):
    """Нотатки книги одним Markdown-текстом. chapter_of(блок) → назва розділу."""
    day = time.strftime('%Y-%m-%d', time.localtime(now if now is not None else time.time()))
    out = ['# %s' % (title or 'Без назви')]
    if author:
        out.append('*%s*' % author)
    out.append('\nЕкспортовано з InkReader, %s.' % day)
    bms, hls = entry.get('bm', []), entry.get('hl', [])
    if bms:
        out.append('\n## Закладки\n')
        for b in bms:
            ch = b.get('ch') or 'Початок'
            out.append('- **%s** (%d%%): %s' % (ch, b.get('pct', 0), b.get('txt', '')))
    if hls:
        out.append('\n## Виділення\n')
        for h in hls:
            ch = chapter_of(h['seg'][0][0]) or 'Початок'
            quote = '\n'.join('> ' + line for line in h['txt'].split('\n') if line)
            out.append('%s\n>\n> — *%s*\n' % (quote, ch))
    return '\n'.join(out).rstrip() + '\n'
