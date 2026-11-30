package de.orange.client.mixin;

import de.orange.client.OrangeFreelookConfig;
import net.minecraft.class_1297;
import net.minecraft.class_310;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Freelook: mouse movement turns the camera instead of the player while the key is held. */
@Mixin(class_1297.class)
public abstract class FreelookEntityMixin {
    @Inject(method = "method_5872", at = @At("HEAD"), cancellable = true)
    private void orange$freelookTurn(double dx, double dy, CallbackInfo ci) {
        if (OrangeFreelookConfig.active && (Object) this == class_310.method_1551().field_1724) {
            OrangeFreelookConfig.turn(dx, dy);
            ci.cancel();
        }
    }
}
