"""Пошук по тексту книги: без Kivy, лише чисті функції (тестуються окремо)."""
import re

MIN_LEN = 2
MAX_HITS = 200
CTX_BEFORE = 36
CTX_AFTER = 64


def normalize_query(q):
    return ' '.join((q or '').split())


def _flat(text, start, end):
    """Фрагмент одним рядком; пробіл на краях зберігається (важливо: збіг може бути посеред слова)."""
    s = text[start:end]
    if not s.strip():
        return ' ' if s else ''
    return (' ' if s[0].isspace() else '') + ' '.join(s.split()) + (' ' if s[-1].isspace() else '')


def find(blocks, query, limit=MAX_HITS):
    """Усі входження `query` (без урахування регістру) в текстових блоках 'h'/'p'/'v'.

    Повертає (hits, truncated); hit = {'b': блок, 'o': зсув, 'pre', 'm', 'post'} — фрагмент
    розбито на текст до збігу, сам збіг і текст після нього (для виділення в списку).
    Пробіли в запиті й тексті порівнюються як один (перенос рядка = пробіл)."""
    q = normalize_query(query)
    if len(q) < MIN_LEN:
        return [], False
    pat = re.compile(r'\s+'.join(re.escape(w) for w in q.split()), re.IGNORECASE)
    hits = []
    for b, blk in enumerate(blocks):
        if blk[0] not in 'hpv':
            continue
        text = blk[1]
        for m in pat.finditer(text):
            if len(hits) >= limit:
                return hits, True
            s, e = m.start(), m.end()
            ds, de = s, e                                    # виділяємо ціле слово (інакше рядок рветься посеред слова)
            while ds > 0 and text[ds - 1].isalnum():
                ds -= 1
            while de < len(text) and text[de].isalnum():
                de += 1
            pre = _flat(text, max(0, ds - CTX_BEFORE * 2), ds)
            if len(pre) > CTX_BEFORE:
                cut = pre[-CTX_BEFORE:]
                if pre[-CTX_BEFORE - 1] != ' ' and ' ' in cut:      # не обрізаємо слово посередині
                    cut = cut.split(' ', 1)[1]
                pre = '…' + cut.lstrip()
            elif ds - CTX_BEFORE * 2 > 0:
                pre = '…' + pre
            post = _flat(text, de, de + CTX_AFTER * 2)
            if len(post) > CTX_AFTER:
                cut = post[:CTX_AFTER]
                if post[CTX_AFTER] != ' ' and ' ' in cut:
                    cut = cut.rsplit(' ', 1)[0]
                post = cut.rstrip() + '…'
            elif de + CTX_AFTER * 2 < len(text):
                post += '…'
            hits.append({'b': b, 'o': s, 'e': e, 'pre': pre, 'm': ' '.join(text[ds:de].split()), 'post': post})
    return hits, False
