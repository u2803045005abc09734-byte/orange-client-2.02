package de.orange.client;

import java.util.concurrent.ConcurrentHashMap;
import org.polyfrost.oneconfig.api.config.v1.Config;
import org.polyfrost.oneconfig.api.config.v1.annotations.Slider;
import org.polyfrost.oneconfig.api.config.v1.annotations.Switch;

/** Shield Status: marker next to player names. Green = blocking, red = shield disabled. */
public class OrangeShieldStatusConfig extends Config {
    @Switch(title = "Enable Shield Status")
    public static boolean enabled = true;

    @Slider(title = "Disabled time (seconds)", min = 1.0f, max = 10.0f, step = 0.5f)
    public static float disabledSeconds = 5.0f;

    public static final OrangeShieldStatusConfig INSTANCE = new OrangeShieldStatusConfig();

    private static final ConcurrentHashMap<Integer, Long> BROKEN = new ConcurrentHashMap<>();

    public OrangeShieldStatusConfig() {
        super("orangeshieldstatus.json", "/assets/orange/orangeshieldstatus_dark.svg", "Shield Status", Config.Category.VISUALS);
    }

    /** Called when the server tells us a player's shield was broken/disabled (entity status 30). */
    public static void markBroken(int entityId) {
        BROKEN.put(entityId, System.currentTimeMillis());
    }

    public static boolean isDisabled(int entityId) {
        Long at = BROKEN.get(entityId);
        if (at == null) return false;
        if (System.currentTimeMillis() - at > (long) (disabledSeconds * 1000.0f)) {
            BROKEN.remove(entityId);
            return false;
        }
        return true;
    }
}
