"""InkReader: читалка EPUB/FB2 з режимом «електронні чорнила» (Kivy).

Верстку сторінок робить typeset.py, чистку «кривих» файлів — textfix.py,
переноси слів — hyph.py. Екрани: library.py, reader.py (меню, налаштування, жести — у сусідніх модулях);
тут — застосунок: стан, список книг, вікно. Android-код — у android_support.py.
"""
import logging
import os
import shutil
import sys
import threading
import time

os.environ.setdefault('SDL_VIDEO_X11_WMCLASS', 'InkReader')   # збігається з StartupWMClass ярлика

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.label import Label
from kivy.uix.screenmanager import NoTransition, ScreenManager
from kivy.utils import platform

import fonts
import notes
import statefile
from android_support import AndroidMixin
from book_loader import SUPPORTED_EXTS, load_book
from config import DATA_VERSION, DEFAULT_PREFS, VIEWS, palette
from file_browser import browse_books
from library import LibraryScreen
from reader import ReaderScreen
from widgets import ICON_PATH, ModalSheet

log = logging.getLogger('inkreader')

# ------------------------------------------------------------------- застосунок

class InkReaderApp(AndroidMixin, App):
    title = 'InkReader'
    icon = ICON_PATH

    @property
    def colors(self):
        return palette(self.prefs)

    def build(self):
        self.books_dir = os.path.join(self.user_data_dir, 'books')
        os.makedirs(self.books_dir, exist_ok=True)
        self.state_path = os.path.join(self.user_data_dir, 'state.json')
        self.prefs = dict(DEFAULT_PREFS)
        self.library = []
        self._load_state()
        self.desktop = platform in ('linux', 'win', 'macosx')
        self.android = platform == 'android'
        self.prefs.pop('win', None)     # старі версії зберігали розмір вікна — це могло виводити його за екран
        fonts.setup_fonts(self.user_data_dir)

        self.sm = ScreenManager(transition=NoTransition())   # жодної анімації
        self.library_screen = LibraryScreen(self, name='library')
        self.reader = ReaderScreen(self, name='reader')
        self.sm.add_widget(self.library_screen)
        self.sm.add_widget(self.reader)
        Window.bind(on_keyboard=self._on_key)
        self.show_library()
        # Android 15+/target API 35+: вікно малюється під рядком стану і панеллю навігації,
        # тому екрани самі відступають від них (див. set_insets)
        if platform == 'android':
            self._android_build()
        return self.sm

    def on_start(self):
        if getattr(self, '_state_lost', False):
            Clock.schedule_once(lambda dt: self.message(
                'Не вдалося прочитати збережені дані',
                'Бібліотеку створено заново. Пошкоджені файли збережено поруч зі state.json '
                '(з розширенням .corrupt).'), 0.5)
        files = [a for a in sys.argv[1:] if a.lower().endswith(SUPPORTED_EXTS) and os.path.isfile(a)]
        if files:                                  # «Відкрити за допомогою» з файлового менеджера
            Clock.schedule_once(lambda dt: self.open_path(files[0]), 0.3)
        if platform == 'android':
            self._android_start()

    def on_pause(self):
        self.save_state()
        return True

    def on_stop(self):
        self.save_state()

    # ---------- стан
    def _load_state(self):
        data, source = statefile.load(self.state_path)
        if source == 'corrupt':
            log.warning('стан не прочитано (ні основний файл, ні копія), починаємо з нуля')
            self._state_lost = True          # скажемо користувачеві, коли з'явиться вікно (on_start)
        try:
            if data is not None:
                saved = data.get('prefs', {})
                self.prefs.update(saved)
                if 'counter' not in saved:                 # раніше було «за книгою» чи «умовні»
                    self.prefs['counter'] = 'book' if saved.get('book_pages', True) else 'conv'
                self.library = [e for e in data.get('library', []) if os.path.exists(e['path'])]
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            log.warning('стан має неправильну будову, починаємо з нуля: %s', e)
            self.library = []
        if self.prefs.get('theme') in ('paper', 'eink', 'night'):    # старі версії
            self.prefs['theme'] = 'dark' if self.prefs['theme'] == 'night' else 'light'
            self.prefs['eink'] = True
        for k, v in DEFAULT_PREFS.items():
            self.prefs.setdefault(k, v)
        # для злиття зі змінами іншого вікна: що було прочитано і яким був стан файлу
        self._prefs_base = dict(self.prefs)
        self._known = {e['path'] for e in self.library}
        self._disk_sig = statefile.signature(self.state_path)

    def save_state(self):
        self.library.sort(key=lambda e: e.get('t', 0), reverse=True)
        try:
            with statefile.locked(self.state_path):
                prefs = self.prefs
                if statefile.signature(self.state_path) != self._disk_sig:
                    # файл змінив інший процес (друге вікно): зливаємо, а не затираємо
                    try:
                        disk, _src = statefile.load(self.state_path)
                    except OSError:
                        disk = None
                    if disk:
                        prefs = statefile.merge(disk, self.prefs, self._prefs_base, self.library, self._known)
                        self.library.sort(key=lambda e: e.get('t', 0), reverse=True)
                statefile.write(self.state_path, {'prefs': prefs, 'library': self.library})
                self._disk_sig = statefile.signature(self.state_path)
                if prefs is not self.prefs:
                    # налаштування, змінені в іншому вікні, тепер і наші: інакше наступне збереження
                    # відкотить їх назад; вигляд оновлюємо після збереження, а не всередині нього
                    changed = {k for k, v in prefs.items() if self.prefs.get(k) != v}
                    if changed:
                        self.prefs.update(prefs)
                        Clock.schedule_once(lambda _dt: self._adopt_prefs(changed), 0)
                self._prefs_base = dict(self.prefs)
                self._known.update(e['path'] for e in self.library)
        except (OSError, TypeError, ValueError) as e:
            log.warning('стан не збережено: %s', e)

    # ---------- вигляд
    LAYOUT_PREFS = {'font', 'font_size', 'spacing', 'margin', 'bold', 'hyph', 'justify', 'counter'}

    def _adopt_prefs(self, changed):
        """Перемальовує екран після налаштувань, що прийшли від іншого вікна."""
        self.restyle()
        r = self.reader
        if r.pages and changed & self.LAYOUT_PREFS:
            r.relayout()
        r._refresh_menu_labels()

    def restyle(self):
        Window.clearcolor = self.colors[0]
        self.library_screen.refresh()
        self.reader.apply_theme()

    # ---------- пристрій (Android): яскравість і клавіші гучності
    def apply_brightness(self):
        if self.android:
            self._set_brightness(self.prefs.get('brightness', -1))

    def update_volume_grab(self):
        """Клавіші гучності належать читалці лише на екрані читання і лише якщо це ввімкнено."""
        if self.android:
            self._set_volume_grab(self.sm.current == 'reader' and self.prefs.get('volkeys', True))

    def export_text(self, name, text):
        """Android — «Поділитись»; ПК — файл у Документах (або домашній теці) і буфер обміну.
        Якщо «Поділитись» недоступне, текст іде в буфер обміну і в теку застосунку."""
        from kivy.core.clipboard import Clipboard
        shared_err = ''
        if self.android:
            try:
                self._android_share(name, text)
                return
            except Exception as e:  # noqa: BLE001 — jnius кидає різні Java-винятки
                log.warning('«Поділитись» недоступне: %s', e)
                shared_err = repr(e)
        if self.android:
            folder = os.path.join(self.user_data_dir, 'exports')     # у домашню теку Android писати не можна
        else:
            home = os.path.expanduser('~')
            folder = os.path.join(home, 'Documents')
            folder = folder if os.path.isdir(folder) else home
        safe = ''.join(c if c.isalnum() or c in ' ._-' else '_' for c in name).strip(' .') or 'notes'
        path = os.path.join(folder, safe + '.md')
        try:
            os.makedirs(folder, exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
        except OSError as e:
            self.message('Не вдалося зберегти', str(e))
            return
        try:
            Clipboard.copy(text)
        except Exception as e:  # noqa: BLE001 — буфер обміну залежить від системи
            log.debug('буфер обміну недоступний: %s', e)
        extra = '\n\nТекст також у буфері обміну.'
        if shared_err:
            extra += '\n«Поділитись» недоступне: %s' % shared_err
        self.message('Нотатки збережено', path + extra)

    def cycle_view(self):
        p = self.prefs
        cur = (p['eink'], p['theme'])
        i = VIEWS.index(cur) if cur in VIEWS else 0
        p['eink'], p['theme'] = VIEWS[(i + 1) % len(VIEWS)]
        self.save_state()
        self.restyle()

    def make_popup(self, title, content, size_hint=(1, 0.88)):
        """Аркуш знизу (size_hint[0] == 1) або картка по центру; «Закрити» — у заголовку."""
        bg, fg = self.colors
        ins = getattr(self, '_insets', (0, 0, 0, 0))
        return ModalSheet(title, content, fg, bg, bottom=ins[3], sheet=size_hint[0] >= 1,
                          height=size_hint[1])

    def message(self, title, text):
        lbl = Label(text=text, halign='center', valign='middle', color=self.colors[1])
        lbl.bind(size=lambda w, s: setattr(w, 'text_size', (s[0] - dp(40), None)))
        self.make_popup(title, lbl, (0.88, 0.3)).open()

    # ---------- екрани
    def show_library(self):
        self.library_screen.refresh()
        self.sm.current = 'library'
        self.update_volume_grab()
        Window.clearcolor = self.colors[0]

    # ---------- книги
    def cache_dir(self, path):
        return os.path.join(self.user_data_dir, 'cache', os.path.basename(path))

    def pick_file(self):
        if platform == 'android':
            try:
                self._android_pick()
                return
            except Exception as e:  # noqa: BLE001 — jnius кидає різні Java-винятки; є запасний вибір
                log.warning('системний вибір файлу недоступний: %s', e)
        browse_books(self)

    def _picked(self, selection):
        if selection and selection[0]:
            self.open_path(selection[0])        # книга, яка вже є в бібліотеці, просто відкривається

    def open_path(self, src):
        src = os.path.abspath(src)
        for e in self.library:
            if e.get('src') == src and os.path.exists(e['path']):
                self.open_entry(e, background=True)
                return
        self.add_book(src, background=True)

    _opening = False

    def _run_bg(self, work, done, title, head='Відкриваю…'):
        """work() виконується в окремому потоці, done(результат, помилка) — у головному. Поки триває робота,
        інтерфейс живий і (якщо довше за 0,3 с) показує вікно «head»; друга така робота не стартує."""
        self._opening = True
        shown = []

        def show(_dt):
            lbl = Label(text=title, halign='center', valign='middle', color=self.colors[1])
            lbl.bind(size=lambda w, sz: setattr(w, 'text_size', (sz[0] - dp(40), None)))
            pop = self.make_popup(head, lbl, (0.88, 0.22))
            shown.append(pop)
            pop.open()
        timer = Clock.schedule_once(show, 0.3)  # швидка робота обходиться без миготіння

        def finish(result, err):
            timer.cancel()
            for pop in shown:
                pop.dismiss()
            self._opening = False
            done(result, err)

        def run():
            result = err = None
            try:
                result = work()
            except Exception as e:  # noqa: BLE001 — межа інтерфейсу: причину покажемо користувачу
                err = e
            Clock.schedule_once(lambda _dt: finish(result, err), 0)
        threading.Thread(target=run, daemon=True).start()

    def _load(self, path, done, background=False, title=''):
        """Розбір книги. done(book, err) викликається завжди: одразу (background=False) або в головному
        потоці після розбору в окремому — поки йде розбір, інтерфейс живий і показує «Відкриваю…»."""
        cache = self.cache_dir(path)
        if not background:
            try:
                done(load_book(path, cache), None)
            except Exception as e:  # noqa: BLE001 — межа інтерфейсу: формат файлу довільний, показуємо причину
                done(None, e)
            return
        if self._opening:                       # друге торкання під час розбору ігноруємо
            return
        self._run_bg(lambda: load_book(path, cache), done, title or os.path.basename(path))

    def add_book(self, src, copied=False, key=None, background=False, extra=None):
        """copied=True: src уже лежить у теці застосунку (імпорт з content://), key — ідентифікатор для «src»,
        extra — додаткові поля запису (наприклад, швидкий ключ content://)."""
        if background and self._opening:        # інша книга ще розбирається: запит ігнорується, копії не лишаємо
            if copied:
                try:
                    os.remove(src)
                except OSError:
                    pass
            return
        if copied:
            dst = src
        else:
            dst = os.path.join(self.books_dir, '%d_%s' % (int(time.time() * 1000),
                                                          os.path.basename(src)))
            try:
                shutil.copy2(src, dst)
            except OSError as e:
                log.warning('не вдалося скопіювати книгу, читаємо на місці: %s', e)
                dst = src

        def loaded(book, err):
            if err is not None:
                log.warning('не вдалося відкрити книгу %s: %s', dst, err)
                if copied or dst != src:
                    try:
                        os.remove(dst)
                    except OSError:
                        pass
                self.message('Не вдалося відкрити книгу', str(err))
                return
            entry = {'path': dst, 'title': book.title, 'author': book.author,
                     'cover': book.cover, 'block': 0, 'off': 0, 'pct': 0,
                     't': time.time(), 'v': DATA_VERSION, 'src': key or os.path.abspath(src)}
            entry.update(extra or {})
            self.library.insert(0, entry)
            self.save_state()
            self.open_entry(entry, book)
        self._load(dst, loaded, background, os.path.basename(src))

    def open_entry(self, entry, book=None, background=False):
        if book is None:
            def loaded(b, err):
                if err is not None:
                    log.warning('не вдалося відкрити книгу %s: %s', entry['path'], err)
                    self.message('Не вдалося відкрити книгу', str(err))
                else:
                    self.open_entry(entry, b)
            self._load(entry['path'], loaded, background, entry.get('title', ''))
            return
        stats = None
        if entry.get('v') != DATA_VERSION:      # нормалізація змінила нумерацію блоків
            stats = notes.migrate(entry, book.blocks)
            entry['v'] = DATA_VERSION
        if book.cover:
            entry['cover'] = book.cover
        entry['t'] = time.time()
        self.reader.open(entry, book)
        self.sm.current = 'reader'
        self.update_volume_grab()
        Window.clearcolor = self.colors[0]
        if stats and (stats['bm'][1] or stats['hl'][1]):
            self.message('Книгу оновлено до нової верстки',
                         'Закладок за текстом знайдено %d з %d (решту поставлено приблизно за відсотком), '
                         'виділень збережено %d з %d.' % (stats['bm'][0] - stats['bm'][1], stats['bm'][0],
                                                          stats['hl'][0] - stats['hl'][1], stats['hl'][0]))

    def remove_entry(self, entry):
        if entry in self.library:
            self.library.remove(entry)
            if entry['path'].startswith(self.books_dir):
                try:
                    os.remove(entry['path'])
                except OSError:
                    pass
                shutil.rmtree(self.cache_dir(entry['path']), ignore_errors=True)
            self.save_state()
            self.library_screen.refresh()

    # ---------- клавіші (кнопка «Назад», апаратні кнопки гортання, клавіатура)
    def _on_key(self, _window, key, *_args):
        return self.sm.current == 'reader' and self.reader.handle_key(key)


if __name__ == '__main__':
    InkReaderApp().run()
