package de.orange.client.mixin;

import de.orange.client.OrangeItemModelConfig;
import de.orange.client.OrangeItemSizeConfig;
import de.orange.client.OrangeItems;
import net.minecraft.class_11659;
import net.minecraft.class_1268;
import net.minecraft.class_1799;
import net.minecraft.class_4587;
import net.minecraft.class_742;
import net.minecraft.class_759;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Item Model: shield height and per-item size for items held in first person. */
@Mixin(class_759.class)
public abstract class HeldItemRendererMixin {
    // Approximate position of the held item in view space; scaling happens around it.
    private static final float PX = 0.45f;
    private static final float PY = -0.3f;
    private static final float PZ = -0.75f;

    private static float orange$offset(class_742 player, class_1799 stack) {
        if (!OrangeItems.isShield(stack)) return 0.0f;
        return OrangeItemModelConfig.shieldOffset(OrangeItems.isBlocking(player));
    }

    private static float orange$scale(class_1799 stack) {
        if (stack == null || stack.method_7960()) return 1.0f;
        return OrangeItemSizeConfig.handScale(OrangeItems.id(stack));
    }

    @Inject(method = "method_3228", at = @At("HEAD"))
    private void orange$itemModelStart(class_742 player, float tickDelta, float pitch, class_1268 hand, float swing,
                                       class_1799 stack, float equip, class_4587 matrices, class_11659 queue, int light,
                                       CallbackInfo ci) {
        float offset = orange$offset(player, stack);
        if (offset != 0.0f) matrices.method_46416(0.0f, offset, 0.0f);
        float scale = orange$scale(stack);
        if (scale != 1.0f) {
            matrices.method_46416(PX, PY, PZ);
            matrices.method_22905(scale, scale, scale);
            matrices.method_46416(-PX, -PY, -PZ);
        }
    }

    @Inject(method = "method_3228", at = @At("RETURN"))
    private void orange$itemModelEnd(class_742 player, float tickDelta, float pitch, class_1268 hand, float swing,
                                     class_1799 stack, float equip, class_4587 matrices, class_11659 queue, int light,
                                     CallbackInfo ci) {
        float scale = orange$scale(stack);
        if (scale != 1.0f) {
            matrices.method_46416(PX, PY, PZ);
            matrices.method_22905(1.0f / scale, 1.0f / scale, 1.0f / scale);
            matrices.method_46416(-PX, -PY, -PZ);
        }
        float offset = orange$offset(player, stack);
        if (offset != 0.0f) matrices.method_46416(0.0f, -offset, 0.0f);
    }
}
