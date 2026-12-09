package de.orange.client;

import org.polyfrost.oneconfig.api.config.v1.Property;

/**
 * OrangeCrosshair (polycrosshair) could draw the crosshair "inverted" (option "Vanilla Blending"): the colors behind the
 * crosshair are inverted, so it looks see-through and colors such as the Enemy crosshair's do not show up as chosen.
 * The bundle builder (tools/make_bundle.py) patches the renderer so the crosshair is always solid; the mixins in
 * de.orange.client.mixin call this to take the now pointless option out of the OneConfig menu.
 *
 * <p>Everything here is best effort: a failure only leaves the menu entry visible and never stops the game.
 */
public final class OrangeCrosshairTweaks {
    private OrangeCrosshairTweaks() {
    }

    /** Hides the given OneConfig options (a group's toggle hides the whole group). */
    public static void hide(Property<?>... options) {
        for (Property<?> option : options) {
            if (option == null) {
                continue;
            }
            try {
                option.addDisplayCondition(() -> Property.Display.HIDDEN);
            } catch (Throwable error) {
                System.err.println("[OrangeClient] Could not hide a crosshair option: " + error);
            }
        }
    }
}
