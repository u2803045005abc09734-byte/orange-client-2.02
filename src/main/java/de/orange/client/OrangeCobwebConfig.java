package de.orange.client;

import org.polyfrost.compose.render.PolyColor;
import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Color;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;

/** Cobweb color: tints cobwebs in the world (RGB color picker). */
public class OrangeCobwebConfig extends Config {
    @Switch(title = "Enable cobweb color")
    public static boolean enabled = true;

    @Color(title = "Cobweb color", alpha = false)
    public static PolyColor color = new PolyColor(0xFFFF7A00, false, 1.0f);

    public static final OrangeCobwebConfig INSTANCE = new OrangeCobwebConfig();

    public OrangeCobwebConfig() {
        super("orangecobweb2.json", "/assets/orange/orangecobweb_dark.svg", "Cobweb Color", Config.Category.VISUALS);
    }

    public static int rgb() {
        if (!enabled || color == null) return 0xFFFFFF;
        return color.getRawArgb() & 0xFFFFFF;
    }
}
