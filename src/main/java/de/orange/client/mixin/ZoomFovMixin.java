package de.orange.client.mixin;

import de.orange.client.OrangeZoomConfig;
import net.minecraft.class_4184;
import net.minecraft.class_757;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Zoom: divides the field of view while the zoom key is held. */
@Mixin(class_757.class)
public abstract class ZoomFovMixin {
    @Inject(method = "method_3196", at = @At("RETURN"), cancellable = true)
    private void orange$zoom(class_4184 camera, float tickDelta, boolean changingFov, CallbackInfoReturnable<Float> cir) {
        float factor = OrangeZoomConfig.factor();
        if (factor > 1.001f) {
            cir.setReturnValue(cir.getReturnValue() / factor);
        }
    }
}
