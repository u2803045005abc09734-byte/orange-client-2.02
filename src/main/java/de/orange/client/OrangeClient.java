package de.orange.client;

import de.orange.client.capes.CapeService;
import de.orange.client.hud.KeystrokesRenderer;
import de.orange.client.hud.OrangeFpsHud;
import de.orange.client.hud.OrangePingHud;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.rendering.v1.ColorProviderRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.minecraft.class_2960;
import net.minecraft.class_7923;
import org.polyfrost.oneconfig.api.hud.v1.HudManager;

/**
 * OrangeClient core: tab list / name tag badge, capes, OrangeGamma, Item Model, Shield Status,
 * Keystrokes, FPS, Ping and cobweb color.
 */
public final class OrangeClient implements ClientModInitializer {
    private static OrangeFpsHud fpsHud;
    private static OrangePingHud pingHud;
    private static int lastCobweb = -1;

    @Override
    public void onInitializeClient() {
        OrangeGammaConfig.INSTANCE.preload();
        OrangeItemModelConfig.INSTANCE.preload();
        OrangeItemSizeConfig.INSTANCE.preload();
        OrangeShieldStatusConfig.INSTANCE.preload();
        OrangeCobwebConfig.INSTANCE.preload();
        OrangeKeystrokesConfig.INSTANCE.preload();
        OrangeInventoryLogoConfig.INSTANCE.preload();

        try {
            fpsHud = new OrangeFpsHud();
            pingHud = new OrangePingHud();
            HudManager.register(fpsHud);
            HudManager.register(pingHud);
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not register FPS/Ping HUD: " + error);
        }

        try {
            net.fabricmc.fabric.api.client.screen.v1.ScreenEvents.AFTER_INIT.register((client, screen, w, h) -> {
                if (!(screen instanceof net.minecraft.class_465)) return;
                net.fabricmc.fabric.api.client.screen.v1.ScreenEvents.afterRender(screen)
                    .register((scr, ctx, mouseX, mouseY, delta) -> {
                        if (!OrangeInventoryLogoConfig.enabled) return;
                        int size = (int) OrangeInventoryLogoConfig.size;
                        int alpha = Math.round(255 * OrangeInventoryLogoConfig.opacity / 100.0f);
                        ctx.method_25293(net.minecraft.class_10799.field_56883,
                            class_2960.method_60655("orange", "orange_badge.png"),
                            scr.field_22789 - size - 8, scr.field_22790 - size - 8,
                            0.0f, 0.0f, size, size, 1024, 1024, 1024, 1024, (alpha << 24) | 0xFFFFFF);
                    });
            });
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not register inventory logo: " + error);
        }

        HudElementRegistry.addLast(class_2960.method_60655("orange", "keystrokes"), KeystrokesRenderer::render);

        try {
            net.minecraft.class_2248 cobweb = (net.minecraft.class_2248) class_7923.field_41175
                .method_63535(class_2960.method_60655("minecraft", "cobweb"));
            ColorProviderRegistry.BLOCK.register((state, view, pos, tint) -> OrangeCobwebConfig.rgb(), cobweb);
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not register cobweb color: " + error);
        }

        ClientTickEvents.END_CLIENT_TICK.register(CapeService::tickPresence);
        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            OrangeGammaConfig.tickToggleKey(client.field_1755 != null);
            if (fpsHud != null) OrangeFpsHud.tick(fpsHud, client);
            if (pingHud != null) OrangePingHud.tick(pingHud, client);
            int cobweb = OrangeCobwebConfig.rgb();
            if (cobweb != lastCobweb) {
                if (lastCobweb != -1 && client.field_1769 != null && client.field_1687 != null) {
                    client.field_1769.method_3279();
                }
                lastCobweb = cobweb;
            }
        });
    }
}
