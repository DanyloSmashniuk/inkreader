#!/usr/bin/env bash
# Створює власний ключ підпису Android-релізів: ~/.inkreader/release.keystore (поза репозиторієм, не в git).
# УВАГА: ключ створюється один раз. Хто втратить ключ або пароль, більше не зможе випускати оновлення,
# що встановлюються поверх попередніх: користувачам доведеться видалити застосунок і встановити його заново.
# Тому одразу зроби зашифровану резервну копію (команду буде надруковано в кінці).
set -eu -o pipefail
KEYSTORE="${INKREADER_KEYSTORE:-$HOME/.inkreader/release.keystore}"
KEYALIAS="${INKREADER_KEYALIAS:-inkreader}"

command -v keytool >/dev/null || { echo "Немає keytool (JDK): sudo pacman -S jdk17-openjdk"; exit 1; }
[ ! -e "$KEYSTORE" ] || { echo "Ключ уже є: $KEYSTORE. Перезаписувати не буду."; exit 1; }

umask 077
mkdir -p "$(dirname "$KEYSTORE")"
echo "Придумай пароль (мінімум 6 символів) і збережи його у менеджері паролів: його не відновити."
keytool -genkeypair -v -storetype PKCS12 -keystore "$KEYSTORE" -alias "$KEYALIAS" \
  -keyalg RSA -keysize 4096 -validity 36500 -dname "CN=InkReader, O=InkReader, C=UA"
chmod 600 "$KEYSTORE"

echo
echo "Ключ створено: $KEYSTORE"
keytool -list -keystore "$KEYSTORE" -alias "$KEYALIAS" | tail -n 2
echo
echo "Тепер зроби зашифровану копію й збережи її окремо від ПК (флешка, сервер, хмара):"
echo "  gpg -c --cipher-algo AES256 -o ~/Завантажене/inkreader-release.keystore.gpg \"$KEYSTORE\""
echo "Відновлення: gpg -d inkreader-release.keystore.gpg > ~/.inkreader/release.keystore && chmod 600 ~/.inkreader/release.keystore"
