package de.orange.client.mixin;

import de.orange.client.OrangeCrosshairTweaks;
import org.polyfrost.oneconfig.api.config.v1.Property;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * OrangeCrosshair: every crosshair profile (Normal, Friendly, Enemy, Elytra) had a "Vanilla Blending" group that makes the
 * crosshair see-through. The renderer ignores it now (see tools/make_bundle.py), so the group is taken out of the menu.
 */
@Pseudo
@Mixin(targets = "org.polyfrost.crosshair.config.CrosshairProfile", remap = false)
public abstract class OrangeCrosshairProfileMixin {
    @Shadow(remap = false)
    private Property<?> blendingEnabled;

    @Shadow(remap = false)
    private Property<?> blendingColor;

    @Inject(
        method = "<init>(Lorg/polyfrost/oneconfig/api/config/v1/Tree;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;ZZLkotlin/jvm/functions/Function0;)V",
        at = @At("RETURN"),
        remap = false,
        require = 0
    )
    private void orange$hideBlending(CallbackInfo ci) {
        OrangeCrosshairTweaks.hide(this.blendingEnabled, this.blendingColor);
    }
}
