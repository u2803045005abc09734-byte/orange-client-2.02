package de.orange.client.hud;

import net.minecraft.class_310;
import org.polyfrost.oneconfig.api.hud.v1.Hud;
import org.polyfrost.oneconfig.api.hud.v1.TextHud;

/** FPS counter. Editable in the OneConfig "Edit HUD" screen like any other HUD. */
public final class OrangeFpsHud extends TextHud {
    public String text = "0";

    public OrangeFpsHud() {
        super("orangefps.json", "FPS", Hud.Category.Companion.getINFO(), "FPS: ", "");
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

    public static void tick(OrangeFpsHud hud, class_310 client) {
        hud.text = Integer.toString(client.method_47599());
    }
}
