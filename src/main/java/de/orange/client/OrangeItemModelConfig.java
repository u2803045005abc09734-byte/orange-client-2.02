package de.orange.client;

import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Slider;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;
import org.polyfrost.oneconfig.api.config.v1.annotations.Text;

/** Item Model: height of the burning fire overlay and of the shield (also while blocking). */
public class OrangeItemModelConfig extends Config {
    @Slider(title = "Fire height (%)", min = 0.0f, max = 100.0f, step = 1.0f)
    public static float fireHeight = 100.0f;

    @Slider(title = "Shield height", min = -50.0f, max = 50.0f, step = 1.0f)
    public static float shieldHeight = 0.0f;

    @Switch(title = "Apply shield height while blocking")
    public static boolean shieldWhileBlocking = true;

    @Slider(title = "Item size in hand (%)", min = 20.0f, max = 250.0f, step = 1.0f)
    public static float handSize = 100.0f;

    @Slider(title = "Item size on the ground (%)", min = 20.0f, max = 400.0f, step = 1.0f)
    public static float groundSize = 100.0f;

    @Text(title = "Per-item sizes", multiline = true,
        placeholder = "minecraft:diamond_sword=hand:80,ground:150  (one item per line)")
    public static String itemSizes = "";

    private static String parsedFrom = null;
    private static final java.util.HashMap<String, float[]> PARSED = new java.util.HashMap<>();

    private static void parse() {
        String src = itemSizes == null ? "" : itemSizes;
        if (src.equals(parsedFrom)) return;
        parsedFrom = src;
        PARSED.clear();
        for (String line : src.split("[\\r\\n;]+")) {
            int eq = line.indexOf('=');
            if (eq <= 0) continue;
            String id = line.substring(0, eq).trim().toLowerCase(java.util.Locale.ROOT);
            if (!id.contains(":")) id = "minecraft:" + id;
            float[] sizes = {Float.NaN, Float.NaN};
            for (String part : line.substring(eq + 1).split(",")) {
                String[] kv = part.trim().split(":");
                if (kv.length != 2) continue;
                try {
                    float v = Float.parseFloat(kv[1].trim().replace("%", ""));
                    if (kv[0].trim().equalsIgnoreCase("hand")) sizes[0] = v;
                    else if (kv[0].trim().equalsIgnoreCase("ground")) sizes[1] = v;
                } catch (NumberFormatException ignored) {
                }
            }
            PARSED.put(id, sizes);
        }
    }

    private static float scale(String id, boolean hand) {
        parse();
        float[] custom = id == null ? null : PARSED.get(id);
        float value = hand ? handSize : groundSize;
        if (custom != null && !Float.isNaN(custom[hand ? 0 : 1])) value = custom[hand ? 0 : 1];
        return Math.max(5.0f, Math.min(500.0f, value)) / 100.0f;
    }

    public static float handScale(String id) {
        return scale(id, true);
    }

    public static float groundScale(String id) {
        return scale(id, false);
    }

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
