package de.orange.client;

import org.polyfrost.compose.render.PolyColor;
import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Color;
import org.polyfrost.oneconfig.api.config.v1.annotations.Slider;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;

/** Keystrokes HUD (WASD, mouse buttons, space). */
public class OrangeKeystrokesConfig extends Config {
    @Switch(title = "Enable Keystrokes")
    public static boolean enabled = true;

    @Switch(title = "Use Right Shift GUI color when pressed")
    public static boolean useAccent = true;

    @Color(title = "Pressed key color", alpha = true)
    public static PolyColor pressedColor = new PolyColor(0xE6FF7A00, false, 1.0f);

    @Color(title = "Key color", alpha = true)
    public static PolyColor keyColor = new PolyColor(0x8C101216, false, 1.0f);

    @Color(title = "Border color", alpha = true)
    public static PolyColor borderColor = new PolyColor(0x40FFFFFF, false, 1.0f);

    @Color(title = "Text color", alpha = false)
    public static PolyColor textColor = new PolyColor(0xFFFFFFFF, false, 1.0f);

    @Slider(title = "Position X (%)", min = 0.0f, max = 100.0f, step = 1.0f)
    public static float x = 2.0f;

    @Slider(title = "Position Y (%)", min = 0.0f, max = 100.0f, step = 1.0f)
    public static float y = 40.0f;

    @Slider(title = "Key size", min = 14.0f, max = 40.0f, step = 1.0f)
    public static float size = 24.0f;

    @Slider(title = "Roundness", min = 0.0f, max = 10.0f, step = 1.0f)
    public static float radius = 5.0f;

    @Switch(title = "Show mouse buttons")
    public static boolean mouse = true;

    @Switch(title = "Show space bar")
    public static boolean space = true;

    public static final OrangeKeystrokesConfig INSTANCE = new OrangeKeystrokesConfig();

    public OrangeKeystrokesConfig() {
        super("orangekeystrokes2.json", "/assets/orange/orangekeystrokes_dark.svg", "Keystrokes", Config.Category.HUD);
    }

    /** Color of a pressed key: the OneConfig GUI accent color, or the custom one. */
    public static int pressedArgb() {
        if (useAccent) {
            try {
                PolyColor accent = org.polyfrost.oneconfig.internal.ThemeConfig.accentColor;
                if (accent != null) return (0xE6 << 24) | (accent.getRawArgb() & 0xFFFFFF);
            } catch (Throwable ignored) {
                // fall through to the custom color
            }
        }
        return argb(pressedColor, 0xE6FF7A00);
    }

    public static int argb(PolyColor c, int fallback) {
        return c == null ? fallback : c.getRawArgb();
    }
}
