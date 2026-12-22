package de.orange.client.mixin;

import de.orange.client.OrangeGammaConfig;
import net.minecraft.client.renderer.LightmapRenderStateExtractor;
import net.minecraft.client.renderer.state.LightmapRenderState;
import org.joml.Vector3f;
import org.joml.Vector3fc;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * OrangeGamma for Minecraft 26.x: the dimension's ambient light is now a colour in the lightmap state, so each of
 * its channels is raised towards 1.0 (the 1.21.11 version raised the single ambient light factor).
 */
@Mixin(LightmapRenderStateExtractor.class)
public abstract class FullbrightMixin {
    @Inject(method = "extract", at = @At("RETURN"))
    private void orange$ambientLight(LightmapRenderState state, float partialTick, CallbackInfo ci) {
        Vector3fc vanilla = state.ambientColor;
        if (!state.needsUpdate || vanilla == null || !OrangeGammaConfig.enabled) return;
        state.ambientColor = new Vector3f(OrangeGammaConfig.ambient(vanilla.x()), OrangeGammaConfig.ambient(vanilla.y()),
            OrangeGammaConfig.ambient(vanilla.z()));
    }
}
