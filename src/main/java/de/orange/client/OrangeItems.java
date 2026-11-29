package de.orange.client;

import java.util.WeakHashMap;
import net.minecraft.class_1657;
import net.minecraft.class_1799;
import net.minecraft.class_7922;
import net.minecraft.class_7923;

/** Item helpers shared by the Item Model and Shield Status mixins. */
@SuppressWarnings({"rawtypes", "unchecked"})
public final class OrangeItems {
    private OrangeItems() {}

    /** Item id of a dropped-item render state, recorded when the state is updated. */
    public static final WeakHashMap<Object, String> GROUND_IDS = new WeakHashMap<>();

    public static String id(class_1799 stack) {
        try {
            return ((class_7922) class_7923.field_41178).method_10221(stack.method_7909()).toString();
        } catch (Throwable error) {
            return null;
        }
    }

    public static boolean isShield(class_1799 stack) {
        return stack != null && "item.minecraft.shield".equals(stack.method_7909().method_7876());
    }

    /** True while the player is holding a shield up (works for remote players too). */
    public static boolean isBlocking(class_1657 player) {
        if (player.method_6039()) return true;
        return player.method_6115() && isShield(player.method_6030());
    }

    private static final java.util.ArrayDeque<Float> APPLIED = new java.util.ArrayDeque<>();

    /** Scales the matrix for a ground item; nested calls (one render calling another) scale only once. */
    public static void groundBegin(net.minecraft.class_4587 matrices, Object state) {
        float scale = 1.0f;
        if (APPLIED.isEmpty()) {
            scale = OrangeItemModelConfig.groundScale(GROUND_IDS.get(state));
            if (scale != 1.0f) matrices.method_22905(scale, scale, scale);
        }
        APPLIED.push(scale);
    }

    public static void groundEnd(net.minecraft.class_4587 matrices) {
        if (APPLIED.isEmpty()) return;
        float scale = APPLIED.pop();
        if (scale != 1.0f) matrices.method_22905(1.0f / scale, 1.0f / scale, 1.0f / scale);
    }
}
