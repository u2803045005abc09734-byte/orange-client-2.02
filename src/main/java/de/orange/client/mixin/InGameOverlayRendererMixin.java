package de.orange.client.mixin;

import de.orange.client.OrangeItemModelConfig;
import net.minecraft.class_1058;
import net.minecraft.class_4587;
import net.minecraft.class_4597;
import net.minecraft.class_4603;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Item Model: lowers the first-person fire overlay. */
@Mixin(class_4603.class)
public abstract class InGameOverlayRendererMixin {
    @Inject(method = "method_23070", at = @At("HEAD"))
    private static void orange$fireDown(class_4587 matrices, class_4597 vertexConsumers, class_1058 sprite, CallbackInfo ci) {
        matrices.method_46416(0.0f, OrangeItemModelConfig.fireOffset(), 0.0f);
    }

    @Inject(method = "method_23070", at = @At("RETURN"))
    private static void orange$fireRestore(class_4587 matrices, class_4597 vertexConsumers, class_1058 sprite, CallbackInfo ci) {
        matrices.method_46416(0.0f, -OrangeItemModelConfig.fireOffset(), 0.0f);
    }
}
