package de.orange.client.hud;

import de.orange.client.OrangeKeystrokesConfig;
import kotlin.Pair;
import net.minecraft.class_332;
import org.polyfrost.oneconfig.api.hud.v1.Hud;
import org.polyfrost.oneconfig.api.hud.v1.HudResize;
import org.polyfrost.oneconfig.api.hud.v1.LegacyHud;

/**
 * Keystrokes as a real OneConfig HUD: it is listed, shown, moved and scaled in the "Edit HUD" screen like every
 * other HUD. It draws itself (see {@link KeystrokesRenderer}); OneConfig positions and scales the drawing and
 * reads the HUD's size from {@link #getWidth()} and {@link #getHeight()}.
 */
public final class OrangeKeystrokesHud extends LegacyHud {
    public OrangeKeystrokesHud() {
        // A new id: the invisible placeholder of earlier versions saved its own, unrelated settings.
        super("orangekeystrokes_hud2.json", "Keystrokes", Hud.Category.Companion.getINFO());
        // Like before, no keys over inventories and menus (they stay visible in chat and in the HUD editor).
        setShowInScreens(false);
    }

    private static KeystrokesLayout layout() {
        return KeystrokesLayout.of(OrangeKeystrokesConfig.size, OrangeKeystrokesConfig.space, OrangeKeystrokesConfig.mouse);
    }

    @Override
    public float getWidth() {
        return layout().totalW;
    }

    @Override
    public float getHeight() {
        return layout().totalH;
    }

    @Override
    public void render(class_332 graphics) {
        KeystrokesRenderer.render(graphics, layout());
    }

    /** Nothing to refresh: the keys are read when they are drawn. */
    @Override
    public boolean update() {
        return false;
    }

    /** The "Enable Keystrokes" switch in the Right Shift menu. The HUD editor shows the keys regardless. */
    @Override
    public boolean shouldShow() {
        return OrangeKeystrokesConfig.enabled;
    }

    /** Visible right away on a fresh install, not only after it was added in the HUD editor. */
    @Override
    public boolean showByDefault() {
        return true;
    }

    /** The size changes through the HUD scale (and "Size" in the Right Shift menu), never by stretching the box. */
    @Override
    public HudResize getResizeAxes() {
        return HudResize.None;
    }

    @Override
    public Pair<Float, Float> defaultPosition() {
        return new Pair<>(6.0f, 80.0f);
    }
}
