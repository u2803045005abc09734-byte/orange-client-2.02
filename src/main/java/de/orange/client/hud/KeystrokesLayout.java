package de.orange.client.hud;

import java.util.ArrayList;
import java.util.List;

/** Geometry of the Keystrokes HUD in GUI units (pure Java). Proportions follow the Orange keystrokes icon. */
final class KeystrokesLayout {
    static final float GAP_X = 0.21f;
    static final float GAP_Y = 0.12f;
    static final float BAR_HEIGHT = 0.70f;

    static final class Key {
        final String id;
        final int x;
        final int y;
        final int w;
        final int h;

        Key(String id, int x, int y, int w, int h) {
            this.id = id;
            this.x = x;
            this.y = y;
            this.w = w;
            this.h = h;
        }
    }

    final int size;
    final int totalW;
    final int totalH;
    final List<Key> keys = new ArrayList<>();

    KeystrokesLayout(float boxW, boolean space, boolean mouse) {
        size = Math.max(10, Math.round(boxW / (3.0f + 2.0f * GAP_X)));
        int gapX = Math.max(2, Math.round(size * GAP_X));
        int gapY = Math.max(2, Math.round(size * GAP_Y));
        int barH = Math.max(8, Math.round(size * BAR_HEIGHT));
        totalW = size * 3 + gapX * 2;
        keys.add(new Key("W", size + gapX, 0, size, size));
        keys.add(new Key("A", 0, size + gapY, size, size));
        keys.add(new Key("S", size + gapX, size + gapY, size, size));
        keys.add(new Key("D", (size + gapX) * 2, size + gapY, size, size));
        int rowY = (size + gapY) * 2;
        if (space) {
            keys.add(new Key("SPACE", 0, rowY, totalW, barH));
            rowY += barH + gapY;
        }
        if (mouse) {
            int w = (totalW - gapX) / 2;
            keys.add(new Key("LMB", 0, rowY, w, barH));
            keys.add(new Key("RMB", w + gapX, rowY, w, barH));
            rowY += barH + gapY;
        }
        totalH = rowY - gapY;
    }
}
