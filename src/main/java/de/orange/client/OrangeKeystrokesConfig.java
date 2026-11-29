package de.orange.client;

import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Slider;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;

/** Keystrokes HUD (WASD, mouse buttons, space). */
public class OrangeKeystrokesConfig extends Config {
    @Switch(title = "Enable Keystrokes")
    public static boolean enabled = true;

    @Slider(title = "Position X (%)", min = 0.0f, max = 100.0f, step = 1.0f)
    public static float x = 2.0f;

    @Slider(title = "Position Y (%)", min = 0.0f, max = 100.0f, step = 1.0f)
    public static float y = 40.0f;

    @Slider(title = "Key size", min = 14.0f, max = 40.0f, step = 1.0f)
    public static float size = 22.0f;

    @Slider(title = "Background opacity (%)", min = 0.0f, max = 100.0f, step = 5.0f)
    public static float opacity = 55.0f;

    @Switch(title = "Show mouse buttons")
    public static boolean mouse = true;

    @Switch(title = "Show space bar")
    public static boolean space = true;

    public static final OrangeKeystrokesConfig INSTANCE = new OrangeKeystrokesConfig();

    public OrangeKeystrokesConfig() {
        super("orangekeystrokes.json", "/assets/orange/orangekeystrokes_dark.svg", "Keystrokes", Config.Category.HUD);
    }
}
