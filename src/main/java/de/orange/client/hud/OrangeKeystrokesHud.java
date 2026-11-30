package de.orange.client.hud;

import java.util.List;
import org.polyfrost.compose.render.PolyColor;
import org.polyfrost.oneconfig.api.hud.v1.Hud;
import org.polyfrost.oneconfig.api.hud.v1.TextRun;
import org.polyfrost.oneconfig.api.hud.v1.TextHud;

/**
 * Invisible placeholder that makes Keystrokes movable and scalable in the OneConfig "Edit HUD" screen.
 * The keys themselves are drawn by {@link KeystrokesRenderer} inside the placeholder's box.
 */
public final class OrangeKeystrokesHud extends TextHud {
    private static final String LINE = "WWWWWWWWWWW";
    private static final PolyColor CLEAR = new PolyColor(0x00000000, false, 1.0f);

    public OrangeKeystrokesHud() {
        super("orangekeystrokes_hud.json", "Keystrokes", Hud.Category.Companion.getINFO(), "", "");
    }

    @Override
    protected String getText() {
        return LINE;
    }

    @Override
    protected List<TextRun> getTextRuns() {
        StringBuilder text = new StringBuilder();
        for (int i = 0; i < 8; i++) {
            if (i > 0) text.append('\n');
            text.append(LINE);
        }
        return List.of(new TextRun(text.toString(), CLEAR, false, false, false));
    }
}
