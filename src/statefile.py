"""Файл стану (state.json): надійний запис і читання, без Kivy.

* запис атомарний: спершу тимчасовий файл (з fsync), потім os.replace, тож обірваний
  процес не залишає напівзаписаний файл;
* перед заміною попередній вдалий файл копіюється в .bak (не частіше за BACKUP_EVERY секунд);
* читання: якщо основний файл пошкоджено, береться .bak; пошкоджений файл не стирається, а
  перейменовується в .corrupt, щоб наступне збереження його не затерло;
* запис іде під блокуванням файлу, а якщо стан змінив інший процес (друге вікно), зміни
  зливаються (merge), а не затираються.
"""
import contextlib
import json
import logging
import os
import shutil
import time

try:                                   # Linux, macOS, Android
    import fcntl
except ImportError:                    # Windows
    fcntl = None
try:
    import msvcrt
except ImportError:
    msvcrt = None

log = logging.getLogger('inkreader')

BACKUP_EVERY = 60                      # секунд між оновленнями .bak


def _bak(path):
    return path + '.bak'


def _read(path):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError('стан має бути об\'єктом JSON')
    return data


def signature(path):
    """(час зміни, розмір): за ним видно, що інший процес переписав файл."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def load(path):
    """→ (дані або None, джерело): 'main' | 'backup' | 'none' (файлу ще немає) | 'corrupt' (обидва зіпсовані)."""
    try:
        return _read(path), 'main'
    except FileNotFoundError:
        main_missing = True
    except (OSError, ValueError) as e:
        log.warning('основний файл стану пошкоджено (%s), пробуємо копію', e)
        main_missing = False
    try:
        data = _read(_bak(path))
    except FileNotFoundError:
        return (None, 'none') if main_missing else (None, 'corrupt')
    except (OSError, ValueError) as e:
        log.warning('копію стану теж пошкоджено: %s', e)
        return None, 'corrupt'
    if not main_missing:
        log.warning('стан відновлено з копії %s', _bak(path))
    return data, 'backup'


@contextlib.contextmanager
def locked(path):
    """Ексклюзивне блокування на час запису; якщо заблокувати не вдалося, працюємо без нього."""
    lock = None
    try:
        lock = open(path + '.lock', 'a+')
        if fcntl:
            fcntl.flock(lock, fcntl.LOCK_EX)
        elif msvcrt:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
    except OSError as e:
        log.warning('блокування стану недоступне: %s', e)
    try:
        yield
    finally:
        if lock is not None:
            try:
                if fcntl:
                    fcntl.flock(lock, fcntl.LOCK_UN)
                elif msvcrt:
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
            lock.close()


def write(path, data, now=None):
    """Атомарно записує data. Викликається під locked(). Кидає OSError/TypeError/ValueError."""
    text = json.dumps(data, ensure_ascii=False)          # спершу серіалізація: помилка не зачепить файли
    tmp = '%s.%d.tmp' % (path, os.getpid())
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            try:
                _read(path)
                good = True
            except (OSError, ValueError):
                good = False
            if good:
                _refresh_backup(path, now)
            else:                                        # не затираємо єдину копію пошкодженого файлу
                os.replace(path, path + '.corrupt')
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _refresh_backup(path, now=None):
    bak = _bak(path)
    now = time.time() if now is None else now
    try:
        if now - os.stat(bak).st_mtime < BACKUP_EVERY:
            return
    except OSError:
        pass
    try:
        tmp = bak + '.tmp'
        shutil.copyfile(path, tmp)
        os.replace(tmp, bak)
    except OSError as e:
        log.warning('копію стану не оновлено: %s', e)


def merge(disk, prefs, base_prefs, library, known):
    """Зливає стан з диска (міг змінити інший процес) із нашим.

    prefs, base_prefs — наші налаштування зараз і на момент читання: на диск потрапляють
    лише ті ключі, що ми справді змінили. library — наш список книг (змінюється на місці).
    known — шляхи книг, які ми бачили (читали з диска чи додавали): книга з диска, якої
    немає в known, додана іншим вікном і приєднується; якщо є в known, але нас у списку
    немає, ми самі її прибрали й не воскрешаємо.
    Повертає налаштування для запису."""
    out = dict(disk.get('prefs') or {})
    for k, v in prefs.items():
        if k not in base_prefs or base_prefs[k] != v:
            out[k] = v
        else:
            out.setdefault(k, v)
    mine = {e.get('path'): e for e in library}
    for e in disk.get('library') or []:
        p = e.get('path') if isinstance(e, dict) else None
        if not p:
            continue
        if p in mine:
            if e.get('t', 0) > mine[p].get('t', 0):      # там читали пізніше: беремо їхній прогрес і нотатки
                mine[p].clear()
                mine[p].update(e)
        elif p not in known and os.path.exists(p):
            library.append(e)
            known.add(p)
    return out
