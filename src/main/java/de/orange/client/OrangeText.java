package de.orange.client;

import net.minecraft.class_11719;
import net.minecraft.class_2561;
import net.minecraft.class_2960;
import net.minecraft.class_310;
import net.minecraft.class_5250;

/** Text helpers shared by the name tag and tab list mixins. */
public final class OrangeText {
    /** Private-use code point the badge fonts map to the Orange logo. */
    private static final String BADGE_GLYPH = "";

    /** Highest GUI scale that has its own pre-rendered badge font (orange_badge_1 .. orange_badge_8). */
    private static final int MAX_BADGE_SCALE = 8;

    private OrangeText() {}

    /** Badge for world-space name tags (48px glyph, scaled with the name tag). */
    public static class_5250 badge() {
        class_11719.class_11721 font =
            new class_11719.class_11721(class_2960.method_60655((String)"orange", (String)"orange_badge"));
        return class_2561.method_43470(BADGE_GLYPH).method_27694(style -> style.method_27704(font));
    }

    /**
     * Badge for GUI text such as the tab list. Font textures are sampled without smoothing, so there is
     * one glyph per GUI scale whose texels map 1:1 to screen pixels; a single big texture would be
     * thinned out into scattered dots at this size.
     */
    public static class_5250 tabBadge() {
        int scale = 1;
        try {
            scale = (int) class_310.method_1551().method_22683().method_4495();
        } catch (Throwable ignored) {
            // No window yet; the smallest glyph is fine
        }
        scale = Math.max(1, Math.min(MAX_BADGE_SCALE, scale));
        class_11719.class_11721 font =
            new class_11719.class_11721(class_2960.method_60655((String)"orange", (String)("orange_badge_" + scale)));
        return class_2561.method_43470(BADGE_GLYPH).method_27694(style -> style.method_27704(font));
    }

    /** Text in the Right Shift GUI font (Poppins). */
    public static class_5250 ui(String text) {
        class_11719.class_11721 font =
            new class_11719.class_11721(class_2960.method_60655((String)"orange", (String)"ui"));
        return class_2561.method_43470(text).method_27694(style -> style.method_27704(font));
    }

    public static class_5250 colored(String text, int rgb) {
        return class_2561.method_43470(text).method_27694(style -> style.method_36139(rgb));
    }
}
