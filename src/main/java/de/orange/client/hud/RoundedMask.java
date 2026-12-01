package de.orange.client.hud;

/**
 * Anti-aliased rounded-rectangle masks, computed with a signed distance field.
 * Pure Java (no Minecraft classes) so the shapes can be tested outside the game.
 */
final class RoundedMask {
    final int w;
    final int h;
    /** Coverage 0..1 of the whole shape. */
    final float[] fill;
    /** Coverage 0..1 of the outline ring (thickness {@code ringPx}, inside the shape). */
    final float[] ring;

    RoundedMask(int w, int h, float radius, float ringPx) {
        this.w = w;
        this.h = h;
        this.fill = new float[w * h];
        this.ring = new float[w * h];
        float r = Math.max(0.0f, Math.min(radius, Math.min(w, h) / 2.0f));
        double cx = w / 2.0;
        double cy = h / 2.0;
        double innerHw = w / 2.0 - ringPx;
        double innerHh = h / 2.0 - ringPx;
        double innerR = Math.max(0.0, r - ringPx);
        for (int y = 0; y < h; y++) {
            for (int x = 0; x < w; x++) {
                double px = x + 0.5;
                double py = y + 0.5;
                float outer = coverage(sd(px, py, cx, cy, w / 2.0, h / 2.0, r));
                float inner = (innerHw > 0 && innerHh > 0)
                    ? coverage(sd(px, py, cx, cy, innerHw, innerHh, Math.min(innerR, Math.min(innerHw, innerHh))))
                    : 0.0f;
                int i = y * w + x;
                fill[i] = outer;
                ring[i] = Math.max(0.0f, outer - inner);
            }
        }
    }

    /** Signed distance (negative inside) to a rounded rectangle centered at (cx, cy). */
    static double sd(double px, double py, double cx, double cy, double hw, double hh, double r) {
        double qx = Math.abs(px - cx) - (hw - r);
        double qy = Math.abs(py - cy) - (hh - r);
        double ox = Math.max(qx, 0.0);
        double oy = Math.max(qy, 0.0);
        return Math.hypot(ox, oy) + Math.min(Math.max(qx, qy), 0.0) - r;
    }

    static float coverage(double distance) {
        return (float) Math.max(0.0, Math.min(1.0, 0.5 - distance));
    }

    /** Linear interpolation of two ARGB colors (per channel, not premultiplied). */
    static int lerpArgb(int a, int b, float t) {
        int out = 0;
        for (int shift = 24; shift >= 0; shift -= 8) {
            int ca = (a >>> shift) & 0xFF;
            int cb = (b >>> shift) & 0xFF;
            out |= Math.round(ca + (cb - ca) * t) << shift;
        }
        return out;
    }

    /** ARGB pixels: white with the fill coverage as alpha (tint it when drawing). */
    int[] fillPixels() {
        int[] out = new int[w * h];
        for (int i = 0; i < out.length; i++) {
            out[i] = (Math.round(fill[i] * 255.0f) << 24) | 0xFFFFFF;
        }
        return out;
    }

    /** ARGB pixels of the outline with a diagonal gradient from {@code from} (top left) to {@code to} (bottom right). Wide bars fade mostly left to right. */
    int[] ringPixels(int from, int to) {
        int[] out = new int[w * h];
        for (int y = 0; y < h; y++) {
            for (int x = 0; x < w; x++) {
                int i = y * w + x;
                float t = (x + y + 1.0f) / (w + h);
                int color = lerpArgb(from, to, t);
                int alpha = Math.round(((color >>> 24) & 0xFF) * ring[i]);
                out[i] = (alpha << 24) | (color & 0xFFFFFF);
            }
        }
        return out;
    }
}
