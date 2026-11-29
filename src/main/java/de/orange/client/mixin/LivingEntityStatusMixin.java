package de.orange.client.mixin;

import de.orange.client.OrangeShieldStatusConfig;
import net.minecraft.class_1297;
import net.minecraft.class_1309;
import net.minecraft.class_1657;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Shield Status: remembers when a player's shield was disabled (entity status 30). */
@Mixin(class_1309.class)
public abstract class LivingEntityStatusMixin {
    @Inject(method = "method_5711", at = @At("HEAD"))
    private void orange$shieldBreak(byte status, CallbackInfo ci) {
        Object self = this;
        if (status == 30 && self instanceof class_1657) {
            OrangeShieldStatusConfig.markBroken(((class_1297) self).method_5628());
        }
    }
}
