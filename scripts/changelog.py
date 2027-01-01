#!/usr/bin/env python3
"""Друкує розділ CHANGELOG.md для вказаної версії (заголовок `## <версія>` або `## <версія> (дата)`).

    scripts/changelog.py 0.2.1        # текст розділу
    scripts/changelog.py 0.2.1 --check   # лише перевірка: код виходу 1, якщо розділу немає або він порожній
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def section(text, version):
    """Текст розділу для версії без заголовка; '' якщо розділу немає."""
    body, found = [], False
    for line in text.splitlines():
        if line.startswith('## '):
            if found:
                break
            parts = line[3:].split()
            found = bool(parts) and parts[0] == version
            continue
        if found:
            body.append(line)
    return '\n'.join(body).strip()


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    version = argv[0]
    path = os.environ.get('CHANGELOG', os.path.join(ROOT, 'CHANGELOG.md'))
    try:
        with open(path, encoding='utf-8') as f:
            text = section(f.read(), version)
    except OSError as e:
        print('Не вдалося прочитати %s: %s' % (path, e), file=sys.stderr)
        return 1
    if not text:
        print('У CHANGELOG.md немає непорожнього розділу «## %s»' % version, file=sys.stderr)
        return 1
    if '--check' not in argv[1:]:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
