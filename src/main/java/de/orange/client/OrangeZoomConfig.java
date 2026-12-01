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

    private static long lastNanos = 0L;

    /** Frame-rate independent smoothing: call once per frame (from the FOV hook). */
    public static float factor() {
        net.minecraft.class_310 mc = net.minecraft.class_310.method_1551();
        long now = System.nanoTime();
        float dt = lastNanos == 0L ? 0.016f : Math.min(0.1f, (now - lastNanos) / 1.0e9f);
        lastNanos = now;
        boolean inScreen = mc.field_1755 != null;
        float target = (!inScreen && active()) ? Math.max(1.0f, level) : 1.0f;
        if (smooth) {
            // ease in log space so zooming in and out feels even
            float k = 1.0f - (float) Math.exp(-dt * 9.0f);
            float logCur = (float) Math.log(current);
            float logTarget = (float) Math.log(target);
            current = (float) Math.exp(logCur + (logTarget - logCur) * k);
            if (Math.abs(current - target) < 0.003f) current = target;
        } else {
            current = target;
        }
        return current;
    }

    public static void tick(boolean inScreen) {
        // kept for compatibility; smoothing now happens per frame in factor()
    }
}
