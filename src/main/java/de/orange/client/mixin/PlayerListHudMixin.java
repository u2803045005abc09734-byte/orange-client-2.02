package de.orange.client.mixin;

import de.orange.client.capes.CapeService;
import net.minecraft.class_11719;
import net.minecraft.class_2561;
import net.minecraft.class_2960;
import net.minecraft.class_355;
import net.minecraft.class_5250;
import net.minecraft.class_640;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Adds the exact white Orange Client mark only to players whose client has
 * recently checked in with the Orange presence service.
 */
@Mixin(class_355.class)
public abstract class PlayerListHudMixin {
    @Inject(method = "method_1918", at = @At("RETURN"), cancellable = true)
    private void orange$clientBadge(class_640 entry, CallbackInfoReturnable<class_2561> cir) {
        if (entry == null) {
            return;
        }
        net.minecraft.class_746 me = net.minecraft.class_310.method_1551().field_1724;
        boolean self = me != null && me.method_5667().equals(entry.method_2966().id());
        if (!self && !CapeService.isOrangeClient(entry.method_2966().id())) {
            return;
        }

        class_11719.class_11721 badgeFont =
            new class_11719.class_11721(class_2960.method_60655((String)"orange", (String)"orange_badge"));
        // The badge font must only style the glyph itself; siblings inherit the parent's style.
        class_5250 badge = class_2561.method_43470((String)"\uE000")
            .method_27694(style -> style.method_27704(badgeFont));
        class_5250 result = class_2561.method_43473();
        result.method_10852(badge);
        result.method_10852(class_2561.method_43470((String)" "));
        result.method_10852(cir.getReturnValue());
        cir.setReturnValue(result);
    }
}
