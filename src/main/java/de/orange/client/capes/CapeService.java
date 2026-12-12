package de.orange.client.capes;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import net.minecraft.class_1011;
import net.minecraft.class_1043;
import net.minecraft.class_12079;
import net.minecraft.class_2960;
import net.minecraft.class_310;
import net.minecraft.class_320;
import net.minecraft.class_634;
import net.minecraft.class_640;

/**
 * Orange-owned cape and client-presence API client.
 *
 * The Minecraft access token is read from the active game session only when
 * needed. It is never written to disk or copied into the player's config.
 */
public final class CapeService {
    private static final String API = "https://orange-api-7kkb.onrender.com";
    private static final Duration REQUEST_TIMEOUT = Duration.ofSeconds(35);
    /** The server counts a player as "using Orange Client" for 90 seconds after the last heartbeat. */
    private static final long HEARTBEAT_INTERVAL_NANOS = Duration.ofSeconds(30).toNanos();
    /** A heartbeat that went through less than this long ago is not repeated for an extra presence lookup. */
    private static final long HEARTBEAT_SKIP_NANOS = Duration.ofSeconds(20).toNanos();
    /** How often the tab list is looked at to notice players who just joined. */
    private static final long SCAN_INTERVAL_NANOS = Duration.ofSeconds(1).toNanos();
    /** A player who newly shows up in the tab list triggers an early lookup, but never more often than this. */
    private static final long EARLY_LOOKUP_GAP_NANOS = Duration.ofSeconds(6).toNanos();
    /** After a failed round the next try comes after 3, 6, 12, 24, then every 30 seconds. */
    private static final long RETRY_FIRST_NANOS = Duration.ofSeconds(3).toNanos();
    private static final long RETRY_MAX_NANOS = Duration.ofSeconds(30).toNanos();
    /**
     * The Orange server runs on a free instance that falls asleep when nobody talks to it, and waking it up takes
     * up to a minute. While Minecraft sits in the menus it is woken (and kept awake) by a harmless request, so it is
     * ready once a world is joined.
     */
    private static final long WARM_UP_INTERVAL_NANOS = Duration.ofMinutes(8).toNanos();
    private static final long FAILURE_LOG_GAP_NANOS = Duration.ofMinutes(5).toNanos();

