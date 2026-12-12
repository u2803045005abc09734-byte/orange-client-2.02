package de.orange.client.hud;

import de.orange.client.capes.CapeService;
import org.polyfrost.oneconfig.api.hud.v1.Hud;
import org.polyfrost.oneconfig.api.hud.v1.TextHud;

/**
 * Shows what the connection to the Orange server is doing: whether it answers, how many other Orange Client players
 * are around (their badge and cape show up through that connection) and, if something is wrong, why.
 *
 * <p>Off until it is added in the OneConfig "Edit HUD" screen. Read live in {@link #getText()} like the other text
 * HUDs, because OneConfig draws copies of a registered HUD.
 */
public final class OrangeStatusHud extends TextHud {
    public OrangeStatusHud() {
        super("orangestatus.json", "Orange Status", Hud.Category.Companion.getINFO(), "Orange: ", "");
    }

    @Override
    protected String getText() {
        return CapeService.statusText();
    }

    /** Re-reads the status twice a second (the unit is nanoseconds). */
    @Override
    public long updateFrequency() {
        return 500_000_000L;
    }
}
