package de.orange.client.gui;

import de.orange.client.OrangeItemSizeConfig;
import de.orange.client.OrangeText;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import net.minecraft.class_11905;
import net.minecraft.class_11908;
import net.minecraft.class_1074;
import net.minecraft.class_1792;
import net.minecraft.class_1799;
import net.minecraft.class_2561;
import net.minecraft.class_310;
import net.minecraft.class_327;
import net.minecraft.class_332;
import net.minecraft.class_437;
import net.minecraft.class_7922;
import net.minecraft.class_7923;
import org.lwjgl.glfw.GLFW;

/** ItemSize: search for any item and set its size in the hand (1st person) and on the ground. */
@SuppressWarnings({"rawtypes", "unchecked"})
public final class ItemSizeScreen extends class_437 {
    private static final int ORANGE = 0xFFFF7A00;
    private static final int ROW_H = 22;
    private static final int OPEN_H = 66;

    private static final class Entry {
        final String id;
        final String name;
        final String search;
        final class_1799 stack;

        Entry(String id, String name, class_1799 stack) {
            this.id = id;
            this.name = name;
            this.search = (name + " " + id).toLowerCase(Locale.ROOT);
            this.stack = stack;
        }
    }

    private static List<Entry> all;

    private final List<Entry> shown = new ArrayList<>();
    private String query = "";
    private String expanded = null;
    private float scroll = 0.0f;
    private boolean wasDown = false;
    private int dragging = -1;
    private int dragX0;
    private int dragW;
    private String dragId;

    public ItemSizeScreen() {
        super(class_2561.method_43470("ItemSize"));
        if (all == null) {
            all = new ArrayList<>();
            for (Object object : (Iterable) class_7923.field_41178) {
                class_1792 item = (class_1792) object;
                String id = ((class_7922) class_7923.field_41178).method_10221(item).toString();
                if (id.equals("minecraft:air")) continue;
                all.add(new Entry(id, class_1074.method_4662(item.method_7876()), new class_1799(item)));
            }
            all.sort((a, b) -> a.name.compareToIgnoreCase(b.name));
        }
        refilter();
    }

    private void refilter() {
        shown.clear();
        String q = query.toLowerCase(Locale.ROOT).trim();
        for (Entry entry : all) {
            if (q.isEmpty() || entry.search.contains(q)) shown.add(entry);
        }
        scroll = 0.0f;
    }

    // ---- layout helpers -------------------------------------------------------------------

    private int panelW() { return Math.min(380, this.field_22789 - 24); }
    private int panelH() { return Math.min(320, this.field_22790 - 24); }
    private int px() { return (this.field_22789 - panelW()) / 2; }
    private int py() { return (this.field_22790 - panelH()) / 2; }
    private int listTop() { return py() + 58; }
    private int listBottom() { return py() + panelH() - 10; }

    private int contentHeight() {
        int h = shown.size() * ROW_H;
        if (expanded != null) {
            for (Entry entry : shown) {
                if (entry.id.equals(expanded)) { h += OPEN_H; break; }
            }
        }
        return h;
    }

    private void clampScroll() {
        float max = Math.max(0, contentHeight() - (listBottom() - listTop()));
        scroll = Math.max(0.0f, Math.min(max, scroll));
    }

    // ---- input ----------------------------------------------------------------------------

    @Override
    public boolean method_25401(double mouseX, double mouseY, double horizontal, double vertical) {
        scroll -= (float) vertical * 26.0f;
        clampScroll();
        return true;
    }

    @Override
    public boolean method_25400(class_11905 input) {
        if (input.method_74227()) {
            query += input.method_74226();
            refilter();
            return true;
        }
        return super.method_25400(input);
    }

    @Override
    public boolean method_25404(class_11908 input) {
        if (input.method_74228() == GLFW.GLFW_KEY_BACKSPACE) {
            if (!query.isEmpty()) {
                query = query.substring(0, query.length() - 1);
                refilter();
            }
            return true;
        }
        return super.method_25404(input);
    }

