package de.orange.client.hud;

import net.minecraft.class_10799;
import net.minecraft.class_2960;
import net.minecraft.class_310;
import net.minecraft.class_332;
import org.joml.Matrix3x2fStack;

/**
 * Smooth, anti-aliased rounded rectangles for screens: a filled box with an optional border, at any size.
 *
 * <p>Each box is put together from one small corner texture (shared by every box with the same corner radius, see
 * {@link RoundedKeyTextures}) and plain rectangles for the straight parts. The corners are generated for the real
 * screen resolution (GUI units x GUI scale) and drawn 1:1, so they are crisp at every GUI scale, and a box can
 * change its size every frame without a new texture.
 */
public final class RoundedDraw {
    private RoundedDraw() {}

    private static boolean broken;

    /** Call once per rendered frame, before the first box of that frame is drawn. */
    public static void beginFrame() {
        if (broken) return;
        try {
            RoundedKeyTextures.beginFrame();
        } catch (Throwable error) {
            fail(error);
        }
    }

    /** A filled rounded rectangle. Position, size and radius are in GUI units; {@code color} is ARGB. */
    public static void fill(class_332 ctx, float x, float y, float w, float h, float radius, int color) {
        box(ctx, x, y, w, h, radius, color, 0.0f, 0);
    }

    /**
     * A filled rounded rectangle with a border drawn on top of its outer edge. {@code border} is the thickness in GUI
     * units (at least one screen pixel is drawn); {@code borderColor} is ARGB.
     */
    public static void box(class_332 ctx, float x, float y, float w, float h, float radius, int color,
                           float border, int borderColor) {
        class_310 mc = class_310.method_1551();
        if (mc == null || mc.method_22683() == null) return;
        Matrix3x2fStack pose = ctx.method_51448();
        float gui = (float) mc.method_22683().method_4495();
        float unit = pose.m00() * gui;
        if (!(unit > 0.0f) || !(gui > 0.0f)) return;
        float originX = pose.m20() * gui;
        float originY = pose.m21() * gui;
        int x0 = Math.round(originX + x * unit);
        int y0 = Math.round(originY + y * unit);
        int pw = Math.round(originX + (x + w) * unit) - x0;
        int ph = Math.round(originY + (y + h) * unit) - y0;
        if (pw <= 0 || ph <= 0) return;
        int r = Math.max(0, Math.min(Math.round(radius * unit), Math.min(pw, ph) / 2));
        int bw = border > 0.0f ? Math.max(1, Math.round(border * unit)) : 0;
        boolean smooth = !broken && r >= 2;

        pose.pushMatrix();
        try {
            // From here on one unit is one screen pixel.
            pose.identity();
            pose.scale(1.0f / gui, 1.0f / gui);
            try {
                draw(ctx, x0, y0, pw, ph, r, bw, color, borderColor, smooth);
            } catch (Throwable error) {
                fail(error);
                draw(ctx, x0, y0, pw, ph, r, bw, color, borderColor, false);
            }
        } finally {
            pose.popMatrix();
        }
    }

    private static void fail(Throwable error) {
        broken = true;
        System.err.println("[OrangeClient] Rounded corners unavailable, using square boxes: " + error);
    }

    private static void rect(class_332 ctx, int x1, int y1, int x2, int y2, int color) {
        if (x2 > x1 && y2 > y1) {
            ctx.method_25294(x1, y1, x2, y2, color);
        }
    }

    private static void draw(class_332 ctx, int x, int y, int w, int h, int r, int bw, int fill, int border,
                             boolean smooth) {
        boolean hasBorder = bw > 0 && (border >>> 24) != 0;
        if (!smooth) {
            if (hasBorder) {
                rect(ctx, x, y, x + w, y + h, border);
                rect(ctx, x + bw, y + bw, x + w - bw, y + h - bw, fill);
            } else {
                rect(ctx, x, y, x + w, y + h, fill);
            }
            return;
        }

        int d = r * 2;
        // White corner shapes; they are tinted with the fill / border color when drawn.
        RoundedKeyTextures.Shape corner = RoundedKeyTextures.get(d, d, r, Math.max(1, bw), 0xFFFFFFFF, 0xFFFFFFFF);

        // Fill: the middle column, the left and right strips between the corners, and the four corners.
        rect(ctx, x + r, y, x + w - r, y + h, fill);
        rect(ctx, x, y + r, x + r, y + h - r, fill);
        rect(ctx, x + w - r, y + r, x + w, y + h - r, fill);
        corners(ctx, corner.fill, x, y, w, h, r, fill);

        if (hasBorder) {
            rect(ctx, x + r, y, x + w - r, y + bw, border);
            rect(ctx, x + r, y + h - bw, x + w - r, y + h, border);
            rect(ctx, x, y + r, x + bw, y + h - r, border);
            rect(ctx, x + w - bw, y + r, x + w, y + h - r, border);
            corners(ctx, corner.ring, x, y, w, h, r, border);
        }
    }

    /** Draws the four quarters of a (2r x 2r) corner texture into the corners of the box. */
    private static void corners(class_332 ctx, class_2960 texture, int x, int y, int w, int h, int r, int color) {
        int d = r * 2;
        quarter(ctx, texture, x, y, 0, 0, r, d, color);
        quarter(ctx, texture, x + w - r, y, r, 0, r, d, color);
        quarter(ctx, texture, x, y + h - r, 0, r, r, d, color);
        quarter(ctx, texture, x + w - r, y + h - r, r, r, r, d, color);
    }

    private static void quarter(class_332 ctx, class_2960 texture, int x, int y, int u, int v, int size, int textureSize,
                                int color) {
        ctx.method_25293(class_10799.field_56883, texture, x, y, (float) u, (float) v, size, size, size, size,
            textureSize, textureSize, color);
    }
}
