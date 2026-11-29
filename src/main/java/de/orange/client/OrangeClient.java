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
        OrangeShieldStatusConfig.INSTANCE.preload();
        OrangeCobwebConfig.INSTANCE.preload();
        OrangeKeystrokesConfig.INSTANCE.preload();

        try {
            fpsHud = new OrangeFpsHud();
            pingHud = new OrangePingHud();
            HudManager.register(fpsHud);
            HudManager.register(pingHud);
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not register FPS/Ping HUD: " + error);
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
