package de.orange.client.mixin;

import de.orange.client.OrangeText;
import de.orange.client.capes.CapeService;
import java.util.UUID;
import net.minecraft.class_2561;
import net.minecraft.class_310;
import net.minecraft.class_355;
import net.minecraft.class_5250;
import net.minecraft.class_640;
import net.minecraft.class_746;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Puts the white Orange Client mark in front of your own entry and in front of every player whose
 * client has recently checked in with the Orange presence service.
 */
@Mixin(class_355.class)
public abstract class PlayerListHudMixin {
    /** Only used to leave one line in latest.log that shows the hook ran. */
    private static boolean logged;

    @Inject(method = "method_1918", at = @At("RETURN"), cancellable = true)
    private void orange$clientBadge(class_640 entry, CallbackInfoReturnable<class_2561> cir) {
        if (entry == null) {
            return;
        }
        class_746 me = class_310.method_1551().field_1724;
        UUID id = entry.method_2966().id();
        boolean self = me != null && me.method_5667().equals(id);
        // Without a world the only tab list that can be drawn is the Edit HUD preview; show the badge there
        // so it can be positioned and judged.
        boolean preview = me == null;
        if (!self && !preview && !CapeService.isOrangeClient(id)) {
            return;
        }

        if (!logged) {
            logged = true;
            System.out.println("[OrangeClient] Tab list badge: first badge drawn (self=" + self + ", preview=" + preview + ")");
        }
        class_5250 result = class_2561.method_43473();
        result.method_10852(OrangeText.tabBadge());
        result.method_10852(class_2561.method_43470((String)" "));
        result.method_10852(cir.getReturnValue());
        cir.setReturnValue(result);
    }
}
