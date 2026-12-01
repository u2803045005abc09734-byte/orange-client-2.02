package de.orange.client.hud;

import de.orange.client.OrangeKeystrokesConfig;
import net.minecraft.class_304;
import net.minecraft.class_310;
import net.minecraft.class_327;
import net.minecraft.class_332;

/**
 * Draws the Keystrokes HUD: smooth, pixel-exact rounded keys with a thin gradient outline.
 * Colors and roundness are configurable in the Right Shift menu.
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

    public static void render(class_332 ctx, de.orange.client.hud.OrangeKeystrokesHud hud) {
        if (!OrangeKeystrokesConfig.enabled || hud == null) return;
        class_310 mc = class_310.method_1551();
        if (mc.field_1724 == null || mc.field_1755 != null || mc.field_1690.field_1842) return;

        float boxW = hud.getScaledWidth();
        float hx = hud.getX();
        float hy = hud.getY();
        float guiScale = (float) mc.method_22683().method_4495();
        int screenW = mc.method_22683().method_4486();
        int screenH = mc.method_22683().method_4502();
        // OneConfig reports HUD geometry in screen pixels or GUI units; pick the one that fits on screen.
        if (hx + boxW > screenW + 2 || hy > screenH + 2) {
            hx /= guiScale;
            hy /= guiScale;
            boxW /= guiScale;
        }
        if (!(boxW > 20.0f)) boxW = 84.0f;
        if (!(hx >= 0.0f) || hx > screenW - 20) hx = 6.0f;
        if (!(hy >= 0.0f) || hy > screenH - 20) hy = screenH * 0.4f;
        int x0 = Math.round(hx);
        int y0 = Math.round(hy);

        KeystrokesLayout layout = new KeystrokesLayout(boxW, OrangeKeystrokesConfig.space, OrangeKeystrokesConfig.mouse);
        float roundness = squareTheme() ? 0.0f : OrangeKeystrokesConfig.roundness / 100.0f;
        class_327 font = mc.field_1772;
        int scale = Math.max(1, Math.round(guiScale));

        boolean smooth = !texturesBroken;
        if (smooth) {
            try {
                RoundedKeyTextures.beginFrame();
            } catch (Throwable error) {
                fail(error);
                smooth = false;
            }
        }

        for (KeystrokesLayout.Key key : layout.keys) {
            class_304 binding = binding(mc, key.id);
            boolean down = binding.method_1434();
            String label = key.id.length() <= 3 ? key.id : "";
            int x = x0 + key.x;
            int y = y0 + key.y;
            boolean drawn = false;
            if (smooth) {
                try {
                    drawSmooth(ctx, x, y, key, layout.size, scale, roundness, down);
                    drawn = true;
                } catch (Throwable error) {
                    fail(error);
                    smooth = false;
                }
            }
            if (!drawn) {
                drawFallback(ctx, x, y, key, Math.round(roundness * layout.size), down);
            }
            if (!label.isEmpty()) {
                int text = OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.textColor, 0xFFFFFFFF) | 0xFF000000;
                net.minecraft.class_2561 styled = de.orange.client.OrangeText.ui(label);
                int tx = x + (key.w - font.method_27525(styled)) / 2;
                int ty = y + (key.h - 8) / 2;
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

    private static void drawSmooth(class_332 ctx, int x, int y, KeystrokesLayout.Key key, int size, int scale,
                                   float roundness, boolean down) {
        int pxW = key.w * scale;
        int pxH = key.h * scale;
        float radius = roundness * size * scale;
        float ring = Math.max(1.5f, RING * size * scale);
        int from = OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.borderStart, 0xE03D9CCF);
        int to = OrangeKeystrokesConfig.borderGradient
            ? OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.borderEnd, 0xE6EDF3F5) : from;
        RoundedKeyTextures.Shape shape = RoundedKeyTextures.get(pxW, pxH, radius, ring, from, to);
        int fill = down ? OrangeKeystrokesConfig.pressedArgb()
            : OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.keyColor, 0x8C101216);
        // The textures hold the exact pixels, so the whole texture maps 1:1 onto key.w x key.h GUI units.
        ctx.method_25293(net.minecraft.class_10799.field_56883, shape.fill, x, y, 0.0f, 0.0f,
            key.w, key.h, pxW, pxH, pxW, pxH, fill);
        if (OrangeKeystrokesConfig.borderEnabled) {
            ctx.method_25293(net.minecraft.class_10799.field_56883, shape.ring, x, y, 0.0f, 0.0f,
                key.w, key.h, pxW, pxH, pxW, pxH, 0xFFFFFFFF);
        }
    }

    /** Simple GUI-pixel version, used only if the textures cannot be created. */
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