    private static final HttpClient HTTP = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(15))
        .version(HttpClient.Version.HTTP_1_1)
        .build();

    private static final ExecutorService NETWORK = Executors.newSingleThreadExecutor(task -> {
        Thread thread = new Thread(task, "Orange-Cape-Network");
        thread.setDaemon(true);
        return thread;
    });

    private static volatile String orangeAccessToken;
    private static volatile UUID tokenForMinecraftUuid;
    private static volatile Set<UUID> orangePlayers = Set.of();
    /** When the next regular presence round is due (System.nanoTime() based, 0 = right away). */
    private static volatile long nextHeartbeatAt;
    private static volatile long nextScanAt;
    private static volatile long nextEarlyLookupAt;
    private static volatile long nextWarmUpAt;
    private static volatile long lastHeartbeatOkAt;
    private static volatile int failedRounds;
    /** The tab list players that the last round asked about. */
    private static volatile Set<UUID> lastLookup = Set.of();
    /** Only one presence round runs at a time, so a slow server cannot pile up requests. */
    private static final AtomicBoolean ROUND_RUNNING = new AtomicBoolean();
    private static volatile boolean presenceHealthy;
    private static volatile long nextFailureLogAt;
    /** One short line about the connection to the Orange server, shown by the optional "Orange Status" HUD. */
    private static volatile String statusLine = "waiting for a world";
    private static final ConcurrentHashMap<UUID, class_2960> CAPE_TEXTURES = new ConcurrentHashMap<>();
    /** SHA-256 of the PNG behind each loaded cape texture: an unchanged cape is not decoded and uploaded again. */
    private static final ConcurrentHashMap<UUID, byte[]> CAPE_DIGESTS = new ConcurrentHashMap<>();
    private static final ConcurrentHashMap<UUID, Long> CAPE_REFRESH_AT = new ConcurrentHashMap<>();
    private static final Set<UUID> CAPE_LOADING = ConcurrentHashMap.newKeySet();
    /** Your own cape is looked at often (you may just have published it), other players' capes rarely change. */
    private static final long CAPE_REFRESH_OWN_NANOS = Duration.ofSeconds(30).toNanos();
    private static final long CAPE_REFRESH_NANOS = Duration.ofSeconds(120).toNanos();

    /** Largest cape PNG file (kept in step with the Orange API, which accepts up to 16 MiB). */
    private static final int MAX_CAPE_BYTES = 16 * 1024 * 1024;
    /** Widest cape texture that is accepted at all; its height is half of it (8192x4096). */
    private static final int MAX_CAPE_WIDTH = 8192;
    /**
     * Wider textures are scaled down to this width before they are uploaded to the graphics card: a cape never
     * covers more than a few hundred screen pixels, and an 8192-wide texture would take 128 MiB of video memory.
     */
    private static final int MAX_CAPE_TEXTURE_WIDTH = 2048;

    private CapeService() {
    }

    /** Width and height from the PNG header (the IHDR chunk), or null if the bytes do not start like a PNG. */
    private static int[] pngSize(byte[] png) {
        if (png == null || png.length < 24) {
            return null;
        }
        // 8 byte signature, then the IHDR chunk: length (4), "IHDR" (4), width (4), height (4)
        if ((png[0] & 0xFF) != 0x89 || png[1] != 'P' || png[2] != 'N' || png[3] != 'G') {
            return null;
        }
        if (png[12] != 'I' || png[13] != 'H' || png[14] != 'D' || png[15] != 'R') {
            return null;
        }
        int width = ((png[16] & 0xFF) << 24) | ((png[17] & 0xFF) << 16) | ((png[18] & 0xFF) << 8) | (png[19] & 0xFF);
        int height = ((png[20] & 0xFF) << 24) | ((png[21] & 0xFF) << 16) | ((png[22] & 0xFF) << 8) | (png[23] & 0xFF);
        return new int[] {width, height};
    }

    /** A texture the cape model can use: 64k x 32k pixels (64x32, 128x64, ... up to 8192x4096). */
    private static boolean validCapeSize(int width, int height) {
        return width >= 64 && width <= MAX_CAPE_WIDTH && width % 64 == 0 && height == width / 2;
    }

    /**
     * Decodes a cape PNG, scaling it down to {@link #MAX_CAPE_TEXTURE_WIDTH} if it is wider. Returns null if the
     * image is not a cape texture. The size is read from the header first so that an oversized image is never decoded.
     * Does not touch the render thread: a large PNG takes a moment to decode.
     */
    private static class_1011 decodeCape(byte[] png) throws IOException {
        int[] size = pngSize(png);
        if (size == null || !validCapeSize(size[0], size[1])) {
            return null;
        }
        class_1011 image = class_1011.method_49277(png);
        int width = image.method_4307();
        int height = image.method_4323();
        if (!validCapeSize(width, height)) {
            image.close();
            return null;
        }
        if (width <= MAX_CAPE_TEXTURE_WIDTH) {
            return image;
        }
        class_1011 small = new class_1011(MAX_CAPE_TEXTURE_WIDTH, MAX_CAPE_TEXTURE_WIDTH / 2, false);
        try {
            image.method_4300(0, 0, width, height, small);
            return small;
        } catch (RuntimeException error) {
            small.close();
            throw error;
        } finally {
            image.close();
        }
    }

    public record CapeStatus(boolean published, String message) {
    }

    public record CommunityCape(UUID minecraftUuid, String username, String textureUrl) {
    }

    public static boolean isOrangeClient(UUID uuid) {
        return uuid != null && orangePlayers.contains(uuid);
    }

    /**
     * What the connection to the Orange server is doing, in one short line (for the "Orange Status" HUD): whether the
     * server answers, how many other Orange players are around, and why not if something is wrong.
     */
    public static String statusText() {
        int capes = CAPE_TEXTURES.size();
        return statusLine + (capes == 0 ? "" : " | capes loaded: " + capes);
    }

    /**
     * Called on the client tick. Network work is always performed away from
     * Minecraft's render/tick thread.
     */
    public static void tickPresence(class_310 client) {
        if (client == null || client.field_1724 == null || client.method_1562() == null) {
            // Menus / no world: nobody is listed, and the next world starts a fresh round right away.
            orangePlayers = Set.of();
            lastLookup = Set.of();
            nextHeartbeatAt = 0L;
            nextScanAt = 0L;
            nextEarlyLookupAt = 0L;
            failedRounds = 0;
            presenceHealthy = false;
            statusLine = "waiting for a world";
            if (client != null) {
                warmUpServer();
            }
            return;
        }

        class_320 session = client.method_1548();
        UUID ownUuid = session.method_44717();
        String minecraftToken = session.method_1674();
        if (ownUuid == null || minecraftToken == null || minecraftToken.isBlank() || "0".equals(minecraftToken)) {
            orangePlayers = Set.of();
            statusLine = "no Minecraft sign-in (offline account?)";
            return;
        }

        long now = System.nanoTime();
        if (ROUND_RUNNING.get() || !reached(now, nextScanAt)) {
            return;
        }
        nextScanAt = now + SCAN_INTERVAL_NANOS;

        class_634 networkHandler = client.method_1562();
        Collection<?> listedPlayers = networkHandler.method_31363();
        List<UUID> uuids = new ArrayList<>();
        for (Object value : listedPlayers) {
            if (value instanceof class_640 entry && uuids.size() < 80) {
                UUID uuid = entry.method_2966().id();
                if (uuid != null && !uuids.contains(uuid)) {
                    uuids.add(uuid);
                }
            }
        }
        if (!uuids.contains(ownUuid) && uuids.size() < 80) {
            uuids.add(ownUuid);
        }

        // A round is due on the regular schedule, and early when somebody new shows up in the tab list (so a
        // player who just joined gets the badge and cape within seconds instead of after the next regular round).
        boolean regularRoundDue = reached(now, nextHeartbeatAt);
        boolean newPlayers = reached(now, nextEarlyLookupAt) && !lastLookup.containsAll(uuids);
        if (!regularRoundDue && !newPlayers) {
            return;
        }
        if (!ROUND_RUNNING.compareAndSet(false, true)) {
            return;
        }
        nextEarlyLookupAt = now + EARLY_LOOKUP_GAP_NANOS;
        lastLookup = Set.copyOf(uuids);
        if (!presenceHealthy) {
            statusLine = "connecting to the Orange server...";
        }

        NETWORK.execute(() -> {
            boolean ok = false;
            try {
                ok = presenceRound(minecraftToken, ownUuid, uuids);
            } catch (Exception error) {
                // Server asleep, connection hiccup, ...: the result of the last good round stays in effect, so the
                // badges do not vanish for a moment. The round is repeated after a short pause (see below).
                roundFailed(error);
            } finally {
                long done = System.nanoTime();
                if (ok) {
                    failedRounds = 0;
                    nextHeartbeatAt = done + HEARTBEAT_INTERVAL_NANOS;
                } else {
                    int failures = Math.min(failedRounds + 1, 8);
                    failedRounds = failures;
                    nextHeartbeatAt = done + Math.min(RETRY_MAX_NANOS, RETRY_FIRST_NANOS << (failures - 1));
                }
                ROUND_RUNNING.set(false);
            }
        });
    }

    /**
     * One presence round, on the network thread: announces this client (heartbeat), asks which of the listed
     * players use Orange Client too, and loads the capes of those players.
     *
     * @return false if the heartbeat was refused (the lookup itself still ran), so the round is repeated soon
     * @throws Exception if the server could not be reached or the lookup failed
     */
    private static boolean presenceRound(String minecraftToken, UUID ownUuid, List<UUID> uuids) throws Exception {
        String token = ensureOrangeToken(minecraftToken, ownUuid);

        boolean heartbeatOk = true;
        long sinceHeartbeat = System.nanoTime() - lastHeartbeatOkAt;
        if (lastHeartbeatOkAt == 0L || sinceHeartbeat >= HEARTBEAT_SKIP_NANOS) {
            HttpResponse<String> heartbeat = sendAuthorized(token, "/v1/client/heartbeat", "POST", null, null);
            heartbeatOk = heartbeat.statusCode() >= 200 && heartbeat.statusCode() < 300;
            if (heartbeatOk) {
                lastHeartbeatOkAt = System.nanoTime();
            } else {
                roundFailed(new IOException(describeError(heartbeat)));
            }
        }
        if (uuids.isEmpty()) {
            return heartbeatOk;
        }

        String joined = String.join(",", uuids.stream().map(UUID::toString).toList());
        String encoded = URLEncoder.encode(joined, StandardCharsets.UTF_8);
        HttpResponse<String> response = send(
            HttpRequest.newBuilder(URI.create(API + "/v1/client/presence?uuids=" + encoded))
                .timeout(REQUEST_TIMEOUT)
                .GET()
                .build()
        );
        requireSuccess(response);
        JsonObject json = JsonParser.parseString(response.body()).getAsJsonObject();
        JsonArray online = json.getAsJsonArray("online_uuids");
        Set<UUID> next = new HashSet<>();
        if (online != null) {
            online.forEach(value -> {
                try {
                    next.add(UUID.fromString(value.getAsString()));
                } catch (IllegalArgumentException | UnsupportedOperationException | IllegalStateException ignored) {
                    // Ignore malformed entries rather than breaking the tab list.
                }
            });
        }
        orangePlayers = Set.copyOf(next);

        // Capes are only fetched for players who run Orange Client (plus your own): everybody else cannot have
        // one, and asking the server about every player of a big server only produces "not found" answers.
        for (UUID playerUuid : uuids) {
            boolean own = playerUuid.equals(ownUuid);
            if (own || next.contains(playerUuid)) {
                ensureCapeTexture(playerUuid, own);
            }
        }

        if (heartbeatOk) {
            int others = 0;
            for (UUID id : next) {
                if (!id.equals(ownUuid)) {
                    others++;
                }
            }
            roundSucceeded(uuids.size(), next.size(), others);
        }
        return heartbeatOk;
    }

    /** True once the System.nanoTime() value {@code at} has been reached (0 means "no time set", so: reached). */
    private static boolean reached(long now, long at) {
        return at == 0L || now - at >= 0L;
    }

    /** Wakes the sleeping Orange server while no world is open, without blocking any thread. */
    private static void warmUpServer() {
        long now = System.nanoTime();
        if (!reached(now, nextWarmUpAt)) {
            return;
        }
        nextWarmUpAt = now + WARM_UP_INTERVAL_NANOS;
        try {
            HTTP.sendAsync(
                HttpRequest.newBuilder(URI.create(API + "/health"))
                    .timeout(Duration.ofSeconds(75))
                    .GET()
                    .build(),
                HttpResponse.BodyHandlers.discarding()
            ).exceptionally(error -> null);
        } catch (RuntimeException ignored) {
            // Best effort only.
        }
    }

    private static void roundSucceeded(int listed, int orange, int others) {
        statusLine = "online, " + (others == 0 ? "no other Orange players here"
            : others + (others == 1 ? " other Orange player" : " other Orange players"));
        if (!presenceHealthy) {
            presenceHealthy = true;
            System.out.println(
                "[OrangeClient] Presence: connected, " + orange + " of " + listed + " listed players use Orange Client"
            );
        }
    }

    private static void roundFailed(Throwable error) {
        presenceHealthy = false;
        statusLine = "problem: " + shortReason(error) + " (retrying)";
        long now = System.nanoTime();
        if (!reached(now, nextFailureLogAt)) {
            return;
        }
        nextFailureLogAt = now + FAILURE_LOG_GAP_NANOS;
        Throwable cause = error;
        while (cause.getCause() != null && cause.getCause() != cause) {
            cause = cause.getCause();
        }
        System.out.println(
            "[OrangeClient] Presence: round failed (" + cause.getClass().getSimpleName() + ": " + cause.getMessage()
                + "); keeping the last result and trying again shortly"
        );
    }

    /**
     * Returns the registered dynamic cape texture, or null until it has loaded.
     */
    public static class_2960 capeTexture(UUID playerUuid) {
        return playerUuid == null ? null : CAPE_TEXTURES.get(playerUuid);
    }

    private static void refreshCapeTexture(UUID playerUuid) {
        if (playerUuid == null) {
            return;
        }
        CAPE_REFRESH_AT.remove(playerUuid);
        ensureCapeTexture(playerUuid, true);
    }

    private static byte[] sha256(byte[] data) {
        try {
            return MessageDigest.getInstance("SHA-256").digest(data);
        } catch (NoSuchAlgorithmException error) {
            // Every Java runtime has SHA-256; without it every download is simply treated as changed.
            return null;
        }
    }

    private static void ensureCapeTexture(UUID playerUuid, boolean own) {
        long now = System.nanoTime();
        Long lastCheck = CAPE_REFRESH_AT.get(playerUuid);
        if (lastCheck != null && now - lastCheck < (own ? CAPE_REFRESH_OWN_NANOS : CAPE_REFRESH_NANOS)) {
            return;
        }
        if (!CAPE_LOADING.add(playerUuid)) {
            return;
        }

        NETWORK.execute(() -> {
            try {
                HttpRequest request = HttpRequest.newBuilder(
                    URI.create(API + "/v1/capes/player/" + playerUuid)
                )
                    .timeout(REQUEST_TIMEOUT)
                    .header("Accept", "image/png")
                    .GET()
                    .build();
                HttpResponse<byte[]> response = HTTP.send(request, HttpResponse.BodyHandlers.ofByteArray());
                CAPE_REFRESH_AT.put(playerUuid, System.nanoTime());

                if (response.statusCode() == 404) {
                    CAPE_TEXTURES.remove(playerUuid);
                    CAPE_DIGESTS.remove(playerUuid);
                    return;
                }
                if (response.statusCode() < 200 || response.statusCode() >= 300) {
                    return;
                }

                byte[] png = response.body();
                if (png == null || png.length == 0 || png.length > MAX_CAPE_BYTES) {
                    return;
                }

                // Same PNG as the texture that is already loaded: nothing to decode or upload again.
                byte[] digest = sha256(png);
                byte[] known = CAPE_DIGESTS.get(playerUuid);
                if (digest != null && known != null && Arrays.equals(digest, known) && CAPE_TEXTURES.containsKey(playerUuid)) {
                    return;
                }

                class_310 client = class_310.method_1551();
                if (client == null) {
                    return;
                }
                class_2960 textureId = class_2960.method_60655(
                    "orange",
                    "capes/" + playerUuid.toString().replace("-", "")
                );

                // Decoded here on the network thread; only registering the texture needs the render thread.
                class_1011 image = decodeCape(png);
                if (image == null) {
                    return;
                }
                client.execute(() -> {
                    class_1043 texture = null;
                    try {
                        texture = new class_1043(() -> "Orange cape " + playerUuid, image);
                        client.method_1531().method_4616(textureId, texture);
                        CAPE_TEXTURES.put(playerUuid, textureId);
                        if (digest != null) {
                            CAPE_DIGESTS.put(playerUuid, digest);
                        }
                    } catch (Exception error) {
                        if (texture == null) {
                            image.close();
                        }
                        tracingUnavailable(playerUuid, error);
                    }
                });
            } catch (Exception error) {
                tracingUnavailable(playerUuid, error);
            } finally {
                CAPE_LOADING.remove(playerUuid);
            }
        });
    }

    private static void tracingUnavailable(UUID playerUuid, Exception error) {
        // Keep texture failures isolated to this player; retry after the refresh interval.
        CAPE_REFRESH_AT.put(playerUuid, System.nanoTime());
    }

    public static CompletableFuture<CapeStatus> loadMyCape() {
        return CompletableFuture.supplyAsync(() -> {
            try {
                String token = ensureCurrentSession();
                HttpResponse<String> response = sendAuthorized(token, "/v1/capes/me", "GET", null, null);
                requireSuccess(response);
                JsonObject json = JsonParser.parseString(response.body()).getAsJsonObject();
                boolean published = json.has("published") && json.get("published").getAsBoolean();
                return new CapeStatus(published, published ? "Du hast bereits ein Cape veröffentlicht." : "Noch kein Cape veröffentlicht.");
            } catch (Exception error) {
                throw new CompletionException(friendly(error));
            }
        }, NETWORK);
    }

    /** Downloads the current account's published PNG so it can be edited in place. */
    public static CompletableFuture<byte[]> loadMyCapePng() {
        return CompletableFuture.supplyAsync(() -> {
            try {
                String token = ensureCurrentSession();
                HttpResponse<String> response = sendAuthorized(token, "/v1/capes/me", "GET", null, null);
                requireSuccess(response);
                JsonObject json = JsonParser.parseString(response.body()).getAsJsonObject();
                if (!json.has("published") || !json.get("published").getAsBoolean()
                    || !json.has("texture_url") || json.get("texture_url").isJsonNull()) {
                    return null;
                }
                return downloadCapeTexture(json.get("texture_url").getAsString());
            } catch (Exception error) {
                throw new CompletionException(friendly(error));
            }
        }, NETWORK);
    }

    /** Returns the newest public Orange capes, limited by the server to a safe page size. */
    public static CompletableFuture<List<CommunityCape>> loadCommunityCapes() {
        return CompletableFuture.supplyAsync(() -> {
            try {
                HttpRequest request = HttpRequest.newBuilder(URI.create(API + "/v1/capes"))
                    .timeout(REQUEST_TIMEOUT)
                    .header("Accept", "application/json")
                    .GET()
                    .build();
                HttpResponse<String> response = send(request);
                requireSuccess(response);
                JsonArray array = JsonParser.parseString(response.body()).getAsJsonObject().getAsJsonArray("capes");
                List<CommunityCape> result = new ArrayList<>();
                if (array != null) {
                    for (int i = 0; i < array.size(); i++) {
                        try {
                            JsonObject item = array.get(i).getAsJsonObject();
                            UUID uuid = UUID.fromString(item.get("minecraft_uuid").getAsString());
                            String username = item.get("username").getAsString();
                            String textureUrl = item.get("texture_url").getAsString();
                            result.add(new CommunityCape(uuid, username, textureUrl));
                        } catch (RuntimeException ignored) {
                            // Ignore malformed list entries without losing the remaining capes.
                        }
                    }
                }
                return List.copyOf(result);
            } catch (Exception error) {
                throw new CompletionException(friendly(error));
            }
        }, NETWORK);
    }

    /** Downloads a selected community cape as a PNG template. */
    public static CompletableFuture<byte[]> loadCommunityCape(CommunityCape cape) {
        return CompletableFuture.supplyAsync(() -> {
            try {
                if (cape == null) {
                    throw new IllegalArgumentException("Kein Community-Cape ausgewählt.");
                }
                return downloadCapeTexture(cape.textureUrl());
            } catch (Exception error) {
                throw new CompletionException(friendly(error));
            }
        }, NETWORK);
    }

    public static CompletableFuture<String> publishCape(byte[] png) {
        return CompletableFuture.supplyAsync(() -> {
            try {
                if (png == null || png.length == 0 || png.length > MAX_CAPE_BYTES) {
                    throw new IllegalArgumentException("Das PNG muss kleiner als 16 MiB sein.");
                }
                String token = ensureCurrentSession();
                HttpResponse<String> response = sendAuthorized(token, "/v1/capes/me", "PUT", "image/png", png);
                requireSuccess(response);
                refreshCapeTexture(tokenForMinecraftUuid);
                return "Cape veröffentlicht! Dein neues Cape ersetzt dein bisheriges Cape.";
            } catch (Exception error) {
                throw new CompletionException(friendly(error));
            }
        }, NETWORK);
    }

    public static CompletableFuture<String> deleteMyCape() {
        return CompletableFuture.supplyAsync(() -> {
            try {
                String token = ensureCurrentSession();
                HttpResponse<String> response = sendAuthorized(token, "/v1/capes/me", "DELETE", null, null);
                requireSuccess(response);
                UUID ownUuid = tokenForMinecraftUuid;
                if (ownUuid != null) {
                    CAPE_TEXTURES.remove(ownUuid);
                    CAPE_DIGESTS.remove(ownUuid);
                    CAPE_REFRESH_AT.remove(ownUuid);
                }
                return "Dein Cape wurde entfernt.";
            } catch (Exception error) {
                throw new CompletionException(friendly(error));
            }
        }, NETWORK);
    }

    private static String ensureCurrentSession() throws Exception {
        class_310 client = class_310.method_1551();
        if (client == null) {
            throw new IllegalStateException("Minecraft ist noch nicht bereit.");
        }
        class_320 session = client.method_1548();
        UUID uuid = session.method_44717();
        String minecraftToken = session.method_1674();
        if (uuid == null || minecraftToken == null || minecraftToken.isBlank() || "0".equals(minecraftToken)) {
            throw new IllegalStateException("Bitte melde dich mit einem Microsoft-Minecraft-Konto an.");
        }
        return ensureOrangeToken(minecraftToken, uuid);
    }

    private static synchronized String ensureOrangeToken(String minecraftToken, UUID minecraftUuid) throws Exception {
        if (orangeAccessToken != null && minecraftUuid.equals(tokenForMinecraftUuid)) {
            return orangeAccessToken;
        }

        HttpRequest request = HttpRequest.newBuilder(URI.create(API + "/v1/auth/minecraft"))
            .timeout(REQUEST_TIMEOUT)
            .header("Authorization", "Bearer " + minecraftToken)
            .POST(HttpRequest.BodyPublishers.noBody())
            .build();

        HttpResponse<String> response = send(request);
        requireSuccess(response);
        JsonObject json = JsonParser.parseString(response.body()).getAsJsonObject();
        String token = json.get("access_token").getAsString();
        if (token.isBlank()) {
            throw new IOException("Der Orange-Server hat kein gültiges Sitzungstoken geliefert.");
        }

        // Keep only the Orange bearer token in memory. The Minecraft token is not retained.
        tokenForMinecraftUuid = minecraftUuid;
        orangeAccessToken = token;
        return token;
    }

    private static HttpResponse<String> sendAuthorized(
        String token,
        String path,
        String method,
        String contentType,
        byte[] body
    ) throws Exception {
        HttpResponse<String> response = send(buildAuthorizedRequest(token, path, method, contentType, body));
        if (response.statusCode() != 401) {
            return response;
        }

        // Orange bearer sessions expire. Re-exchange the live Minecraft token once,
        // keeping the Minecraft token in memory only for this HTTPS request.
        synchronized (CapeService.class) {
            if (token.equals(orangeAccessToken)) {
                orangeAccessToken = null;
                tokenForMinecraftUuid = null;
            }
        }
        String refreshedToken = ensureCurrentSession();
        if (refreshedToken.equals(token)) {
            return response;
        }
        return send(buildAuthorizedRequest(refreshedToken, path, method, contentType, body));
    }

    private static HttpRequest buildAuthorizedRequest(
        String token,
        String path,
        String method,
        String contentType,
        byte[] body
    ) {
        HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(API + path))
            .timeout(REQUEST_TIMEOUT)
            .header("Authorization", "Bearer " + token);

        if (contentType != null) {
            builder.header("Content-Type", contentType);
        }

        HttpRequest.BodyPublisher publisher = body == null
            ? HttpRequest.BodyPublishers.noBody()
            : HttpRequest.BodyPublishers.ofByteArray(body);

        return builder.method(method, publisher).build();
    }

    private static HttpResponse<String> send(HttpRequest request) throws IOException, InterruptedException {
        return HTTP.send(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }

    private static byte[] downloadCapeTexture(String texturePath) throws IOException, InterruptedException {
        if (texturePath == null || texturePath.isBlank()) {
            throw new IOException("Für dieses Cape ist keine Textur-Adresse vorhanden.");
        }
        URI textureUri = texturePath.startsWith("https://") || texturePath.startsWith("http://")
            ? URI.create(texturePath)
            : URI.create(API + (texturePath.startsWith("/") ? texturePath : "/" + texturePath));
        HttpRequest request = HttpRequest.newBuilder(textureUri)
            .timeout(REQUEST_TIMEOUT)
            .header("Accept", "image/png")
            .GET()
            .build();
        HttpResponse<byte[]> response = HTTP.send(request, HttpResponse.BodyHandlers.ofByteArray());
        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IOException("Cape-Server antwortet mit HTTP " + response.statusCode() + ".");
        }
        byte[] png = response.body();
        if (png == null || png.length == 0 || png.length > MAX_CAPE_BYTES) {
            throw new IOException("Die heruntergeladene Cape-PNG ist ungültig oder zu groß.");
        }
        return png;
    }

    private static void requireSuccess(HttpResponse<String> response) throws IOException {
        if (response.statusCode() >= 200 && response.statusCode() < 300) {
            return;
        }
        throw new IOException(describeError(response));
    }

    /** The server's own error text if it sent one, otherwise the HTTP status. */
    private static String describeError(HttpResponse<String> response) {
        String message = "Orange-Server antwortet mit HTTP " + response.statusCode() + ".";
        try {
            JsonObject json = JsonParser.parseString(response.body()).getAsJsonObject();
            if (json.has("error")) {
                message = json.get("error").getAsString();
            }
        } catch (RuntimeException ignored) {
            // Keep the HTTP status message for a non-JSON response.
        }
        return message;
    }

    /** A few words that say what went wrong, for the status line. */
    private static String shortReason(Throwable error) {
        Throwable cause = error;
        while (cause.getCause() != null && cause.getCause() != cause) {
            cause = cause.getCause();
        }
        if (cause instanceof java.net.http.HttpTimeoutException) {
            return "no answer yet, the free server is probably waking up";
        }
        if (cause instanceof java.net.ConnectException || cause instanceof java.net.UnknownHostException) {
            return "no connection to the server";
        }
        String message = cause.getMessage();
        if (message == null || message.isBlank()) {
            if (cause instanceof java.io.IOException) {
                return "the connection to the server was interrupted";
            }
            return cause.getClass().getSimpleName();
        }
        return message.length() > 80 ? message.substring(0, 80) + "..." : message;
    }

    private static RuntimeException friendly(Exception error) {
        Throwable cause = error;
        while (cause.getCause() != null) {
            cause = cause.getCause();
        }
        String message = cause.getMessage();
        if (message == null || message.isBlank()) {
            message = "Orange-Server ist gerade nicht erreichbar.";
        }
        return new RuntimeException(message, cause);
    }
}
