package de.orange.client;

import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Slider;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;

/** Cobweb color: tints cobwebs in the world. */
public class OrangeCobwebConfig extends Config {
    @Switch(title = "Enable cobweb color")
    public static boolean enabled = true;

    @Slider(title = "Red", min = 0.0f, max = 255.0f, step = 1.0f)
    public static float red = 255.0f;

    @Slider(title = "Green", min = 0.0f, max = 255.0f, step = 1.0f)
    public static float green = 122.0f;

    @Slider(title = "Blue", min = 0.0f, max = 255.0f, step = 1.0f)
    public static float blue = 0.0f;

    public static final OrangeCobwebConfig INSTANCE = new OrangeCobwebConfig();

    public OrangeCobwebConfig() {
        super("orangecobweb.json", "/assets/orange/orangecobweb_dark.svg", "Cobweb Color", Config.Category.VISUALS);
    }

    public static int rgb() {
        if (!enabled) return 0xFFFFFF;
        return ((int) red << 16) | ((int) green << 8) | (int) blue;
    }
}
