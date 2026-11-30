package de.orange.client;

import net.minecraft.class_11719;
import net.minecraft.class_2561;
import net.minecraft.class_2960;
import net.minecraft.class_5250;

/** Text helpers shared by the name tag and tab list mixins. */
public final class OrangeText {
    private OrangeText() {}

    public static class_5250 badge() {
        class_11719.class_11721 font =
            new class_11719.class_11721(class_2960.method_60655((String)"orange", (String)"orange_badge"));
        return class_2561.method_43470((String)"").method_27694(style -> style.method_27704(font));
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
