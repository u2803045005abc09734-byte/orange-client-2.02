package de.orange.client.hud;

import java.util.ArrayList;
import java.util.List;

/**
 * Geometry of the Keystrokes HUD in HUD units (pure Java). Proportions follow the Orange keystrokes icon.
 * OneConfig scales the whole HUD afterwards, so the layout only needs to know the size of one key.
 */
final class KeystrokesLayout {
    static final float GAP_X = 0.21f;
    static final float GAP_Y = 0.12f;
    static final float BAR_HEIGHT = 0.70f;
    /** Edge length of a square key at 100% size. */
    static final int BASE_SIZE = 22;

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
    final boolean space;
    final boolean mouse;
    final int totalW;
    final int totalH;
    final List<Key> keys = new ArrayList<>();

    private static KeystrokesLayout last;

    /** Key edge length for a size in percent (100 = {@link #BASE_SIZE}). */
    static int sizeFor(float percent) {
        if (!(percent > 0.0f)) percent = 100.0f;
        return Math.max(8, Math.round(BASE_SIZE * percent / 100.0f));
    }

    /** Layout for the current settings; the last one is reused because it is asked for several times per frame. */
    static synchronized KeystrokesLayout of(float percent, boolean space, boolean mouse) {
        int size = sizeFor(percent);
        KeystrokesLayout cached = last;
        if (cached != null && cached.size == size && cached.space == space && cached.mouse == mouse) {
            return cached;
        }
        KeystrokesLayout fresh = new KeystrokesLayout(size, space, mouse);
        last = fresh;
        return fresh;
    }

    KeystrokesLayout(int size, boolean space, boolean mouse) {
        this.size = size;
        this.space = space;
        this.mouse = mouse;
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
