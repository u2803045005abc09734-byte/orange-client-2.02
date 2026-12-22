package de.orange.client.mixin;

import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Gui;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Vanilla hides the player list in singleplayer while you are the only player, so nobody could ever see
 * their own Orange badge there. Treat singleplayer like a server so Tab always shows the list (26.x: the
 * list is now set up in Gui.extractTabList).
 */
@Mixin(Gui.class)
public abstract class InGameHudTabListMixin {
    @Redirect(
        method = "extractTabList",
        at = @At(value = "INVOKE", target = "Lnet/minecraft/client/Minecraft;isLocalServer()Z")
    )
    private boolean orange$tabListInSingleplayer(Minecraft client) {
        return false;
    }
}
