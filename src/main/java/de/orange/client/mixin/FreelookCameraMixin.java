package de.orange.client.mixin;

import de.orange.client.OrangeFreelookConfig;
import net.minecraft.class_4184;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyArgs;
import org.spongepowered.asm.mixin.injection.ModifyVariable;
import org.spongepowered.asm.mixin.injection.invoke.arg.Args;

/** Freelook: third-person camera with its own rotation. */
@Mixin(class_4184.class)
public abstract class FreelookCameraMixin {
    @ModifyVariable(method = "method_19321", at = @At("HEAD"), argsOnly = true, ordinal = 0)
    private boolean orange$forceThirdPerson(boolean thirdPerson) {
        return OrangeFreelookConfig.active || thirdPerson;
    }

    @ModifyArgs(method = "method_19321",
        at = @At(value = "INVOKE", target = "Lnet/minecraft/class_4184;method_19325(FF)V"))
    private void orange$freelookRotation(Args args) {
        if (OrangeFreelookConfig.active) {
            args.set(0, OrangeFreelookConfig.yaw);
            args.set(1, OrangeFreelookConfig.pitch);
        }
    }
}
