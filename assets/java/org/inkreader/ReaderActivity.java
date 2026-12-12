package org.inkreader;

import android.view.KeyEvent;

import org.kivy.android.PythonActivity;
import org.libsdl.app.SDLActivity;

/**
 * Звичайна Activity Kivy, але клавіші гучності на екрані читання віддаються застосунку
 * (SDL за замовчуванням лишає їх системі). Прапорець grabVolume вмикає Python-код.
 */
public class ReaderActivity extends PythonActivity {
    public static volatile boolean grabVolume = false;

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        int key = event.getKeyCode();
        if (grabVolume && (key == KeyEvent.KEYCODE_VOLUME_UP || key == KeyEvent.KEYCODE_VOLUME_DOWN)) {
            if (event.getAction() == KeyEvent.ACTION_DOWN) {
                if (event.getRepeatCount() == 0) {
                    SDLActivity.onNativeKeyDown(key);
                }
            } else if (event.getAction() == KeyEvent.ACTION_UP) {
                SDLActivity.onNativeKeyUp(key);
            }
            return true;
        }
        return super.dispatchKeyEvent(event);
    }
}
