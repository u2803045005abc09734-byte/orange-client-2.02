package de.orange.client;

import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Keybind;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;
import org.polyfrost.oneconfig.api.ui.v1.keybind.KeybindManager;
import org.polyfrost.oneconfig.api.ui.v1.keybind.OneConfigKeybind;

/** Freelook: hold the key to look around without turning the player. */
public class OrangeFreelookConfig extends Config {
    @Switch(title = "Enable Freelook")
    public static boolean enabled = true;

    @Keybind(title = "Freelook key (hold)")
    public static OneConfigKeybind freelookKey = KeybindManager.builder()
        .name("Freelook").category("OrangeClient").key(342).build();

    @Switch(title = "Invert pitch")
    public static boolean invertPitch = false;

    public static final OrangeFreelookConfig INSTANCE = new OrangeFreelookConfig();

    public static boolean active = false;
    public static float yaw;
    public static float pitch;

    public OrangeFreelookConfig() {
        super("orangefreelook.json", "/assets/orange/orangefreelook_dark.svg", "Freelook", Config.Category.VISUALS);
    }

    /** Called every client tick; starts/stops freelook and remembers the player's rotation on start. */
    public static void tick(net.minecraft.class_310 client) {
        boolean want = enabled && client.field_1724 != null && client.field_1755 == null && OrangeKeys.held(freelookKey);
        if (want && !active) {
            yaw = client.field_1724.method_36454();
            pitch = client.field_1724.method_36455();
        }
        active = want;
    }

    public static void turn(double dx, double dy) {
        yaw += (float) dx * 0.15f;
        pitch += (float) dy * 0.15f * (invertPitch ? -1.0f : 1.0f);
        pitch = Math.max(-90.0f, Math.min(90.0f, pitch));
    }
}
