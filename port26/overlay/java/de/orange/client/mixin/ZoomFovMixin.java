package de.orange.client.mixin;

import de.orange.client.OrangeZoomConfig;
import net.minecraft.client.Camera;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Zoom for Minecraft 26.x: divides the field of view of the world while the zoom key is held. The field of view is
 * computed by Camera.calculateFov once per frame; the hand has its own value and stays as it is.
 */
@Mixin(Camera.class)
public abstract class ZoomFovMixin {
    @Inject(method = "calculateFov", at = @At("RETURN"), cancellable = true)
    private void orange$zoom(float partialTick, CallbackInfoReturnable<Float> cir) {
        float factor = OrangeZoomConfig.factor();
        if (factor > 1.001f) {
            cir.setReturnValue(cir.getReturnValue() / factor);
        }
    }
}
