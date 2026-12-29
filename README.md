<div align="center">

<img src="assets/icon-256.png" width="96" alt="InkReader">

# InkReader

**Читалка EPUB і FB2 з режимом «електронні чорнила».**
Без реклами, акаунта та інтернету. Linux, Windows і Android.

[Завантажити](https://github.com/DanyloSmashniuk/inkreader/releases/latest) · [Сайт](https://DanyloSmashniuk.github.io/inkreader/)

<img src="assets/screenshots/library.png" width="16%" alt="Бібліотека"> <img src="assets/screenshots/e-ink.png" width="16%" alt="Режим e-ink"> <img src="assets/screenshots/menu.png" width="16%" alt="Меню"> <img src="assets/screenshots/settings.png" width="16%" alt="Налаштування вигляду"> <img src="assets/screenshots/contents.png" width="16%" alt="Зміст"> <img src="assets/screenshots/dark.png" width="16%" alt="Темна тема">

</div>

[![tests](https://github.com/DanyloSmashniuk/inkreader/actions/workflows/ci.yml/badge.svg)](https://github.com/DanyloSmashniuk/inkreader/actions/workflows/ci.yml)

## In English

- **InkReader** is a free, offline e-book reader for EPUB and FB2 with an e-ink mode (paper colours, periodic full refresh) for **Linux, Windows and Android**. Screenshots are above; builds are in the [latest release](https://github.com/DanyloSmashniuk/inkreader/releases/latest).
- **Stack:** Python 3.11+, Kivy 2.3. Packaged with PyInstaller (Linux), buildozer / python-for-android (Android, target API 36, 16 KB page aligned) and Inno Setup (Windows); builds and releases run on GitHub Actions.
- **Under the hood:** own EPUB/FB2 parsers, text cleanup, justified typesetting with Ukrainian and English hyphenation and widow/orphan control, no third-party parsing libraries. Tested with pytest; ruff and mypy run in CI.

## Можливості

- **E-ink режим.** Чорний текст на кольорі паперу, без градієнтів і блиску. Підсилені сірі кольори, повне оновлення екрана кожні 1, 3, 6, 10 або 20 сторінок. Є й звичайний кольоровий режим, світла та темна теми.
- **Справжні сторінки.** Номери беруться зі сторінок паперового видання (page-list в EPUB). Якщо їх немає, рахуються умовні сторінки по 1800 знаків. Підпис прогресу внизу перемикається в «Налаштуваннях»: умовні, за книгою, екранні, у розділі, час до кінця розділу або лише відсотки. Повзунок прогресу в меню показує й штрихи закладок.
- **Розділи з самого документа.** Зміст береться з навігації EPUB або з секцій FB2. Якщо його немає, читалка сама знаходить заголовки.
- **Охайний текст.** Вирівнювання по ширині, переноси слів (кирилиця за правилами складів, англійська через `pyphen`), без «вдів» і «сиріт». Вбудований шрифт Liberation Serif із жирним накресленням.
- **Чистка «кривих» файлів.** Зайві пробіли й невидимі символи, жорстко розбиті рядки, дублі заголовків, надто довгі абзаци.
- **Бібліотека** з обкладинками, позиція читання зберігається для кожної книги. Книгу видаляє свайп ліворуч (як у месенджерах).
- **Закладки й виділення.** Закладка поточної сторінки одним дотиком у меню. Утримай слово й потягни, щоб виділити текст: його можна скопіювати або зберегти як виділення (дотик по ньому знову відкриває дії). Закладки й виділення зібрані у списку «Нотатки», переходи й видалення свайпом. Вони прив'язані до місця в тексті, тому переживають зміну шрифту та полів. Кнопка «Експорт .md» у «Нотатках» віддає все одним Markdown-текстом: на Android через «Поділитись», на комп'ютері файлом у Документах і в буфер обміну.
- **Пошук по книзі.** Лупа у верхній панелі: слово чи фраза без урахування регістру, список збігів із розділом і сторінкою, дотик веде до місця.
- **Керування.** Тап по краях гортає сторінки, тап по центру відкриває меню, свайп теж гортає. На комп'ютері також працюють клавіатура та колесо миші. На Android сторінки гортають і клавіші гучності (`+` вперед, `−` назад; вимикається в «Вигляді»), а там само є повзунок яскравості.

Формати: EPUB, FB2, FB2.ZIP.

## Встановлення

Готові збірки лежать у [Releases](https://github.com/DanyloSmashniuk/inkreader/releases/latest).

**Android** (7.0+, arm64): завантажте `InkReader.apk`, відкрийте файл і дозвольте встановлення з цього джерела.

**Linux** (x86_64):

```bash
tar -xf InkReader-linux.tar.xz
cd InkReader-linux && ./install.sh
```

Скрипт поставить програму в `~/.local/share/InkReader` і додасть ярлик у меню. Також можна просто запустити `InkReader/InkReader` без встановлення. Книги відкриваються й через «Відкрити за допомогою» у файловому менеджері.

**Windows** (10/11, x64): завантажте `InkReader-setup.exe` і запустіть його: програма встановиться в профіль користувача (адміністратор не потрібен), з ярликом у меню «Пуск» та, за бажанням, відкриттям `.epub` і `.fb2`. Windows може застерегти про невідомого видавця, бо програма не підписана: натисніть «Докладніше» → «Все одно виконати».

## Клавіші (комп'ютер)

| Дія | Клавіші |
| --- | --- |
| Наступна сторінка | `Space`, `Enter`, `PgDn`, `→`, `↓` |
| Попередня сторінка | `Backspace`, `PgUp`, `←`, `↑` |
| Початок / кінець книги | `Home` / `End` |
| Зміст | `T` або `C` |
| Меню | `M` |
| Закладка на сторінці / нотатки | `B` / `N` |
| Пошук | `F` або `/` |
| Налаштування | `S` |
| Виділений текст: копіювати / виділити / зняти | `C` / `H` / `Esc` |
| Повний екран | `F11` |
| Назад до бібліотеки | `Esc` |

## Запуск із вихідного коду

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
./scripts/run.sh                 # або ./scripts/run.sh книга.epub
```

Дані (книги, обкладинки, стан) зберігаються в `~/.config/inkreader/` на Linux і в `%APPDATA%\inkreader\` на Windows.

## Збірка

**Linux** (PyInstaller):

```bash
./scripts/build_linux.sh         # dist/InkReader/InkReader
./scripts/package_linux.sh       # dist/InkReader-linux.tar.xz
```

**Windows** (PyInstaller) збирається на GitHub Actions (`.github/workflows/windows.yml`) лише для тегів `v*` (тобто коли створюється реліз) і потрапляє в реліз як інсталятор `InkReader-setup.exe` разом із `InkReader-setup.exe.sha256`. Звичайні коміти в `main` інсталятор у релізі не змінюють. Повторно зібрати його для наявного тега можна вручну (Actions → windows-build → Run workflow). Локально на Windows те саме робить `scripts\build_windows.ps1` (для інсталятора потрібен Inno Setup 6).

**Android** (buildozer, потрібні Linux, JDK 17 і Python 3.11 у venv). Збірка націлена на API 36 і NDK 28c, тобто відповідає вимогам Google Play (target API 36, вирівнювання 16 КБ):

```bash
python3.11 -m venv ~/build311
./scripts/make-keystore.sh       # один раз: власний ключ підпису ~/.inkreader/release.keystore
./scripts/build_android.sh       # ~/inkreader-apk/bin/*-release.apk (підписана власним ключем)
```

Скрипт збирає **релізну** APK без позначки debuggable (у debug-збірці дані застосунку доступні через USB-налагодження) і підписує її власним ключем. Ключ лежить поза репозиторієм і ніколи не комітиться (`.gitignore` ігнорує `*.keystore`). Збережи його зашифровану копію окремо: без нього оновлення, що встановлюються поверх попередніх, випускати не вийде. Скрипт також збирає в окремій теці, бере python-for-android із зафіксованого коміту (`p4a.commit` у `buildozer.spec`), застосовує невеликий патч до нього (обхід помилки встановлення android-коліс) і перевіряє підпис та вирівнювання бібліотек. Версії залежностей зафіксовано у `requirements*.txt` і `buildozer.spec`. Шлях до робочої теки має містити лише латиницю: інакше Java може не знайти файли. Налаштування лежать у [`buildozer.spec`](buildozer.spec).

## Структура

```
src/
  main.py          застосунок: стан, книги, вікно (Kivy)
  library.py       екран бібліотеки; file_browser.py — вибір файлу
  reader.py        екран читання: верстка, малювання сторінки
  reader_menu.py   меню й зміст; reader_settings.py — налаштування
  reader_prefs.py  вікно «Налаштування»; counter.py — підпис прогресу внизу
  reader_notes.py  закладки й список нотаток; selection.py — виділення тексту
  notes.py         дані закладок і виділень (чиста логіка, без Kivy)
  gestures.py      жести й клавіші читалки; swipe.py — рядок списку зі свайпом
  android_support.py  Android: відступи панелей, «Відкрити за допомогою», вибір файлу
  widgets.py       спільні віджети; config.py — налаштування, палітра; fonts.py — шрифт
  book_loader.py   розбір EPUB і FB2: текст, розділи, сторінки, обкладинки
  textfix.py       чистка тексту й нормалізація блоків
  hyph.py          переноси слів
  typeset.py       верстка: рядки, вирівнювання, розбиття на сторінки
  fontdata.py      вбудований шрифт Liberation Serif (SIL OFL 1.1)
docs/              сайт (GitHub Pages)
scripts/           запуск, збірка й пакування
tests/             тести розбору книг і тексту
assets/            іконки та знімки екрана
```

Книга після розбору це список блоків `(тип, текст)`, де тип: `h` заголовок, `p` абзац, `v` вірш, `s` розділювач, `i` картинка. Верстка перетворює їх на сторінки, а `reader.py` лише малює готові рядки.

## Тести

```bash
pip install -r requirements-dev.txt
xvfb-run -a pytest --cov   # тести, покриття й димовий тест інтерфейсу (на Linux потрібен xvfb)
ruff check src tests  # лінтер
mypy                  # типи для book_loader, typeset, textfix, hyph
```

Те саме запускається в CI на кожен push і pull request.

## Сайт

Папка `docs/` публікується через GitHub Pages (Settings → Pages → Deploy from a branch → `main` → `/docs`). Кнопка «Завантажити» на сайті сама визначає систему й бере файл з останнього релізу, тож у релізі файли мають називатись `InkReader.apk` і `InkReader-linux.tar.xz`.

## Ліцензія

Код поширюється за ліцензією [MIT](LICENSE). Вбудований шрифт Liberation Serif поширюється за ліцензією SIL OFL 1.1.
