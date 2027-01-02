"""Android-гілка: перевіряється з підробленими jnius/android (на ПК справжніх немає)."""
import os
import sys
import types
from unittest.mock import MagicMock

import pytest

pytest.importorskip('kivy')
os.environ.setdefault('KIVY_NO_ARGS', '1')
from test_ui_smoke import _fake_android, _wait, app, tick  # noqa: E402,F401  (фікстура)


@pytest.fixture
def jni(monkeypatch):
    """Підставні jnius і android: повертає реєстр класів, який можна донастроювати в тесті."""
    reg = {}
    act = MagicMock(name='mActivity')
    reg['org.kivy.android.PythonActivity'] = types.SimpleNamespace(mActivity=act)
    jnius = types.ModuleType('jnius')
    jnius.autoclass = lambda name: reg.setdefault(name, MagicMock(name=name))
    android = types.ModuleType('android')
    android.activity = MagicMock(name='activity')
    runnable = types.ModuleType('android.runnable')
    runnable.run_on_ui_thread = lambda f: f
    android.runnable = runnable
    monkeypatch.setitem(sys.modules, 'jnius', jnius)
    monkeypatch.setitem(sys.modules, 'android', android)
    monkeypatch.setitem(sys.modules, 'android.runnable', runnable)
    return types.SimpleNamespace(reg=reg, act=act, android=android)


def _intent(action='android.intent.action.VIEW', scheme='content', path=None):
    uri = MagicMock()
    uri.getScheme.return_value = scheme
    uri.getPath.return_value = path
    it = MagicMock()
    it.getAction.return_value = action
    it.getData.return_value = uri
    return it, uri


def test_intent_file_scheme_opens_path_directly(app, jni, fb2_path, monkeypatch):
    it, _ = _intent(scheme='file', path=fb2_path)
    opened = []
    monkeypatch.setattr(app, 'open_path', opened.append)
    app._handle_intent(it)
    assert opened == [fb2_path]


def test_intent_content_scheme_goes_through_import(app, jni, monkeypatch):
    it, uri = _intent()
    calls = []
    monkeypatch.setattr(app, '_import_uri', lambda u, a: calls.append((u, a)))
    app._handle_intent(it)
    assert calls == [(uri, jni.act)]


def test_intent_other_action_or_no_data_ignored(app, jni, monkeypatch):
    calls = []
    monkeypatch.setattr(app, '_import_uri', lambda u, a: calls.append(1))
    app._handle_intent(_intent(action='android.intent.action.MAIN')[0])
    it, _ = _intent()
    it.getData.return_value = None
    app._handle_intent(it)
    jni.act.getIntent.return_value = None                    # без переданого intent беремо з активності
    app._handle_intent()
    assert not calls


def test_intent_unreadable_file_falls_back_to_import(app, jni, tmp_path, monkeypatch):
    it, uri = _intent(scheme='file', path=str(tmp_path / 'нема.epub'))
    calls = []
    monkeypatch.setattr(app, '_import_uri', lambda u, a: calls.append(u))
    app._handle_intent(it)
    assert calls == [uri]


def test_intent_error_shown_not_raised(app, jni, monkeypatch):
    it, _ = _intent()
    msgs = []
    monkeypatch.setattr(app, '_import_uri', lambda u, a: (_ for _ in ()).throw(RuntimeError('збій')))
    monkeypatch.setattr(app, 'message', lambda t, x: msgs.append(t))
    app._handle_intent(it)
    assert msgs == ['Не вдалося відкрити файл']


def test_pick_and_activity_result(app, jni, fb2_path, monkeypatch):
    app._android_pick()
    app._android_pick()                                      # обробник прив'язується один раз
    assert jni.android.activity.bind.call_count == 1
    assert jni.act.startActivityForResult.call_args[0][1] == app.PICK_CODE
    uri = MagicMock()
    seen = []
    monkeypatch.setattr(app, '_import_uri', lambda u, a: seen.append(u))
    intent = MagicMock()
    intent.getData.return_value = uri
    app._on_activity_result(1, -1, intent)                   # чужий код
    app._on_activity_result(app.PICK_CODE, 0, intent)        # скасовано
    app._on_activity_result(app.PICK_CODE, -1, None)         # без даних
    tick()
    assert not seen
    app._on_activity_result(app.PICK_CODE, -1, intent)
    tick()
    assert seen == [uri]


def test_open_uri_imports_chosen_file(app, jni, fb2_path):
    uri, act = _fake_android(fb2_path)
    jni.reg['org.kivy.android.PythonActivity'] = types.SimpleNamespace(mActivity=act)
    app._open_uri(uri)
    assert _wait(lambda: len(app.library) == 1 and app.sm.current == 'reader')


def test_open_uri_error_shown(app, jni, monkeypatch):
    msgs = []
    monkeypatch.setattr(app, '_import_uri', lambda u, a: (_ for _ in ()).throw(RuntimeError('x')))
    monkeypatch.setattr(app, 'message', lambda t, x: msgs.append(t))
    app._open_uri(MagicMock())
    assert msgs == ['Не вдалося відкрити файл']


def test_share_passes_java_strings(app, jni):
    jni.reg['java.lang.String'] = lambda s: ('J', s)
    app._android_share('Назва', 'Текст')
    it = jni.reg['android.content.Intent'].return_value
    it.setType.assert_called_with(('J', 'text/plain'))
    sent = [c[0][1] for c in it.putExtra.call_args_list]
    assert ('J', 'Назва') in sent and ('J', 'Текст') in sent
    jni.act.startActivity.assert_called_once()


def test_brightness_and_volume_and_flags(app, jni):
    app._set_brightness(0.4)
    lp = jni.act.getWindow().getAttributes()
    assert lp.screenBrightness == pytest.approx(0.4)
    app._set_volume_grab(True)
    assert jni.reg['org.inkreader.ReaderActivity'].grabVolume is True
    app._android_start()
    jni.act.getWindow().addFlags.assert_called_with(128)


def test_brightness_errors_are_swallowed(app, monkeypatch):
    monkeypatch.delitem(sys.modules, 'jnius', raising=False)        # на ПК jnius немає
    app._set_brightness(0.5)
    app._set_volume_grab(False)
    app._android_start()
    app._apply_insets()


@pytest.mark.parametrize('sdk', [29, 33])
def test_insets_applied_to_screens(app, jni, sdk):
    jni.reg['android.os.Build$VERSION'] = types.SimpleNamespace(SDK_INT=sdk)
    ins = jni.act.getWindow().getDecorView().getRootWindowInsets()
    ins.getSystemWindowInsetLeft.return_value = 1
    ins.getSystemWindowInsetTop.return_value = 60
    ins.getSystemWindowInsetRight.return_value = 2
    ins.getSystemWindowInsetBottom.return_value = 90
    box = types.SimpleNamespace(left=3, top=70, right=4, bottom=100)
    ins.getInsets.return_value = box
    app._insets = None
    app._apply_insets()
    l, t, r, b = app._insets
    assert t in (60, 70) and b > 90 and (l, r) in ((1, 2), (3, 4))


def test_insets_none_is_ignored(app, jni):
    jni.act.getWindow().getDecorView().getRootWindowInsets.return_value = None
    app._insets = 'keep'
    app._apply_insets()
    assert app._insets == 'keep'
