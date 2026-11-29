package de.orange.client.mixin;

import de.orange.client.OrangeItemModelConfig;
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

/** Item Model: moves a held shield up or down (also while blocking when enabled). */
@Mixin(class_759.class)
public abstract class HeldItemRendererMixin {
    private static float orange$offset(class_742 player, class_1799 stack) {
        if (!stack.method_7909().method_7876().equals("item.minecraft.shield")) return 0.0f;
        return OrangeItemModelConfig.shieldOffset(player.method_6039());
    }

    @Inject(method = "method_3228", at = @At("HEAD"))
    private void orange$shieldUp(class_742 player, float tickDelta, float pitch, class_1268 hand, float swing,
                                 class_1799 stack, float equip, class_4587 matrices, class_11659 queue, int light,
                                 CallbackInfo ci) {
        float offset = orange$offset(player, stack);
        if (offset != 0.0f) matrices.method_46416(0.0f, offset, 0.0f);
    }

    @Inject(method = "method_3228", at = @At("RETURN"))
    private void orange$shieldRestore(class_742 player, float tickDelta, float pitch, class_1268 hand, float swing,
                                      class_1799 stack, float equip, class_4587 matrices, class_11659 queue, int light,
                                      CallbackInfo ci) {
        float offset = orange$offset(player, stack);
        if (offset != 0.0f) matrices.method_46416(0.0f, -offset, 0.0f);
    }
}
