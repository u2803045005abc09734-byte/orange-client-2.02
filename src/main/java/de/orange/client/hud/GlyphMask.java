package de.orange.client.hud;

import java.util.ArrayList;
import java.util.List;

/**
 * Round, evenly thick ("monoline") letters for the Keystrokes keys, rasterized with a signed distance to the letter's
 * center line. Because the letters are drawn here and not taken from a font, they scale smoothly with the key and can
 * be centered exactly: the word is placed so that the middle of its bounding box is the middle of the texture.
 *
 * <p>Pure Java (no Minecraft classes) so the shapes can be tested outside the game.
 */
final class GlyphMask {
    /** Space between two letters of a word, in cap heights, measured between the letters' center lines. */
    private static final double LETTER_GAP = 0.30;
    private static final double ARC_STEP = Math.toRadians(7.5);

    final int w;
    final int h;
    /** Coverage 0..1 of the letters. */
    final float[] coverage;

    private GlyphMask(int w, int h, float[] coverage) {
        this.w = w;
        this.h = h;
        this.coverage = coverage;
    }

    /** Letters that have a shape here (everything else is left out of a word). */
    static boolean supports(char c) {
        return glyph(c) != null;
    }

    /**
     * Rasterizes {@code text} centered in a texture that is centered in a key of {@code keyW} x {@code keyH} pixels.
     * The texture size is chosen so that its center falls exactly on the key's center (same parity as the key).
     *
     * @param capPx    height of the letters (center line of the top stroke to center line of the bottom stroke)
     * @param strokePx thickness of the strokes
     */
    static GlyphMask word(String text, float capPx, float strokePx, int keyW, int keyH) {
        List<Glyph> glyphs = new ArrayList<>();
        for (char c : text.toCharArray()) {
            Glyph g = glyph(Character.toUpperCase(c));
            if (g != null) glyphs.add(g);
        }
        double wordW = 0.0;
        for (Glyph g : glyphs) wordW += g.width;
        if (glyphs.size() > 1) wordW += LETTER_GAP * (glyphs.size() - 1);

        double radius = strokePx / 2.0;
        int tw = (int) Math.ceil(wordW * capPx + strokePx) + 2;
        int th = (int) Math.ceil(capPx + strokePx) + 2;
        if (((keyW - tw) & 1) != 0) tw++;
        if (((keyH - th) & 1) != 0) th++;

        // Line segments of all letters in texture pixels; the box of the center lines sits in the texture's middle.
        double originX = tw / 2.0 - wordW * capPx / 2.0;
        double originY = th / 2.0 - capPx / 2.0;
        List<double[]> segments = new ArrayList<>();
        double cursor = 0.0;
        for (Glyph g : glyphs) {
            for (double[][] path : g.paths) {
                for (int i = 0; i + 1 < path.length; i++) {
                    segments.add(new double[] {
                        originX + (cursor + path[i][0]) * capPx, originY + path[i][1] * capPx,
                        originX + (cursor + path[i + 1][0]) * capPx, originY + path[i + 1][1] * capPx
                    });
                }
            }
            cursor += g.width + LETTER_GAP;
        }

        float[] cov = new float[tw * th];
        for (int y = 0; y < th; y++) {
            for (int x = 0; x < tw; x++) {
                double px = x + 0.5;
                double py = y + 0.5;
                double best = Double.MAX_VALUE;
                for (double[] s : segments) {
                    best = Math.min(best, distance(px, py, s[0], s[1], s[2], s[3]));
                }
                cov[y * tw + x] = (float) Math.max(0.0, Math.min(1.0, 0.5 - (best - radius)));
            }
        }
        return new GlyphMask(tw, th, cov);
    }

    /** ARGB pixels: white with the coverage as alpha (tint it when drawing). */
    int[] pixels() {
        int[] out = new int[coverage.length];
        for (int i = 0; i < out.length; i++) {
            out[i] = (Math.round(coverage[i] * 255.0f) << 24) | 0xFFFFFF;
        }
        return out;
    }

    private static double distance(double px, double py, double x1, double y1, double x2, double y2) {
        double dx = x2 - x1;
        double dy = y2 - y1;
        double len2 = dx * dx + dy * dy;
        double t = len2 == 0.0 ? 0.0 : Math.max(0.0, Math.min(1.0, ((px - x1) * dx + (py - y1) * dy) / len2));
        return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
    }

    // --- letter shapes -------------------------------------------------------------------------------------------
    // Coordinates are in cap heights: x runs from 0 to the letter's width, y from 0 (top) to 1 (baseline).

    private static final class Glyph {
        final double width;
        final List<double[][]> paths = new ArrayList<>();

        Glyph(double width) {
            this.width = width;
        }

        Glyph path(Path p) {
            paths.add(p.points());
            return this;
        }
    }

    private static final class Path {
        private final List<double[]> pts = new ArrayList<>();

        Path to(double x, double y) {
            pts.add(new double[] {x, y});
            return this;
        }

        /** Ellipse arc; angles in degrees, 0 = right, 90 = up. */
        Path arc(double cx, double cy, double rx, double ry, double from, double to) {
            int steps = Math.max(2, (int) Math.ceil(Math.abs(Math.toRadians(to - from)) / ARC_STEP));
            for (int i = 0; i <= steps; i++) {
                double a = Math.toRadians(from + (to - from) * i / steps);
                pts.add(new double[] {cx + rx * Math.cos(a), cy - ry * Math.sin(a)});
            }
            return this;
        }

        double[][] points() {
            return pts.toArray(new double[0][]);
        }
    }

    private static Glyph glyph(char c) {
        switch (c) {
            case 'W':
                return new Glyph(1.22).path(new Path().to(0, 0).to(0.24, 1).to(0.61, 0.34).to(0.98, 1).to(1.22, 0));
            case 'A':
                return new Glyph(0.92)
                    .path(new Path().to(0, 1).to(0.46, 0).to(0.92, 1))
                    .path(new Path().to(0.17, 0.68).to(0.75, 0.68));
            case 'S':
                return new Glyph(0.64).path(
                    new Path().arc(0.32, 0.25, 0.32, 0.25, 20, 270).arc(0.32, 0.75, 0.32, 0.25, 90, -160));
            case 'D':
                return new Glyph(0.70).path(
                    new Path().to(0, 0).to(0.30, 0).arc(0.30, 0.5, 0.40, 0.5, 90, -90).to(0, 1).to(0, 0));
            case 'L':
                return new Glyph(0.62).path(new Path().to(0, 0).to(0, 1).to(0.62, 1));
            case 'M':
                return new Glyph(0.95).path(new Path().to(0, 1).to(0, 0).to(0.475, 0.62).to(0.95, 0).to(0.95, 1));
            case 'B':
                return new Glyph(0.66)
                    .path(new Path().to(0, 1).to(0, 0).to(0.30, 0).arc(0.30, 0.25, 0.30, 0.25, 90, -90).to(0, 0.5))
                    .path(new Path().to(0, 0.5).to(0.34, 0.5).arc(0.34, 0.75, 0.32, 0.25, 90, -90).to(0, 1));
            case 'R':
                return new Glyph(0.64)
                    .path(new Path().to(0, 1).to(0, 0).to(0.30, 0).arc(0.30, 0.26, 0.32, 0.26, 90, -90).to(0, 0.52))
                    .path(new Path().to(0.28, 0.52).to(0.64, 1));
            default:
                return null;
        }
    }
}
