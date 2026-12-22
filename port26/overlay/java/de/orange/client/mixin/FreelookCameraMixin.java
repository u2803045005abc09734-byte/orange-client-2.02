package de.orange.client.mixin;

import de.orange.client.OrangeFreelookConfig;
import net.minecraft.client.Camera;
import net.minecraft.client.CameraType;
import net.minecraft.world.entity.Entity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Freelook for Minecraft 26.x: third-person camera with its own rotation. The camera code moved into
 * Camera.alignWithEntity, which takes the third-person flag from the camera type and the rotation from the view
 * angles of the entity, so those three are redirected. Front view and sleeping keep their vanilla rotation on top.
 */
@Mixin(Camera.class)
public abstract class FreelookCameraMixin {
    @Redirect(method = "alignWithEntity",
        at = @At(value = "INVOKE", target = "Lnet/minecraft/world/entity/Entity;getViewYRot(F)F"))
    private float orange$freelookYaw(Entity entity, float partialTick) {
        return OrangeFreelookConfig.active ? OrangeFreelookConfig.yaw : entity.getViewYRot(partialTick);
    }

    @Redirect(method = "alignWithEntity",
        at = @At(value = "INVOKE", target = "Lnet/minecraft/world/entity/Entity;getViewXRot(F)F"))
    private float orange$freelookPitch(Entity entity, float partialTick) {
        return OrangeFreelookConfig.active ? OrangeFreelookConfig.pitch : entity.getViewXRot(partialTick);
    }

    @Redirect(method = "alignWithEntity",
        at = @At(value = "INVOKE", target = "Lnet/minecraft/client/CameraType;isFirstPerson()Z"))
    private boolean orange$thirdPerson(CameraType type) {
        return !OrangeFreelookConfig.active && type.isFirstPerson();
    }
}
