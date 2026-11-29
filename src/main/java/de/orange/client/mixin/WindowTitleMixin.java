package de.orange.client.mixin;

import net.minecraft.class_310;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** The game window is called "OrangeClient" instead of "Minecraft". */
@Mixin(class_310.class)
public abstract class WindowTitleMixin {
    @Inject(method = "method_24287", at = @At("RETURN"), cancellable = true)
    private void orange$title(CallbackInfoReturnable<String> cir) {
        String title = cir.getReturnValue();
        if (title != null && title.startsWith("Minecraft")) {
            cir.setReturnValue("OrangeClient" + title.substring("Minecraft".length()).replace("*", ""));
        }
    }
}
