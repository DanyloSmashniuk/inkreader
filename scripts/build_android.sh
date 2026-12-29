#!/usr/bin/env bash
# Збірка РЕЛІЗНОГО APK для Android (target API 36, NDK 28c, 16 KB-вирівнювання, як вимагає Google Play),
# підписаного власним ключем. Збирає у ОКРЕМІЙ робочій теці (WORK), репозиторій не чіпає.
# Результат: WORK/bin/*-release.apk
#
#   ./scripts/build_android.sh                  # робоча тека ~/inkreader-apk, ключ ~/.inkreader/release.keystore
#   WORK=~/mydir VENV=~/build311 ./scripts/build_android.sh
#   MODE=debug ./scripts/build_android.sh       # лише для власних експериментів: debug-збірка (НЕ для публікації)
#
# Ключ створює scripts/make-keystore.sh. Пароль береться зі змінної INKREADER_KEYSTORE_PASS
# або запитується (не друкується й нікуди не записується). Ключ не потрапляє в git.
set -eu -o pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${WORK:-$HOME/inkreader-apk}"
VENV="${VENV:-$HOME/build311}"        # venv з Python 3.11 (див. README)
MODE="${MODE:-release}"
KEYSTORE="${INKREADER_KEYSTORE:-$HOME/.inkreader/release.keystore}"
KEYALIAS="${INKREADER_KEYALIAS:-inkreader}"

[ -f "$VENV/bin/activate" ] || { echo "Нема venv: $VENV (python3.11 -m venv $VENV)"; exit 1; }
source "$VENV/bin/activate"
pip install -q buildozer==1.6.0 cython==0.29.37

if [ "$MODE" = release ]; then
  [ -f "$KEYSTORE" ] || { echo "Нема ключа підпису: $KEYSTORE"; echo "Створи його: ./scripts/make-keystore.sh"; exit 1; }
  if [ -z "${INKREADER_KEYSTORE_PASS:-}" ]; then
    read -r -s -p "Пароль ключа $KEYSTORE: " INKREADER_KEYSTORE_PASS; echo
  fi
  export P4A_RELEASE_KEYSTORE="$KEYSTORE" P4A_RELEASE_KEYALIAS="$KEYALIAS"
  export P4A_RELEASE_KEYSTORE_PASSWD="$INKREADER_KEYSTORE_PASS" P4A_RELEASE_KEYALIAS_PASSWD="$INKREADER_KEYSTORE_PASS"
fi

# python-for-android беремо не з master, а з зафіксованого коміту (p4a.commit у buildozer.spec),
# щоб чужа зміна не потрапила в реліз. Свій клон тримаємо в WORK/p4a-src і передаємо через p4a.source_dir.
P4A_COMMIT="$(sed -n 's/^p4a\.commit *= *//p' "$ROOT/buildozer.spec" | head -n1 | tr -d '[:space:]')"
[ -n "$P4A_COMMIT" ] && [ "$P4A_COMMIT" != HEAD ] || { echo "У buildozer.spec не зафіксовано p4a.commit"; exit 1; }
P4A="$WORK/p4a-src"
mkdir -p "$WORK"
[ -d "$P4A/.git" ] || git clone -q https://github.com/kivy/python-for-android "$P4A"
git -C "$P4A" cat-file -e "$P4A_COMMIT^{commit}" 2>/dev/null || git -C "$P4A" fetch -q --tags origin
git -C "$P4A" checkout -q -f "$P4A_COMMIT"
git -C "$P4A" clean -qfdx

# Баг python-for-android 2026.05.09: прямі посилання на android-колеса (requests -> charset_normalizer
# ...android_24_arm64_v8a.whl) ставляться хостовим pip без --platform, і pip їх відкидає.
# Додаємо --platform до тієї команди у нашому клоні (він свіжий після checkout, тож патч застосовується щоразу).
python3 - "$P4A/pythonforandroid/build.py" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
old = "\"install -v --target '{0}' --no-deps -r requirements.txt\""
new = "\"install -v --target '{0}' --no-deps --only-binary=:all: --platform android_24_arm64_v8a -r requirements.txt\""
if new in s: print("p4a: патч уже застосовано")
elif old in s: open(p, "w").write(s.replace(old, new)); print("p4a: патч застосовано")
else: print("УВАГА: потрібний рядок у build.py не знайдено (p4a змінився?)"); sys.exit(2)
PY

