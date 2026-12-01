package de.orange.client.hud;

import de.orange.client.OrangeKeystrokesConfig;
import net.minecraft.class_304;
import net.minecraft.class_310;
import net.minecraft.class_327;
import net.minecraft.class_332;

/** Draws the Keystrokes HUD: rounded glass keys, colors configurable in the Right Shift menu. */
public final class KeystrokesRenderer {
    private KeystrokesRenderer() {}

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
        int gap = Math.max(2, Math.round(boxW / 28.0f));
        int size = Math.max(10, Math.round((boxW - gap * 2) / 3.0f));
        int totalW = size * 3 + gap * 2;
        int radius = squareTheme() ? 0 : Math.round(OrangeKeystrokesConfig.radius * size / 28.0f);
        class_327 font = mc.field_1772;

        key(ctx, font, x0 + size + gap, y0, size, size, "W", mc.field_1690.field_1894, radius);
        key(ctx, font, x0, y0 + size + gap, size, size, "A", mc.field_1690.field_1913, radius);
        key(ctx, font, x0 + size + gap, y0 + size + gap, size, size, "S", mc.field_1690.field_1881, radius);
        key(ctx, font, x0 + (size + gap) * 2, y0 + size + gap, size, size, "D", mc.field_1690.field_1849, radius);
        int rowY = y0 + (size + gap) * 2;
        if (OrangeKeystrokesConfig.space) {
            key(ctx, font, x0, rowY, totalW, Math.max(10, size / 2), "", mc.field_1690.field_1903, radius);
            rowY += Math.max(10, size / 2) + gap;
        }
        if (OrangeKeystrokesConfig.mouse) {
            int w = (totalW - gap) / 2;
            key(ctx, font, x0, rowY, w, size, "LMB", mc.field_1690.field_1886, radius);
            key(ctx, font, x0 + w + gap, rowY, w, size, "RMB", mc.field_1690.field_1904, radius);
        }
    }

    private static void key(class_332 ctx, class_327 font, int x, int y, int w, int h, String label,
                            class_304 binding, int radius) {
        boolean down = binding.method_1434();
        int bg = down ? OrangeKeystrokesConfig.pressedArgb()
            : OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.keyColor, 0x8C101216);
        int border = OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.borderColor, 0x40FFFFFF);
        int text = OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.textColor, 0xFFFFFFFF) | 0xFF000000;
        rounded(ctx, x, y, w, h, radius, border);
        rounded(ctx, x + 1, y + 1, w - 2, h - 2, Math.max(0, radius - 1), bg);
        if (!label.isEmpty()) {
            net.minecraft.class_2561 styled = de.orange.client.OrangeText.ui(label);
            int tx = x + (w - font.method_27525(styled)) / 2;
            int ty = y + (h - 8) / 2;
            ctx.method_51439(font, styled, tx, ty, text, false);
        }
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
