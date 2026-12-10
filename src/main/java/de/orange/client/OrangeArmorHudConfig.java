package de.orange.client;

import java.lang.reflect.Method;
import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Dropdown;

/**
 * Armor HUD page in the Right Shift GUI.
 *
 * <p>The HUD itself is the bundled "ArmorHud" mod (uku's Armor HUD). Its settings normally live in a separate mod menu
 * screen, so this page is a remote control for the one setting people ask for most: how the durability is shown
 * (only the bar, the exact number like "312", or a percentage). The value is handed to the mod through reflection, so
 * nothing here breaks if the mod is missing or changes.
 */
public class OrangeArmorHudConfig extends Config {
    /** Names of uku's DurabilityDisplay enum, in the same order as the options below. */
    private static final String[] MODES = {"BAR", "NUMERIC", "PERCENTAGE"};

    @Dropdown(
        title = "Durability display",
        description = "Bar only: just the durability bar under each armor piece. "
            + "Exact number: the remaining durability as a number (for example 312) next to the bar. "
            + "Percentage: the remaining durability in percent.",
        options = {"Bar only", "Exact number", "Percentage"}
    )
    public static int durability = 1;

    public static final OrangeArmorHudConfig INSTANCE = new OrangeArmorHudConfig();

    private static boolean synced;
    private static int lastOurs = -1;
    private static int lastMod = -1;
    private static long nextCheckAt;
    private static boolean reportedProblem;

    public OrangeArmorHudConfig() {
        super("orangearmorhud.json", "/assets/orange/orangearmorhud_dark.svg", "Armor HUD", Config.Category.HUD);
    }

    /**
     * Keeps this page and the Armor HUD mod in step (checked about once a second): a change made here is passed on to
     * the mod, and a change made in the mod's own screen is shown here. On the first check this page wins, so the
     * default (exact number) also applies to installs that have never touched the setting.
     */
    public static void tick() {
        long now = System.nanoTime();
        if (nextCheckAt != 0L && now - nextCheckAt < 0L) {
            return;
        }
        nextCheckAt = now + 1_000_000_000L;
        try {
            int ours = Math.max(0, Math.min(MODES.length - 1, durability));
            int mod = readMode();
            if (!synced) {
                synced = true;
                if (ours != mod) {
                    writeMode(ours);
                    mod = ours;
                }
            } else if (ours != lastOurs) {
                writeMode(ours);
                mod = ours;
            } else if (mod != lastMod) {
                durability = mod;
                ours = mod;
                INSTANCE.save();
            }
            lastOurs = ours;
            lastMod = mod;
        } catch (Throwable error) {
            // The Armor HUD mod is not loaded (yet) or looks different than expected: try again later, quietly.
            if (!reportedProblem && synced) {
                reportedProblem = true;
                System.err.println("[OrangeClient] Armor HUD settings could not be synced: " + error);
            }
        }
    }

    private static Object manager() throws ReflectiveOperationException {
        return Class.forName("ru.berdinskiybear.armorhud.ArmorHudMod").getMethod("getManager").invoke(null);
    }

    private static Object modConfig(Object manager) throws ReflectiveOperationException {
        // The public interface/class is used on purpose: the object behind it may be a non-public implementation.
        Class<?> managerType = Class.forName("net.uku3lig.ukulib.config.ConfigManager");
        return managerType.getMethod("getConfig").invoke(manager);
    }

    private static int readMode() throws ReflectiveOperationException {
        Object config = modConfig(manager());
        Object display = config.getClass().getMethod("getDurabilityDisplay").invoke(config);
        String name = ((Enum<?>) display).name();
        for (int i = 0; i < MODES.length; i++) {
            if (MODES[i].equals(name)) {
                return i;
            }
        }
        return 0;
    }

    @SuppressWarnings({"unchecked", "rawtypes"})
    private static void writeMode(int index) throws ReflectiveOperationException {
        Object manager = manager();
        Object config = modConfig(manager);
        Class<?> displayType = Class.forName("ru.berdinskiybear.armorhud.config.ArmorHudConfig$DurabilityDisplay");
        Object value = Enum.valueOf((Class<Enum>) displayType, MODES[index]);
        config.getClass().getMethod("setDurabilityDisplay", displayType).invoke(config, value);
        saveMod(manager);
    }

    private static void saveMod(Object manager) throws ReflectiveOperationException {
        Class<?> managerType = Class.forName("net.uku3lig.ukulib.config.ConfigManager");
        Method save = null;
        try {
            save = managerType.getMethod("saveConfig");
        } catch (NoSuchMethodException ignored) {
            for (Method candidate : managerType.getMethods()) {
                if (candidate.getParameterCount() == 0 && candidate.getName().toLowerCase().startsWith("save")) {
                    save = candidate;
                    break;
                }
            }
        }
        if (save == null) {
            throw new NoSuchMethodException("ConfigManager has no save method");
        }
        save.invoke(manager);
    }
}
