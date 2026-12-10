package de.orange.client.hud;

import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import net.minecraft.class_1011;
import net.minecraft.class_1043;
import net.minecraft.class_2960;
import net.minecraft.class_310;

/**
 * The round key letters (see {@link GlyphMask}) as small textures, generated for the exact number of screen pixels a
 * key covers and drawn 1:1, like the key shapes in {@link RoundedKeyTextures}.
 */
final class GlyphTextures {
    private GlyphTextures() {}

    static final class Word {
        final class_2960 id;
        final int w;
        final int h;
        long lastUsed;

        Word(class_2960 id, int w, int h) {
            this.id = id;
            this.w = w;
            this.h = h;
        }
    }

    private static final int MAX_IDLE_FRAMES = 120;
    private static final int MAX_ENTRIES = 24;
    private static final Map<String, Word> CACHE = new HashMap<>();
    private static long frame;
    private static int counter;

    /** Call once per rendered frame before {@link #get}. */
    static void beginFrame() {
        frame++;
        if (CACHE.size() <= MAX_ENTRIES) return;
        class_310 mc = class_310.method_1551();
        Iterator<Map.Entry<String, Word>> it = CACHE.entrySet().iterator();
        while (it.hasNext()) {
            Word word = it.next().getValue();
            // Never free a texture that was queued for drawing recently: the GUI renders deferred.
            if (frame - word.lastUsed > MAX_IDLE_FRAMES) {
                mc.method_1531().method_4615(word.id);
                it.remove();
            }
        }
    }

    /** The letters of {@code label}, centered for a key of keyW x keyH screen pixels. */
    static Word get(String label, int keyW, int keyH, float capPx, float strokePx) {
        String key = label + "/" + keyW + "x" + keyH + "/" + Math.round(capPx * 4.0f) + "/" + Math.round(strokePx * 4.0f);
        Word word = CACHE.get(key);
        if (word == null) {
            word = create(label, keyW, keyH, capPx, strokePx);
            CACHE.put(key, word);
        }
        word.lastUsed = frame;
        return word;
    }

    private static Word create(String label, int keyW, int keyH, float capPx, float strokePx) {
        GlyphMask mask = GlyphMask.word(label, capPx, strokePx, keyW, keyH);
        int[] argb = mask.pixels();
        int id = counter++;
        class_2960 textureId = class_2960.method_60655("orange", "keystrokes/glyph_" + id);
        class_1011 image = new class_1011(mask.w, mask.h, false);
        for (int y = 0; y < mask.h; y++) {
            for (int x = 0; x < mask.w; x++) {
                image.method_61941(x, y, argb[y * mask.w + x]);
            }
        }
        class_1043 texture = new class_1043(() -> "Orange key letters " + id, image);
        class_310.method_1551().method_1531().method_4616(textureId, texture);
        return new Word(textureId, mask.w, mask.h);
    }
}
