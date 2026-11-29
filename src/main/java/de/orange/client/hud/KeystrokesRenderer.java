package de.orange.client.hud;

import de.orange.client.OrangeKeystrokesConfig;
import net.minecraft.class_304;
import net.minecraft.class_310;
import net.minecraft.class_327;
import net.minecraft.class_332;

/** Draws the Keystrokes HUD: translucent glass keys with an orange accent when pressed. */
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
        boolean square = squareTheme();
        class_327 font = mc.field_1772;

        key(ctx, font, x0 + size + gap, y0, size, size, "W", mc.field_1690.field_1894, square);
        key(ctx, font, x0, y0 + size + gap, size, size, "A", mc.field_1690.field_1913, square);
        key(ctx, font, x0 + size + gap, y0 + size + gap, size, size, "S", mc.field_1690.field_1881, square);
        key(ctx, font, x0 + (size + gap) * 2, y0 + size + gap, size, size, "D", mc.field_1690.field_1849, square);
        int rowY = y0 + (size + gap) * 2;
        if (OrangeKeystrokesConfig.mouse) {
            int w = (totalW - gap) / 2;
            key(ctx, font, x0, rowY, w, size, "LMB", mc.field_1690.field_1886, square);
            key(ctx, font, x0 + w + gap, rowY, w, size, "RMB", mc.field_1690.field_1904, square);
            rowY += size + gap;
        }
        if (OrangeKeystrokesConfig.space) {
            key(ctx, font, x0, rowY, totalW, Math.max(10, size / 2), "", mc.field_1690.field_1903, square);
        }
    }

    private static void key(class_332 ctx, class_327 font, int x, int y, int w, int h, String label,
                            class_304 binding, boolean square) {
        boolean down = binding.method_1434();
        int alpha = Math.round(255 * OrangeKeystrokesConfig.opacity / 100.0f);
        int bg = down ? 0xE6FF7A00 : (alpha << 24);
        int border = down ? 0xFFFFA040 : 0x40FFFFFF;
        box(ctx, x, y, w, h, border, square);
        box(ctx, x + 1, y + 1, w - 2, h - 2, bg, square);
        if (!label.isEmpty()) {
            int tx = x + (w - font.method_1727(label)) / 2;
            int ty = y + (h - 8) / 2;
            ctx.method_25303(font, label, tx, ty, down ? 0xFF1A1A1A : 0xFFFFFFFF);
        }
    }

    /** Filled box; rounded corners (2px) unless the OneConfig "Minecraft" theme is active. */
    private static void box(class_332 ctx, int x, int y, int w, int h, int color, boolean square) {
        if (w <= 0 || h <= 0) return;
        if (square || w < 8 || h < 8) {
            ctx.method_25294(x, y, x + w, y + h, color);
            return;
        }
        ctx.method_25294(x + 2, y, x + w - 2, y + 1, color);
        ctx.method_25294(x + 1, y + 1, x + w - 1, y + 2, color);
        ctx.method_25294(x, y + 2, x + w, y + h - 2, color);
        ctx.method_25294(x + 1, y + h - 2, x + w - 1, y + h - 1, color);
        ctx.method_25294(x + 2, y + h - 1, x + w - 2, y + h, color);
    }
}
