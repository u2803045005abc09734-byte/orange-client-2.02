package de.orange.client.mixin;

import net.minecraft.class_310;
import net.minecraft.class_329;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Vanilla hides the player list in singleplayer while you are the only player, so nobody could ever see
 * their own Orange badge there. Treat singleplayer like a server so Tab always shows the list.
 */
@Mixin(class_329.class)
public abstract class InGameHudTabListMixin {
    @Redirect(
        method = "method_55804",
        at = @At(value = "INVOKE", target = "Lnet/minecraft/class_310;method_1542()Z")
    )
    private boolean orange$tabListInSingleplayer(class_310 client) {
        return false;
    }
}