    @Override
    public void method_25432() {
        OrangeItemSizeConfig.INSTANCE.save();
    }

    private void press(int mx, int my) {
        int px = px();
        int py = py();
        int pw = panelW();
        // "Reset all"
        if (my >= py + 12 && my <= py + 28 && mx >= px + pw - 80 && mx <= px + pw - 12) {
            OrangeItemSizeConfig.clearAll();
            return;
        }
        if (my < listTop() || my > listBottom() || mx < px + 8 || mx > px + pw - 8) return;
        int y = listTop() - Math.round(scroll);
        for (Entry entry : shown) {
            boolean open = entry.id.equals(expanded);
            if (my >= y && my < y + ROW_H) {
                expanded = open ? null : entry.id;
                clampScroll();
                return;
            }
            if (open) {
                int by = y + ROW_H;
                int colW = (pw - 48) / 2;
                for (int col = 0; col < 2; col++) {
                    int sx = px + 16 + col * (colW + 16) + 4;
                    int trackY = by + 30;
                    if (my >= trackY - 6 && my <= trackY + 10 && mx >= sx && mx <= sx + colW - 44) {
                        dragging = col;
                        dragX0 = sx;
                        dragW = colW - 44;
                        dragId = entry.id;
                        applyDrag(mx);
                        return;
                    }
                }
                if (my >= by + 48 && my <= by + 62 && mx >= px + 16 && mx <= px + 80) {
                    OrangeItemSizeConfig.setSizes(entry.id, 1.0f, 1.0f);
                    return;
                }
                y += OPEN_H;
            }
            y += ROW_H;
        }
    }

    private static float rangeMax(int col) { return col == 0 ? 2.5f : 4.0f; }

    private void applyDrag(int mx) {
        if (dragging < 0 || dragId == null) return;
        float t = Math.max(0.0f, Math.min(1.0f, (mx - dragX0) / (float) dragW));
        float min = 0.2f;
        float value = min + t * (rangeMax(dragging) - min);
        value = Math.round(value * 20.0f) / 20.0f;
        float[] cur = OrangeItemSizeConfig.sizesOf(dragId);
        if (dragging == 0) cur[0] = value; else cur[1] = value;
        OrangeItemSizeConfig.setSizes(dragId, cur[0], cur[1]);
    }

    // ---- drawing --------------------------------------------------------------------------

    private void text(class_332 ctx, String text, int x, int y, int color) {
        ctx.method_51439(this.field_22793, OrangeText.ui(text), x, y, color, false);
    }

