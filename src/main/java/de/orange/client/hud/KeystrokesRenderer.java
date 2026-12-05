package de.orange.client.hud;

import de.orange.client.OrangeKeystrokesConfig;
import net.minecraft.class_304;
import net.minecraft.class_310;
import net.minecraft.class_327;
import net.minecraft.class_332;
import org.joml.Matrix3x2fStack;

/**
 * Draws the Keystrokes HUD: smooth, pixel-exact rounded keys with a thin gradient outline.
 * Colors and roundness are configurable in the Right Shift menu.
 *
 * <p>OneConfig calls {@link #render} with the matrix already moved to the HUD's position and scaled by its
 * scale, both in the game and in the HUD editor. The keys are therefore laid out from the origin, and each
 * key's texture is generated for the exact number of screen pixels it covers.
 */
public final class KeystrokesRenderer {
    private KeystrokesRenderer() {}

    private static final float RING = 0.036f;
    private static boolean texturesBroken;

    private static boolean squareTheme() {
        try {
            String theme = org.polyfrost.oneconfig.internal.ThemeConfig.activeTheme;
            return theme != null && theme.toLowerCase(java.util.Locale.ROOT).contains("minecraft");
        } catch (Throwable ignored) {
            return false;
        }
    }

    public static void render(class_332 ctx, KeystrokesLayout layout) {
        class_310 mc = class_310.method_1551();
        if (mc == null || mc.field_1690 == null || mc.method_22683() == null) return;

        float roundness = squareTheme() ? 0.0f : OrangeKeystrokesConfig.roundness / 100.0f;
        class_327 font = mc.field_1772;

        Matrix3x2fStack pose = ctx.method_51448();
        float hudScale = pose.m00();
        float guiScale = (float) mc.method_22683().method_4495();
        float originX = pose.m20() * guiScale;
        float originY = pose.m21() * guiScale;
        float pxPerUnit = hudScale * guiScale;

        boolean smooth = !texturesBroken && hudScale > 0.0f && guiScale > 0.0f;
        if (smooth) {
            try {
                RoundedKeyTextures.beginFrame();
            } catch (Throwable error) {
                fail(error);
                smooth = false;
            }
        }

        for (KeystrokesLayout.Key key : layout.keys) {
            boolean down = binding(mc, key.id).method_1434();
            boolean drawn = false;
            if (smooth) {
                // The exact screen pixels this key covers, so the texture maps 1:1 at any HUD or GUI scale.
                int x0 = Math.round(originX + key.x * pxPerUnit);
                int y0 = Math.round(originY + key.y * pxPerUnit);
                int pxW = Math.max(1, Math.round(originX + (key.x + key.w) * pxPerUnit) - x0);
                int pxH = Math.max(1, Math.round(originY + (key.y + key.h) * pxPerUnit) - y0);
                try {
                    pose.pushMatrix();
                    try {
                        // From here on one unit is one screen pixel.
                        pose.identity();
                        pose.scale(1.0f / guiScale, 1.0f / guiScale);
                        drawSmooth(ctx, x0, y0, pxW, pxH, layout.size * pxPerUnit, roundness, down);
                    } finally {
                        pose.popMatrix();
                    }
                    drawn = true;
                } catch (Throwable error) {
                    fail(error);
                    smooth = false;
                }
            }
            if (!drawn) {
                drawFallback(ctx, key.x, key.y, key, Math.round(roundness * layout.size), down);
            }
            String label = key.id.length() <= 3 ? key.id : "";
            if (!label.isEmpty()) {
                int text = OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.textColor, 0xFFFFFFFF) | 0xFF000000;
                net.minecraft.class_2561 styled = de.orange.client.OrangeText.ui(label);
                int tx = key.x + (key.w - font.method_27525(styled)) / 2;
                int ty = key.y + (key.h - 8) / 2;
                ctx.method_51439(font, styled, tx, ty, text, false);
            }
        }
    }

    private static void fail(Throwable error) {
        texturesBroken = true;
        System.err.println("[OrangeClient] Smooth keystrokes unavailable, using the simple renderer: " + error);
    }

    private static class_304 binding(class_310 mc, String id) {
        switch (id) {
            case "W": return mc.field_1690.field_1894;
            case "A": return mc.field_1690.field_1913;
            case "S": return mc.field_1690.field_1881;
            case "D": return mc.field_1690.field_1849;
            case "SPACE": return mc.field_1690.field_1903;
            case "LMB": return mc.field_1690.field_1886;
            default: return mc.field_1690.field_1904;
        }
    }

    /** Draws one key at screen pixel (x, y) with a size of pxW x pxH pixels; the caller sets up pixel units. */
    private static void drawSmooth(class_332 ctx, int x, int y, int pxW, int pxH, float keyEdgePx,
                                   float roundness, boolean down) {
        float radius = roundness * keyEdgePx;
        float ring = Math.max(1.5f, RING * keyEdgePx);
        int from = OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.borderStart, 0xE03D9CCF);
        int to = OrangeKeystrokesConfig.borderGradient
            ? OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.borderEnd, 0xE6EDF3F5) : from;
        RoundedKeyTextures.Shape shape = RoundedKeyTextures.get(pxW, pxH, radius, ring, from, to);
        int fill = down ? OrangeKeystrokesConfig.pressedArgb()
            : OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.keyColor, 0x8C101216);
        ctx.method_25293(net.minecraft.class_10799.field_56883, shape.fill, x, y, 0.0f, 0.0f,
            pxW, pxH, pxW, pxH, pxW, pxH, fill);
        if (OrangeKeystrokesConfig.borderEnabled) {
            ctx.method_25293(net.minecraft.class_10799.field_56883, shape.ring, x, y, 0.0f, 0.0f,
                pxW, pxH, pxW, pxH, pxW, pxH, 0xFFFFFFFF);
        }
    }

    /** Simple version in HUD units, used only if the textures cannot be created. */
    private static void drawFallback(class_332 ctx, int x, int y, KeystrokesLayout.Key key, int radius, boolean down) {
        int bg = down ? OrangeKeystrokesConfig.pressedArgb()
            : OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.keyColor, 0x8C101216);
        if (!OrangeKeystrokesConfig.borderEnabled) {
            rounded(ctx, x, y, key.w, key.h, radius, bg);
            return;
        }
        int border = OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.borderStart, 0xE03D9CCF);
        rounded(ctx, x, y, key.w, key.h, radius, border);
        rounded(ctx, x + 1, y + 1, key.w - 2, key.h - 2, Math.max(0, radius - 1), bg);
    }

    /** Filled rounded rectangle: one horizontal span per row, corners follow a circle. */
    private static void rounded(class_332 ctx, int x, int y, int w, int h, int r, int color) {
        if (w <= 0 || h <= 0) return;
        r = Math.min(r, Math.min(w, h) / 2);
        if (r <= 0) {
            ctx.method_25294(x, y, x + w, y + h, color);
            return;
        }
        for (int row = 0; row < h; row++) {
            int dy = row < r ? r - row : (row >= h - r ? row - (h - r - 1) : 0);
            int inset = 0;
            if (dy > 0) {
                double fy = dy - 0.5;
                inset = r - (int) Math.floor(Math.sqrt(Math.max(0.0, (double) r * r - fy * fy)) + 0.5);
            }
            ctx.method_25294(x + inset, y + row, x + w - inset, y + row + 1, color);
        }
    }
}
