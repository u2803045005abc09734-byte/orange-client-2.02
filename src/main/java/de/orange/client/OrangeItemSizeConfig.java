package de.orange.client;

import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Slider;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;
import org.polyfrost.oneconfig.api.config.v1.annotations.Text;

/** ItemSize: size of items in your hand and on the ground, globally or per item. */
public class OrangeItemSizeConfig extends Config {
    @Switch(title = "Enable ItemSize")
    public static boolean enabled = true;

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
        if (!enabled) return 1.0f;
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

    public static final OrangeItemSizeConfig INSTANCE = new OrangeItemSizeConfig();

    public OrangeItemSizeConfig() {
        super("orangeitemsize.json", "/assets/orange/orangeitemsize_dark.svg", "ItemSize", Config.Category.VISUALS);
    }
}
