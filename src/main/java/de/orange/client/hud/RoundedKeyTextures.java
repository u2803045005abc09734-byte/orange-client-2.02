package de.orange.client.hud;

import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import net.minecraft.class_1011;
import net.minecraft.class_1043;
import net.minecraft.class_2960;
import net.minecraft.class_310;

/**
 * Pixel-exact, anti-aliased rounded key shapes. Each shape is generated at the real screen resolution
 * (GUI size x GUI scale) as two small textures (a white fill mask that is tinted when drawn, and the baked
 * gradient outline) and drawn 1:1, so the corners are smooth at every GUI scale.
 */
final class RoundedKeyTextures {
    private RoundedKeyTextures() {}

    static final class Shape {
        final class_2960 fill;
        final class_2960 ring;
        final int pxW;
        final int pxH;
        long lastUsed;

        Shape(class_2960 fill, class_2960 ring, int pxW, int pxH) {
            this.fill = fill;
            this.ring = ring;
            this.pxW = pxW;
            this.pxH = pxH;
        }
    }

    private static final int MAX_IDLE_FRAMES = 120;
    private static final int MAX_ENTRIES = 12;
    private static final Map<String, Shape> CACHE = new HashMap<>();
    private static long frame;
    private static int counter;

    /** Call once per rendered frame before {@link #get}. */
    static void beginFrame() {
        frame++;
        if (CACHE.size() <= MAX_ENTRIES) return;
        class_310 mc = class_310.method_1551();
        Iterator<Map.Entry<String, Shape>> it = CACHE.entrySet().iterator();
        while (it.hasNext()) {
            Shape shape = it.next().getValue();
            // Never free a texture that was queued for drawing recently: the GUI renders deferred.
            if (frame - shape.lastUsed > MAX_IDLE_FRAMES) {
                mc.method_1531().method_4615(shape.fill);
                mc.method_1531().method_4615(shape.ring);
                it.remove();
            }
        }
    }

    static Shape get(int pxW, int pxH, float radiusPx, float ringPx, int borderFrom, int borderTo) {
        String key = pxW + "x" + pxH + "/" + Math.round(radiusPx * 4.0f) + "/" + Math.round(ringPx * 4.0f)
            + "/" + Integer.toHexString(borderFrom) + "/" + Integer.toHexString(borderTo);
        Shape shape = CACHE.get(key);
        if (shape == null) {
            shape = create(pxW, pxH, radiusPx, ringPx, borderFrom, borderTo);
            CACHE.put(key, shape);
        }
        shape.lastUsed = frame;
        return shape;
    }

    private static Shape create(int pxW, int pxH, float radiusPx, float ringPx, int borderFrom, int borderTo) {
        RoundedMask mask = new RoundedMask(pxW, pxH, radiusPx, ringPx);
        int id = counter++;
        class_2960 fillId = class_2960.method_60655("orange", "keystrokes/fill_" + id);
        class_2960 ringId = class_2960.method_60655("orange", "keystrokes/ring_" + id);
        register(fillId, "Orange key fill " + id, pxW, pxH, mask.fillPixels());
        register(ringId, "Orange key ring " + id, pxW, pxH, mask.ringPixels(borderFrom, borderTo));
        return new Shape(fillId, ringId, pxW, pxH);
    }

    private static void register(class_2960 id, String name, int w, int h, int[] argb) {
        class_1011 image = new class_1011(w, h, false);
        for (int y = 0; y < h; y++) {
            for (int x = 0; x < w; x++) {
                image.method_61941(x, y, argb[y * w + x]);
            }
        }
        class_1043 texture = new class_1043(() -> name, image);
        class_310.method_1551().method_1531().method_4616(id, texture);
    }
}
