package de.orange.client.hud;

import net.minecraft.class_310;
import net.minecraft.class_634;
import net.minecraft.class_640;
import org.polyfrost.oneconfig.api.hud.v1.Hud;
import org.polyfrost.oneconfig.api.hud.v1.TextHud;

/**
 * Ping in milliseconds. Editable in the OneConfig "Edit HUD" screen.
 * Read live in {@link #getText()} for the same reason as {@link OrangeFpsHud}.
 */
public final class OrangePingHud extends TextHud {
    public OrangePingHud() {
        super("orangeping.json", "Ping", Hud.Category.Companion.getINFO(), "Ping: ", "");
    }

    @Override
    protected String getText() {
        class_310 client = class_310.method_1551();
        if (client == null) return "- ms";
        class_634 handler = client.method_1562();
        if (handler == null || client.field_1724 == null) return "- ms";
        class_640 entry = handler.method_2871(client.field_1724.method_5667());
        return entry == null ? "- ms" : entry.method_2959() + " ms";
    }

    /** Re-reads the latency twice a second (the unit is nanoseconds). */
    @Override
    public long updateFrequency() {
        return 500_000_000L;
    }
}
