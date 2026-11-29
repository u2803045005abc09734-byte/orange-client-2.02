package de.orange.client;

import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Slider;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;

/** White OrangeClient logo in the bottom right corner of inventory screens. */
public class OrangeInventoryLogoConfig extends Config {
    @Switch(title = "Show logo in inventory")
    public static boolean enabled = true;

    @Slider(title = "Logo size", min = 16.0f, max = 96.0f, step = 1.0f)
    public static float size = 40.0f;

    @Slider(title = "Opacity (%)", min = 10.0f, max = 100.0f, step = 5.0f)
    public static float opacity = 85.0f;

    public static final OrangeInventoryLogoConfig INSTANCE = new OrangeInventoryLogoConfig();

    public OrangeInventoryLogoConfig() {
        super("orangeinventorylogo.json", "/assets/orange/orangeitemmodel_dark.svg", "Inventory Logo", Config.Category.VISUALS);
    }
}
