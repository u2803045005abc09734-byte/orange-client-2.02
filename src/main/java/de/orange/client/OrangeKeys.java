package de.orange.client;

import java.util.Set;
import org.polyfrost.oneconfig.api.ui.v1.keybind.KeybindManager;
import org.polyfrost.oneconfig.api.ui.v1.keybind.OneConfigKeybind;

/** Helper for hold-to-activate keybinds chosen in the Right Shift menu. */
public final class OrangeKeys {
    private OrangeKeys() {}

    public static boolean held(OneConfigKeybind bind) {
        try {
            int[] codes = bind.getKeyCodes();
            if (codes == null || codes.length == 0) return false;
            Set<Integer> down = KeybindManager.getHeldKeys();
            for (int code : codes) {
                if (!down.contains(code)) return false;
            }
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }
}