    @Override
    public void method_25394(class_332 ctx, int mouseX, int mouseY, float delta) {
        class_310 mc = class_310.method_1551();
        boolean down = GLFW.glfwGetMouseButton(mc.method_22683().method_4490(), GLFW.GLFW_MOUSE_BUTTON_LEFT) == GLFW.GLFW_PRESS;
        if (down && !wasDown) press(mouseX, mouseY);
        if (down && dragging >= 0) applyDrag(mouseX);
        if (!down) dragging = -1;
        wasDown = down;

        class_327 font = this.field_22793;
        int px = px();
        int py = py();
        int pw = panelW();
        int ph = panelH();

        ctx.method_25294(0, 0, this.field_22789, this.field_22790, 0x99000000);
        ctx.method_25294(px, py, px + pw, py + ph, 0xE6121418);
        ctx.method_25294(px, py, px + pw, py + 1, 0x40FFFFFF);
        ctx.method_25294(px, py + ph - 1, px + pw, py + ph, 0x40FFFFFF);
        ctx.method_25294(px, py, px + 1, py + ph, 0x40FFFFFF);
        ctx.method_25294(px + pw - 1, py, px + pw, py + ph, 0x40FFFFFF);

        text(ctx, "ITEM SIZE", px + 12, py + 12, ORANGE);
        text(ctx, "RESET ALL", px + pw - 78, py + 12, 0xFFB0B4BA);
        text(ctx, "Change how big items look in your hand and on the ground.", px + 12, py + 26, 0xFF7A7F87);

        // search box
        ctx.method_25294(px + 10, py + 38, px + pw - 10, py + 54, 0xFF0C0E11);
        ctx.method_25294(px + 10, py + 53, px + pw - 10, py + 54, ORANGE);
        String shownQuery = query.isEmpty() ? "Search items..." : query + ((System.currentTimeMillis() / 500) % 2 == 0 ? "_" : "");
        text(ctx, shownQuery, px + 16, py + 42, query.isEmpty() ? 0xFF6B7078 : 0xFFFFFFFF);

        clampScroll();
        ctx.method_44379(px + 8, listTop(), px + pw - 8, listBottom());
        int y = listTop() - Math.round(scroll);
        for (Entry entry : shown) {
            boolean open = entry.id.equals(expanded);
            int rowBottom = y + ROW_H + (open ? OPEN_H : 0);
            if (rowBottom >= listTop() && y <= listBottom()) {
                boolean hover = mouseY >= y && mouseY < y + ROW_H && mouseX >= px + 8 && mouseX <= px + pw - 8
                    && mouseY >= listTop() && mouseY <= listBottom();
                ctx.method_25294(px + 8, y + 1, px + pw - 8, y + ROW_H - 1, hover ? 0x40FFFFFF : 0x1AFFFFFF);
                ctx.method_51427(entry.stack, px + 14, y + 3);
                text(ctx, entry.name, px + 36, y + 7, 0xFFFFFFFF);
                if (OrangeItemSizeConfig.isCustom(entry.id)) {
                    ctx.method_25294(px + pw - 34, y + 9, px + pw - 29, y + 14, ORANGE);
                }
                text(ctx, open ? "v" : ">", px + pw - 22, y + 7, 0xFFB0B4BA);
                if (open) drawSettings(ctx, entry, px, y + ROW_H, pw);
            }
            y = rowBottom;
        }
        ctx.method_44380();

        if (contentHeight() > listBottom() - listTop()) {
            float max = contentHeight() - (listBottom() - listTop());
            int trackH = listBottom() - listTop();
            int barH = Math.max(18, Math.round(trackH * (trackH / (float) contentHeight())));
            int barY = listTop() + Math.round((trackH - barH) * (scroll / max));
            ctx.method_25294(px + pw - 6, barY, px + pw - 4, barY + barH, 0x80FF7A00);
        }
    }

    private void drawSettings(class_332 ctx, Entry entry, int px, int by, int pw) {
        float[] sizes = OrangeItemSizeConfig.sizesOf(entry.id);
        int colW = (pw - 48) / 2;
        ctx.method_25294(px + 12, by, px + 13, by + OPEN_H - 6, 0x66FF7A00);
        text(ctx, "MODEL PREVIEW", px + 20, by + 2, 0xFFB0B4BA);
        String[] labels = {"1ST PERSON", "GROUND"};
        for (int col = 0; col < 2; col++) {
            int sx = px + 16 + col * (colW + 16) + 4;
            int trackW = colW - 44;
            int trackY = by + 30;
            text(ctx, labels[col], sx, by + 14, 0xFFFFFFFF);
            float value = sizes[col];
            float t = (value - 0.2f) / (rangeMax(col) - 0.2f);
            t = Math.max(0.0f, Math.min(1.0f, t));
            ctx.method_25294(sx, trackY, sx + trackW, trackY + 3, 0xFF2A2E34);
            ctx.method_25294(sx, trackY, sx + Math.round(trackW * t), trackY + 3, ORANGE);
            int kx = sx + Math.round(trackW * t);
            ctx.method_25294(kx - 2, trackY - 4, kx + 3, trackY + 7, 0xFFFFFFFF);
            text(ctx, String.format(Locale.ROOT, "%.2f", value), sx + trackW + 8, trackY - 4, 0xFFFFFFFF);
        }
        text(ctx, "RESET", px + 20, by + 50, 0xFF9AA0A8);
    }

    @Override
    public boolean method_25421() {
        return true;
    }
}
