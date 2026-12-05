package de.orange.client;

import net.fabricmc.api.EnvType;
import net.fabricmc.loader.api.FabricLoader;
import net.fabricmc.loader.api.entrypoint.PreLaunchEntrypoint;

import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Runs before Minecraft starts. Polydium switches the game to its experimental Vulkan renderer on its own at the
 * first start of a fresh game folder ("Graphics API: Vulkan"). Polydium itself calls that mode "experimental, might
 * reduce performance", and in normal survival worlds it was much slower than OpenGL. OrangeClient therefore sets
 * the Graphics API to OpenGL <b>once</b>. Who wants Vulkan can pick it again in the video settings afterwards, and
 * it stays that way because the change is only made while the marker file below does not exist yet.
 *
 * <p>Only Java and Fabric Loader classes are used here: Minecraft is not loaded at this point.
 */
public final class OrangePreLaunch implements PreLaunchEntrypoint {
    /** Written after the one-time switch; its existence means "do not touch the Graphics API again". */
    private static final String MARKER = "orange-graphics-api-default.txt";

    @Override
    public void onPreLaunch() {
        try {
            FabricLoader loader = FabricLoader.getInstance();
            if (loader.getEnvironmentType() != EnvType.CLIENT || !loader.isModLoaded("polydium")) return;

            // Stops Polydium's automatic Vulkan switch for anything that asks later in this run.
            if (System.getProperty("polydium.vulkanEligible") == null) {
                System.setProperty("polydium.vulkanEligible", "false");
            }

            Path marker = loader.getConfigDir().resolve(MARKER);
            if (Files.exists(marker)) return;

            Path file = loader.getGameDir().resolve("polydium").resolve("graphics-api");
            String current = "default";
            if (Files.exists(file)) {
                current = Files.readString(file).strip();
            }
            // "opengl" also keeps the automatic switch from running again: it only acts while the value is "default".
            if (!"opengl".equals(current)) {
                Files.createDirectories(file.getParent());
                Files.writeString(file, "opengl");
                System.out.println("[OrangeClient] Polydium Graphics API was '" + current + "', set to OpenGL once "
                    + "(change it back in Video Settings if you want Vulkan).");
            }
            Files.createDirectories(marker.getParent());
            Files.writeString(marker, "applied");
        } catch (Throwable error) {
            System.err.println("[OrangeClient] Could not set the default Graphics API: " + error);
        }
    }
}