rm -rf "$WORK/src" "$WORK/assets"
cp -r "$ROOT/src" "$ROOT/assets" "$WORK"/
sed "s|^\[app\]\$|[app]\np4a.source_dir = $P4A|" "$ROOT/buildozer.spec" > "$WORK/buildozer.spec"
cd "$WORK"
rm -f bin/*.apk                         # щоб публікація не підхопила стару (debug) збірку

# p4a не перестворює venv, а після невдалої збірки pip у ньому пошкоджений: чистимо перед кожним запуском.
B="$WORK/.buildozer/android/platform/build-arm64-v8a/build"
clean() { rm -rf "$B/venv" "$B/python-installs" "$B/requirements.txt"; }
clean
if ! buildozer android "$MODE" 2>&1 | tee build.log | tail -n 25; then :; fi
if ! ls bin/*.apk >/dev/null 2>&1 || [ -n "$(find "$ROOT/src" -name '*.py' -newer "$(ls -t bin/*.apk | head -1)" | head -n1)" ]; then
  echo "APK не зібралась (або застаріла). Дивись build.log"; exit 1
fi
APK="$WORK/$(ls -t bin/*.apk | head -1)"
if [ "$MODE" = release ]; then
  case "$APK" in *unsigned*) echo "ПОМИЛКА: APK не підписана (${APK##*/})"; exit 1;; esac
fi

# --- перевірка вимог Google Play
echo; echo "== Перевірка APK =="
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
unzip -q "$APK" 'lib/*' -d "$T/lib"
check() {   # рахує .so з вирівнюванням 4 КБ у теці
  local n=0 bad=0 f a
  while IFS= read -r f; do
    head -c4 "$f" | grep -q ELF || continue
    n=$((n+1)); a=$(readelf -lW "$f" | awk '/LOAD/{print $NF}' | sort -u | tr '\n' ' ')
    case "$a" in *0x1000*|*0x2000*) echo "  ПОГАНО $a $(basename "$f")"; bad=$((bad+1));; esac
  done < <(find "$1" -name '*.so')
  echo "  $2: бібліотек $n, з вирівнюванням 4 КБ: $bad"; [ "$bad" = 0 ]
}
ok=1
check "$T/lib" "lib/" || ok=0
mkdir "$T/bundle"; tar -xzf "$T"/lib/*/libpybundle.so -C "$T/bundle" 2>/dev/null && chmod -R u+rwX "$T/bundle" \
  && { check "$T/bundle" "Python-модулі" || ok=0; } || echo "  (libpybundle.so не вдалося розпакувати для перевірки)"
AAPT=$(ls "$HOME"/.buildozer/android/platform/android-sdk/build-tools/*/aapt 2>/dev/null | tail -1 || true)
[ -n "$AAPT" ] && "$AAPT" dump badging "$APK" | grep -oE "(targetSdkVersion|sdkVersion):'[0-9]+'" | sed 's/^/  /'
[ "$ok" = 1 ] && echo "OK: вирівнювання 16 КБ" || echo "УВАГА: є бібліотеки з вирівнюванням 4 КБ"
APKSIGNER=$(ls "$HOME"/.buildozer/android/platform/android-sdk/build-tools/*/apksigner 2>/dev/null | tail -1 || true)
if [ "$MODE" = release ]; then
  if [ -n "$AAPT" ] && "$AAPT" dump badging "$APK" | grep -q "application-debuggable"; then
    echo "ПОМИЛКА: у маніфесті debuggable (дані доступні через USB-налагодження)"; exit 1
  fi
  echo "  debuggable: ні"
  if [ -n "$APKSIGNER" ]; then
    SIGN_OUT=$("$APKSIGNER" verify --verbose --print-certs "$APK" 2>&1) || {
      echo "ПОМИЛКА: підпис APK не пройшов перевірку:"; echo "$SIGN_OUT"; exit 1; }
    echo "$SIGN_OUT" | grep -E "^(Verifies|Verified using v[0-9.]+ scheme.*true)|Signer: certificate (DN|SHA-256 digest)" | sed 's/^/  /' || true
    if echo "$SIGN_OUT" | grep -qi "Android Debug"; then
      echo "ПОМИЛКА: підпис debug-ключем"; exit 1
    fi
  else
    echo "  (apksigner не знайдено: підпис не перевірено)"
  fi
fi
echo; echo "Готово: $APK"
