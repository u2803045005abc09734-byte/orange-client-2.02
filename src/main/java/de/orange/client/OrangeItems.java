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

    /** Scale and pivot height of every ground-item render call that is currently running (calls can be nested). */
    private static final java.util.ArrayDeque<double[]> APPLIED = new java.util.ArrayDeque<>();

    /**
     * Scales the matrix for an item lying on the ground. The item grows around the underside of its model, so a
     * bigger item stays on the floor instead of sinking into it. Nested calls (one render method calling another)
     * scale only once. Items that did not come from a dropped-item entity (for example the one shown in a vault)
     * are left alone.
     *
     * @param box the model's bounding box if the caller has it, otherwise it is read from the state
     */
    public static void groundBegin(net.minecraft.class_4587 matrices, net.minecraft.class_10428 state,
                                   net.minecraft.class_238 box) {
        double scale = 1.0;
        double bottom = 0.0;
        if (APPLIED.isEmpty() && GROUND_IDS.containsKey(state)) {
            scale = OrangeItemSizeConfig.groundScale(GROUND_IDS.get(state));
            if (scale != 1.0) {
                bottom = bottomOf(state, box);
                matrices.method_46416(0.0f, (float) bottom, 0.0f);
                matrices.method_22905((float) scale, (float) scale, (float) scale);
                matrices.method_46416(0.0f, (float) -bottom, 0.0f);
            }
        }
        APPLIED.push(new double[] {scale, bottom});
    }

    public static void groundEnd(net.minecraft.class_4587 matrices) {
        if (APPLIED.isEmpty()) return;
        double[] applied = APPLIED.pop();
        if (applied[0] != 1.0) {
            float inverse = (float) (1.0 / applied[0]);
            matrices.method_46416(0.0f, (float) applied[1], 0.0f);
            matrices.method_22905(inverse, inverse, inverse);
            matrices.method_46416(0.0f, (float) -applied[1], 0.0f);
        }
    }

    /** Lowest point of the item model (a negative number for models that are centered on the origin). */
    private static double bottomOf(net.minecraft.class_10428 state, net.minecraft.class_238 box) {
        try {
            if (box == null) box = state.field_55310.method_72173();
            return box == null ? 0.0 : box.field_1322;
        } catch (Throwable error) {
            return 0.0;
        }
    }
}
