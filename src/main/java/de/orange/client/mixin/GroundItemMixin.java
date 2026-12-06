package de.orange.client.mixin;

import de.orange.client.OrangeItems;
import net.minecraft.class_10428;
import net.minecraft.class_11659;
import net.minecraft.class_238;
import net.minecraft.class_4587;
import net.minecraft.class_5819;
import net.minecraft.class_916;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Item Model: size of items lying on the ground (one factor per item or a global one).
 *
 * <p>Both render methods of the item entity renderer are {@code static}. Mixin refuses to apply a non-static
 * handler to a static target, so the handlers below have to be static as well. (With non-static handlers this
 * whole mixin failed to apply and the ground size never had any effect.)
 */
@Mixin(class_916.class)
public abstract class GroundItemMixin {
    @Inject(method = "method_67984", at = @At("HEAD"))
    private static void orange$groundStart(class_4587 matrices, class_11659 queue, int light, class_10428 state,
                                           class_5819 random, CallbackInfo ci) {
        OrangeItems.groundBegin(matrices, state, null);
    }

    @Inject(method = "method_67984", at = @At("RETURN"))
    private static void orange$groundEnd(class_4587 matrices, class_11659 queue, int light, class_10428 state,
                                         class_5819 random, CallbackInfo ci) {
        OrangeItems.groundEnd(matrices);
    }

    @Inject(method = "method_72986", at = @At("HEAD"))
    private static void orange$groundStartBox(class_4587 matrices, class_11659 queue, int light, class_10428 state,
                                              class_5819 random, class_238 box, CallbackInfo ci) {
        OrangeItems.groundBegin(matrices, state, box);
    }

    @Inject(method = "method_72986", at = @At("RETURN"))
    private static void orange$groundEndBox(class_4587 matrices, class_11659 queue, int light, class_10428 state,
                                            class_5819 random, class_238 box, CallbackInfo ci) {
        OrangeItems.groundEnd(matrices);
    }
}
