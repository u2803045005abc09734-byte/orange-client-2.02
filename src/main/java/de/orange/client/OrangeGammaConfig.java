package de.orange.client;

import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Keybind;
import org.polyfrost.oneconfig.api.config.v1.annotations.Slider;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;
import org.polyfrost.oneconfig.api.ui.v1.keybind.KeybindManager;
import org.polyfrost.oneconfig.api.ui.v1.keybind.OneConfigKeybind;

/** OrangeGamma: brightness option shown as a card in the Right Shift (OneConfig) menu. */
public class OrangeGammaConfig extends Config {
    @Switch(title = "Enable OrangeGamma")
    public static boolean enabled = false;

    @Slider(title = "Gamma (%)", min = 0.0f, max = 100.0f, step = 1.0f)
    public static float gamma = 100.0f;

    @Keybind(title = "Toggle key")
    public static OneConfigKeybind toggleKey = KeybindManager.builder()
        .name("Toggle OrangeGamma")
        .category("OrangeClient")
        .build();

    private static boolean toggleWasDown = false;

    /** Called every client tick: flips the switch when the chosen key (combination) is pressed. */
    public static void tickToggleKey(boolean inScreen) {
        boolean down = false;
        try {
            int[] codes = toggleKey.getKeyCodes();
            if (!inScreen && codes != null && codes.length > 0) {
                java.util.Set<Integer> held = KeybindManager.getHeldKeys();
                down = true;
                for (int code : codes) {
                    if (!held.contains(code)) { down = false; break; }
                }
            }
        } catch (Throwable ignored) {
            down = false;
        }
        if (down && !toggleWasDown) {
            enabled = !enabled;
            INSTANCE.save();
        }
        toggleWasDown = down;
    }

    public static final OrangeGammaConfig INSTANCE = new OrangeGammaConfig();

    public OrangeGammaConfig() {
        super("orangegamma.json", "/assets/orange/orangegamma_dark.svg", "OrangeGamma", Config.Category.VISUALS);
    }

    /** Raises the dimension's ambient light towards 1.0 depending on the slider. */
    public static float ambient(float vanilla) {
        if (!enabled) {
            return vanilla;
        }
        float strength = Math.max(0.0f, Math.min(100.0f, gamma)) / 100.0f;
        return vanilla + (1.0f - vanilla) * strength;
    }
}
