package de.orange.client;

import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Keybind;
import org.polyfrost.oneconfig.api.config.v1.annotations.Slider;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;
import org.polyfrost.oneconfig.api.ui.v1.keybind.KeybindManager;
import org.polyfrost.oneconfig.api.ui.v1.keybind.OneConfigKeybind;

/** Zoom: hold the key to zoom in. */
public class OrangeZoomConfig extends Config {
    @Switch(title = "Enable Zoom")
    public static boolean enabled = true;

    @Keybind(title = "Zoom key (hold)")
    public static OneConfigKeybind zoomKey = KeybindManager.builder()
        .name("Zoom").category("OrangeClient").key(67).build();

    @Slider(title = "Zoom level (x)", min = 1.5f, max = 10.0f, step = 0.5f)
    public static float level = 4.0f;

    @Switch(title = "Smooth zoom")
    public static boolean smooth = true;

    public static final OrangeZoomConfig INSTANCE = new OrangeZoomConfig();

    private static float current = 1.0f;

    public OrangeZoomConfig() {
        super("orangezoom.json", "/assets/orange/orangezoom_dark.svg", "Zoom", Config.Category.VISUALS);
    }

    public static boolean active() {
        return enabled && OrangeKeys.held(zoomKey);
    }

    /** Called every client tick; returns the current (smoothed) zoom factor. */
    public static void tick(boolean inScreen) {
        float target = (!inScreen && active()) ? Math.max(1.0f, level) : 1.0f;
        current = smooth ? current + (target - current) * 0.4f : target;
        if (Math.abs(current - target) < 0.01f) current = target;
    }

    public static float factor() {
        return current;
    }
}
