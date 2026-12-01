package de.orange.client;

import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Button;
import org.polyfrost.oneconfig.api.config.v1.annotations.Keybind;
import org.polyfrost.oneconfig.api.config.v1.annotations.Slider;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;
import org.polyfrost.oneconfig.api.config.v1.annotations.Text;
import org.polyfrost.oneconfig.api.ui.v1.keybind.KeybindManager;
import org.polyfrost.oneconfig.api.ui.v1.keybind.OneConfigKeybind;

/** ItemSize: size of items in your hand and on the ground, globally or per item. */
public class OrangeItemSizeConfig extends Config {
    @Switch(title = "Enable ItemSize")
    public static boolean enabled = true;

    @Keybind(title = "Open the item list (search and set sizes)")
    public static OneConfigKeybind openKey = KeybindManager.builder()
        .name("ItemSize menu").category("OrangeClient").key(346).build();

    private static boolean openHeld = false;

    /** Opens the ItemSize menu when the key is pressed (in game, no other screen open). */
    public static void tickOpenKey(net.minecraft.class_310 client) {
        boolean down = client.field_1755 == null && OrangeKeys.held(openKey);
        if (down && !openHeld) client.method_1507(new de.orange.client.gui.ItemSizeScreen());
        openHeld = down;
    }

    @SuppressWarnings("deprecation")
    @Button(title = "Per-item sizes", text = "Open item list")
    public static void openScreen() {
        net.minecraft.class_310.method_1551()
            .execute(() -> net.minecraft.class_310.method_1551().method_1507(new de.orange.client.gui.ItemSizeScreen()));
    }

    @Slider(title = "Item size in hand (%)", min = 20.0f, max = 250.0f, step = 1.0f)
    public static float handSize = 100.0f;

    @Slider(title = "Item size on the ground (%)", min = 20.0f, max = 400.0f, step = 1.0f)
    public static float groundSize = 100.0f;

    @Text(title = "Per-item sizes (advanced text)", multiline = true,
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

    /** Stored sizes of one item as {hand, ground} multipliers; 1.0 when not customized. */
    public static float[] sizesOf(String id) {
        parse();
        float[] custom = PARSED.get(id);
        if (custom == null) return new float[] {1.0f, 1.0f};
        return new float[] {
            Float.isNaN(custom[0]) ? 1.0f : custom[0] / 100.0f,
            Float.isNaN(custom[1]) ? 1.0f : custom[1] / 100.0f
        };
    }

    public static boolean isCustom(String id) {
        parse();
        return PARSED.containsKey(id);
    }

    /** Stores multipliers for one item (1.0 / 1.0 removes the entry) and rewrites the text field. */
    public static void setSizes(String id, float hand, float ground) {
        parse();
        if (Math.abs(hand - 1.0f) < 0.005f && Math.abs(ground - 1.0f) < 0.005f) {
            PARSED.remove(id);
        } else {
            PARSED.put(id, new float[] {hand * 100.0f, ground * 100.0f});
        }
        StringBuilder out = new StringBuilder();
        for (java.util.Map.Entry<String, float[]> entry : new java.util.TreeMap<>(PARSED).entrySet()) {
            if (out.length() > 0) out.append('\n');
            out.append(entry.getKey()).append("=hand:").append(Math.round(entry.getValue()[0]))
                .append(",ground:").append(Math.round(entry.getValue()[1]));
        }
        itemSizes = out.toString();
        parsedFrom = itemSizes;
    }

    public static void clearAll() {
        PARSED.clear();
        itemSizes = "";
        parsedFrom = "";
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
