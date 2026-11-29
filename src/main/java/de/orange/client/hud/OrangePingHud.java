package de.orange.client.hud;

import net.minecraft.class_310;
import net.minecraft.class_634;
import net.minecraft.class_640;
import org.polyfrost.oneconfig.api.hud.v1.Hud;
import org.polyfrost.oneconfig.api.hud.v1.TextHud;

/** Ping in milliseconds. Editable in the OneConfig "Edit HUD" screen. */
public final class OrangePingHud extends TextHud {
    public String text = "0 ms";

    public OrangePingHud() {
        super("orangeping.json", "Ping", Hud.Category.Companion.getINFO(), "Ping: ", "");
    }

    @Override
    protected String getText() {
        return text;
    }

    @Override
    public void setup() {
        super.setup();
        if (isReal()) {
            updateWhenChanged("text");
        }
    }

    public static void tick(OrangePingHud hud, class_310 client) {
        class_634 handler = client.method_1562();
        if (handler == null || client.field_1724 == null) {
            hud.text = "- ms";
            return;
        }
        class_640 entry = handler.method_2871(client.field_1724.method_5667());
        hud.text = entry == null ? "- ms" : entry.method_2959() + " ms";
    }
}
