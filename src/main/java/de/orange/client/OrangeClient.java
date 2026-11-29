package de.orange.client;

import de.orange.client.capes.CapeService;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;

/**
 * Slim OrangeClient core: Orange player badge in the tab list, Orange capes and the OrangeGamma option.
 * (The old HUD / ClickGUI / main menu code lives in legacy/ and is not built.)
 */
public final class OrangeClient implements ClientModInitializer {
    @Override
    public void onInitializeClient() {
        OrangeGammaConfig.INSTANCE.preload();
        ClientTickEvents.END_CLIENT_TICK.register(CapeService::tickPresence);
        ClientTickEvents.END_CLIENT_TICK.register(client ->
            OrangeGammaConfig.tickToggleKey(client.field_1755 != null));
    }
}
