package de.orange.client;

import de.orange.client.capes.CapeService;
import de.orange.client.hud.OrangeFpsHud;
import de.orange.client.hud.OrangeKeystrokesHud;
import de.orange.client.hud.OrangePingHud;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.rendering.v1.ColorProviderRegistry;
import net.minecraft.class_2960;
import net.minecraft.class_7923;
import org.polyfrost.oneconfig.api.hud.v1.HudManager;

/**
 * OrangeClient core: tab list / name tag badge, capes, OrangeGamma, Item Model, Shield Status,
 * Keystrokes, FPS, Ping and cobweb color.
 */
public final class OrangeClient implements ClientModInitializer {
    private static int lastCobweb = -1;

    /** Keeps HUDs from becoming draggable while only the Right Shift menu is open. */
    private static void lockHudEditing() {
        try {
            if (!HudManager.INSTANCE.isEditorOpen()) {
                HudManager.isConfigUiOpen = false;
            }
        } catch (Throwable ignored) {
            // HudManager API changed; nothing to lock
        }
    }

    private static boolean blurChecked = false;

    /** Turns the blurred background of the Right Shift menu on once (the user can switch it off again). */
    private static void applyBlurDefaultOnce() {
        if (blurChecked) return;
        blurChecked = true;
        try {
            java.nio.file.Path marker = net.fabricmc.loader.api.FabricLoader.getInstance().getConfigDir()
                .resolve("orange-blur-default.txt");
            if (java.nio.file.Files.exists(marker)) return;
            org.polyfrost.oneconfig.internal.ThemeConfig.enableBackgroundBlur = true;
            org.polyfrost.oneconfig.internal.ThemeConfig.INSTANCE.save();
            java.nio.file.Files.writeString(marker, "applied");
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not apply blur default: " + error);
        }
    }

    private static boolean entityDistanceChecked = false;

    /**
     * Vanilla "Entity Distance" at 50% only draws players up to 32 blocks (2 chunks) away. Sets it back to
     * 100% (64 blocks for players) once; the player can lower it again afterwards.
     * Runs from the first client tick because the options do not exist while mods initialise.
     */
    private static void applyEntityDistanceDefaultOnce(net.minecraft.class_310 client) {
        if (entityDistanceChecked || client == null || client.field_1690 == null) return;
        entityDistanceChecked = true;
        try {
            java.nio.file.Path marker = net.fabricmc.loader.api.FabricLoader.getInstance().getConfigDir()
                .resolve("orange-entity-distance-default.txt");
            if (java.nio.file.Files.exists(marker)) return;
            net.minecraft.class_315 options = client.field_1690;
            net.minecraft.class_7172<Double> distance = options.method_42517();
            double current = distance.method_41753();
            if (current < 1.0) {
                distance.method_41748(1.0);
                options.method_1640();
                System.out.println("[OrangeClient] Entity Distance was " + Math.round(current * 100) + "%, reset to 100%");
            }
            java.nio.file.Files.writeString(marker, "applied");
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not reset entity distance: " + error);
        }
    }

    @Override
    public void onInitializeClient() {
        OrangeGammaConfig.INSTANCE.preload();
        OrangeItemModelConfig.INSTANCE.preload();
        OrangeItemSizeConfig.INSTANCE.preload();
        OrangeShieldStatusConfig.INSTANCE.preload();
        OrangeCobwebConfig.INSTANCE.preload();
        OrangeKeystrokesConfig.INSTANCE.preload();
        OrangeInventoryLogoConfig.INSTANCE.preload();
        OrangeZoomConfig.INSTANCE.preload();
        OrangeFreelookConfig.INSTANCE.preload();
        try {
            OrangeArmorHudConfig.INSTANCE.preload();
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not load the Armor HUD page: " + error);
        }

        // Each HUD is registered on its own so one failing class cannot take the others down with it.
        // The registered object is a prototype: OneConfig draws copies of it.
        try {
            HudManager.register(new OrangeFpsHud());
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not register the FPS HUD: " + error);
        }
        try {
            HudManager.register(new OrangePingHud());
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not register the Ping HUD: " + error);
        }
        try {
            HudManager.register(new OrangeKeystrokesHud());
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not register the Keystrokes HUD: " + error);
        }
        try {
            HudManager.register(new de.orange.client.hud.OrangeStatusHud());
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not register the Orange Status HUD: " + error);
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
                            class_2960.method_60655("orange", "textures/gui/orange_logo_256.png"),
                            scr.field_22789 - size - 8, scr.field_22790 - size - 8,
                            0.0f, 0.0f, size, size, 256, 256, 256, 256, (alpha << 24) | 0xFFFFFF);
                    });
            });
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not register inventory logo: " + error);
        }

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
            applyBlurDefaultOnce();
            applyEntityDistanceDefaultOnce(client);
            lockHudEditing();
            OrangeItemSizeConfig.tickOpenKey(client);
            OrangeZoomConfig.tick(client.field_1755 != null);
            OrangeFreelookConfig.tick(client);
            try {
                OrangeArmorHudConfig.tick();
            } catch (Throwable ignored) {
                // Armor HUD page is optional; never let it stop the other ticks.
            }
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
