package de.orange.client.hud;

import net.minecraft.class_310;
import org.polyfrost.oneconfig.api.hud.v1.Hud;
import org.polyfrost.oneconfig.api.hud.v1.TextHud;

/**
 * FPS counter. Editable in the OneConfig "Edit HUD" screen like any other HUD.
 *
 * <p>The text is read live in {@link #getText()}. OneConfig draws copies of a registered HUD, so a value that
 * is only written into the registered prototype (as an earlier version did) never reaches the copy on screen.
 */
public final class OrangeFpsHud extends TextHud {
    public OrangeFpsHud() {
        super("orangefps.json", "FPS", Hud.Category.Companion.getINFO(), "FPS: ", "");
    }

    @Override
    protected String getText() {
        class_310 client = class_310.method_1551();
        return client == null ? "0" : Integer.toString(client.method_47599());
    }

    /** Re-reads the counter five times a second (the unit is nanoseconds). */
    @Override
    public long updateFrequency() {
        return 200_000_000L;
    }
}
