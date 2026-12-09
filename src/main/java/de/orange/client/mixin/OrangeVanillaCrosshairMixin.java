package de.orange.client.mixin;

import de.orange.client.OrangeCrosshairTweaks;
import org.polyfrost.oneconfig.api.config.v1.Property;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** OrangeCrosshair: the same as {@link OrangeCrosshairProfileMixin}, for "Customize Vanilla Crosshair". */
@Pseudo
@Mixin(targets = "org.polyfrost.crosshair.config.VanillaCrosshair", remap = false)
public abstract class OrangeVanillaCrosshairMixin {
    @Shadow(remap = false)
    private Property<?> blendingEnabled;

    @Shadow(remap = false)
    private Property<?> blendingColor;

    @Inject(
        method = "<init>(Lorg/polyfrost/oneconfig/api/config/v1/Tree;)V",
        at = @At("RETURN"),
        remap = false,
        require = 0
    )
    private void orange$hideBlending(CallbackInfo ci) {
        OrangeCrosshairTweaks.hide(this.blendingEnabled, this.blendingColor);
    }
}
