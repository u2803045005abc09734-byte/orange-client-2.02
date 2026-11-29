package de.orange.client.mixin;

import de.orange.client.OrangeItems;
import net.minecraft.class_10428;
import net.minecraft.class_10442;
import net.minecraft.class_1297;
import net.minecraft.class_1799;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Remembers which item a dropped-item render state belongs to (for per-item ground sizes). */
@Mixin(class_10428.class)
public abstract class ItemStackStateMixin {
    @Inject(method = "method_65581", at = @At("HEAD"))
    private void orange$remember(class_1297 entity, class_1799 stack, class_10442 manager, CallbackInfo ci) {
        if (stack != null) OrangeItems.GROUND_IDS.put((Object) this, OrangeItems.id(stack));
    }
}
