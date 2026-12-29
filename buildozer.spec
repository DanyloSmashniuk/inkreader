[app]
title = InkReader
package.name = inkreader
package.domain = io.github.danylosmashniuk
source.dir = src
source.include_exts = py,png,jpg,kv,atlas,ttf
version = 0.2.1
icon.filename = %(source.dir)s/icon.png
presplash.filename = assets/presplash.png
android.presplash_color = #E6E6E0
requirements = python3,kivy==2.3.1,plyer==2.1.0,android
# python-for-android зафіксовано на релізі v2026.05.09 (щоб чужі зміни master не потрапляли в реліз)
p4a.branch = master
p4a.commit = 58d21141f17c889bf8585f5665921d72028f8831
orientation = portrait
fullscreen = 0

# Дозволів немає: книги відкриваються через системний вибір файлу (SAF) і content://,
# усе читається з копії в теці застосунку. READ_EXTERNAL_STORAGE не потрібен.
# android.permissions =
android.manifest.intent_filters = assets/intent_filters.xml
android.manifest.launch_mode = singleTask
android.add_src = assets/java
android.entrypoint = org.inkreader.ReaderActivity
android.api = 36
android.ndk = 28c
android.minapi = 24
android.ndk_api = 24
android.archs = arm64-v8a
android.accept_sdk_license = True
# Реліз збираємо як APK (за замовчуванням buildozer робить .aab), підписаний власним ключем
android.release_artifact = apk

[buildozer]
log_level = 2
warn_on_root = 1
