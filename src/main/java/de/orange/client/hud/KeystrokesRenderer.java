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

    public static void render(class_332 ctx, Object tickCounter) {
        if (!OrangeKeystrokesConfig.enabled) return;
        class_310 mc = class_310.method_1551();
        if (mc.field_1724 == null || mc.field_1755 != null || mc.field_1690.field_1842) return;

        int size = (int) OrangeKeystrokesConfig.size;
        int gap = Math.max(2, size / 8);
        int sw = mc.method_22683().method_4486();
        int sh = mc.method_22683().method_4502();
        int totalW = size * 3 + gap * 2;
        int x0 = Math.round((sw - totalW) * OrangeKeystrokesConfig.x / 100.0f);
        int y0 = Math.round((sh - size * 4) * OrangeKeystrokesConfig.y / 100.0f);
        int radius = squareTheme() ? 0 : (int) OrangeKeystrokesConfig.radius;
        class_327 font = mc.field_1772;

        key(ctx, font, x0 + size + gap, y0, size, size, "W", mc.field_1690.field_1894, radius);
        key(ctx, font, x0, y0 + size + gap, size, size, "A", mc.field_1690.field_1913, radius);
        key(ctx, font, x0 + size + gap, y0 + size + gap, size, size, "S", mc.field_1690.field_1881, radius);
        key(ctx, font, x0 + (size + gap) * 2, y0 + size + gap, size, size, "D", mc.field_1690.field_1849, radius);
        int rowY = y0 + (size + gap) * 2;
        if (OrangeKeystrokesConfig.mouse) {
            int w = (totalW - gap) / 2;
            key(ctx, font, x0, rowY, w, size, "LMB", mc.field_1690.field_1886, radius);
            key(ctx, font, x0 + w + gap, rowY, w, size, "RMB", mc.field_1690.field_1904, radius);
            rowY += size + gap;
        }
        if (OrangeKeystrokesConfig.space) {
            key(ctx, font, x0, rowY, totalW, Math.max(12, size / 2), "", mc.field_1690.field_1903, radius);
        }
    }

    private static void key(class_332 ctx, class_327 font, int x, int y, int w, int h, String label,
                            class_304 binding, int radius) {
        boolean down = binding.method_1434();
        int bg = down ? OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.pressedColor, 0xE6FF7A00)
            : OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.keyColor, 0x8C101216);
        int border = OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.borderColor, 0x40FFFFFF);
        int text = OrangeKeystrokesConfig.argb(OrangeKeystrokesConfig.textColor, 0xFFFFFFFF) | 0xFF000000;
        rounded(ctx, x, y, w, h, radius, border);
        rounded(ctx, x + 1, y + 1, w - 2, h - 2, Math.max(0, radius - 1), bg);
        if (!label.isEmpty()) {
            int tx = x + (w - font.method_1727(label)) / 2;
            int ty = y + (h - 8) / 2;
            ctx.method_25303(font, label, tx, ty, text);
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
