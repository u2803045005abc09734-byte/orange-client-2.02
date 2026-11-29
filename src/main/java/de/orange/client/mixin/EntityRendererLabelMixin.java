package de.orange.client.mixin;

import de.orange.client.OrangeShieldStatusConfig;
import de.orange.client.OrangeText;
import de.orange.client.capes.CapeService;
import net.minecraft.class_10017;
import net.minecraft.class_1297;
import net.minecraft.class_1657;
import net.minecraft.class_243;
import net.minecraft.class_2561;
import net.minecraft.class_310;
import net.minecraft.class_5250;
import net.minecraft.class_897;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Name tag additions: Orange badge (also on your own name in 3rd person), and the Shield Status
 * marker (green = blocking, red = shield disabled).
 */
@Mixin(class_897.class)
@SuppressWarnings({"rawtypes", "unchecked"})
public abstract class EntityRendererLabelMixin {
    @Inject(method = "method_62354", at = @At("RETURN"))
    private void orange$label(class_1297 entity, class_10017 state, float tickDelta, CallbackInfo ci) {
        if (!(entity instanceof class_1657 player)) return;
        class_310 mc = class_310.method_1551();
        boolean self = player == mc.field_1724;

        if (self && state.field_53337 == null) {
            // Vanilla hides your own name tag; show it when you look at yourself (F5).
            if (mc.field_1690.method_31044().method_31034() || mc.field_1690.field_1842) return;
            state.field_53337 = ((class_897) (Object) this).method_62426(entity);
            state.field_53338 = new class_243(0.0, entity.method_17682() + 0.5, 0.0);
        }
        if (state.field_53337 == null) return;

        class_5250 result = class_2561.method_43473();
        boolean decorated = false;
        if (self || CapeService.isOrangeClient(entity.method_5667())) {
            result.method_10852(OrangeText.badge());
            result.method_10852(class_2561.method_43470(" "));
            decorated = true;
        }
        if (OrangeShieldStatusConfig.enabled) {
            if (OrangeShieldStatusConfig.isDisabled(entity.method_5628())) {
                result.method_10852(OrangeText.colored("■ ", 0xFF5555));
                decorated = true;
            } else if (player.method_6039()) {
                result.method_10852(OrangeText.colored("■ ", 0x55FF55));
                decorated = true;
            }
        }
        if (!decorated) return;
        result.method_10852(state.field_53337);
        state.field_53337 = result;
    }
}
