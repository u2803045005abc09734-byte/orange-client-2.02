package de.orange.client;

import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Slider;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;

/** Item Model: height of the burning fire overlay and of the shield (also while blocking). */
public class OrangeItemModelConfig extends Config {
    @Slider(title = "Fire height (%)", min = 0.0f, max = 100.0f, step = 1.0f)
    public static float fireHeight = 100.0f;

    @Slider(title = "Shield height", min = -50.0f, max = 50.0f, step = 1.0f)
    public static float shieldHeight = 0.0f;

    @Switch(title = "Apply shield height while blocking")
    public static boolean shieldWhileBlocking = true;

    public static final OrangeItemModelConfig INSTANCE = new OrangeItemModelConfig();

    public OrangeItemModelConfig() {
        super("orangeitemmodel.json", "/assets/orange/orangeitemmodel_dark.svg", "Item Model", Config.Category.VISUALS);
    }

    /** Vertical translation (in blocks) applied to the fire overlay. */
    public static float fireOffset() {
        return -(1.0f - Math.max(0.0f, Math.min(100.0f, fireHeight)) / 100.0f) * 0.6f;
    }

    /** Vertical translation applied to a held shield. */
    public static float shieldOffset(boolean blocking) {
        if (blocking && !shieldWhileBlocking) return 0.0f;
        return shieldHeight / 100.0f;
    }
}
