package io.github.kosmx.emotes.arch.library;

import com.google.common.cache.CacheBuilder;
import com.google.common.cache.CacheLoader;
import com.google.common.cache.LoadingCache;
import com.mojang.authlib.exceptions.*;
import com.zigythebird.playeranimcore.animation.Animation;
import io.github.kosmx.emotes.EmotecraftModPlatform;
import io.github.kosmx.emotes.PlatformTools;
import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.common.CommonData;
import io.github.kosmx.emotes.common.network.EmotePacket;
import io.github.kosmx.emotes.mc.WebsiteLinks;
import io.github.kosmx.emotes.server.serializer.UniversalEmoteSerializer;
import net.minecraft.SharedConstants;
import net.minecraft.client.Minecraft;
import net.minecraft.client.User;
import net.minecraft.client.resources.language.I18n;
import org.jspecify.annotations.NonNull;
import org.jspecify.annotations.Nullable;
import org.redlance.emotecraftlibrary.sdk.EmoteLibraryClient;
import org.redlance.emotecraftlibrary.sdk.EmoteLibraryException;
import org.redlance.emotecraftlibrary.sdk.JoinServer;

import java.net.URI;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.Executors;
import java.util.function.Function;

public final class EmoteLibrary implements JoinServer {
    private static final Executor EXECUTOR = Executors.newCachedThreadPool(Thread.ofVirtual()
            .name("emotecraft-library-", 0)
            .factory()
    );

    public static final LoadingCache<UUID, CompletableFuture<Animation>> ANIMATION_CACHE = CacheBuilder.newBuilder()
            .maximumSize(1024)
            .build(new CacheLoader<>() {
                @Override
                public @NonNull CompletableFuture<Animation> load(@NonNull UUID key) {
                    return EmoteLibrary.executeAuthorized(client -> client.getBinary(key, EmotePacket.defaultVersions))
                            .thenApply(is ->
                                    UniversalEmoteSerializer.readData(is, "emote.emotecraft").values().iterator().next()
                            )
                            .whenComplete((_, throwable) -> {
                                // Don't let a transient failure stay cached forever — evict so the next request retries.
                                if (throwable != null) ANIMATION_CACHE.invalidate(key);
                            });
                }
            });

    private static final EmoteLibraryClient EMOTE_LIBRARY_CLIENT = new EmoteLibraryClient(WebsiteLinks.WEBSITE.toString(), String.format("%s/%s (%s; mc%s)",
            CommonData.MOD_NAME, EmotecraftModPlatform.INSTANCE.getModVersion(CommonData.MOD_ID), EmotecraftModPlatform.INSTANCE.getPlatformName(), SharedConstants.getCurrentVersion().name()
    ), () -> Minecraft.getInstance().getLanguageManager().getSelected().replace('_', '-'));

    private static final EmoteLibrary JOIN_SERVER = new EmoteLibrary();

    private static @Nullable CompletableFuture<Void> lastSignIn; // one sign-in at a time

    private EmoteLibrary() {}

    public static <R> CompletableFuture<R> executeAuthorized(Function<EmoteLibraryClient, R> request) {
        return CompletableFuture.supplyAsync(() -> request.apply(EMOTE_LIBRARY_CLIENT), EXECUTOR)
                .exceptionallyCompose(throwable -> {
                    throwable = unwrap(throwable);
                    if (throwable instanceof EmoteLibraryException.SessionExpired || throwable instanceof EmoteLibraryException.NotAuthorized || throwable instanceof EmoteLibraryException.AuthFailed) {
                        return CompletableFuture.runAsync(() -> {
                            if (PlatformTools.getConfig().cloudLibraryStatus.get() != LibraryStatus.ENABLED) {
                                throw new EmoteLibraryException("EmoteLibrary not enabled!");
                            }
                            signIn().join();
                        }, EXECUTOR).thenApply((_) -> request.apply(EMOTE_LIBRARY_CLIENT)).whenComplete((_, th) -> {
                            if (th != null) CommonData.LOGGER.warn("Failed to send emotecraft library request!", th);
                        });
                    }
                    CommonData.LOGGER.warn("Failed to send emotecraft library request!", throwable);
                    throw new CompletionException(throwable);
                });
    }

    /** The library page of an emote downloaded from it, see {@link EmoteLibraryClient#isLibraryEmote}. */
    public static URI emotePage(UUID animationUuid) {
        return URI.create(EMOTE_LIBRARY_CLIENT.getEmotePageUrl(animationUuid));
    }

    /** Account token for other redlance services; signs in once for it, library terms accepted or not. */
    public static synchronized CompletableFuture<@Nullable String> getAccountToken() {
        String token = EMOTE_LIBRARY_CLIENT.getAccountToken();
        if (token != null || lastSignIn != null && lastSignIn.isDone()) return CompletableFuture.completedFuture(token);
        return tokenAfter(signIn()); // the first sign-in, or the one on the way
    }

    /** Signs in for another token after a service turned {@code refused} down, unless one came since. */
    public static synchronized CompletableFuture<@Nullable String> renewAccountToken(String refused) {
        String token = EMOTE_LIBRARY_CLIENT.getAccountToken();
        boolean signingIn = lastSignIn != null && !lastSignIn.isDone();
        if (!signingIn && token != null && !token.equals(refused)) return CompletableFuture.completedFuture(token);
        return tokenAfter(signIn());
    }

    /** Signs in, or joins the sign-in on the way: two at once would take the account's Mojang session from each other. */
    private static synchronized CompletableFuture<Void> signIn() {
        if (lastSignIn == null || lastSignIn.isDone()) {
            lastSignIn = CompletableFuture.runAsync(() -> EMOTE_LIBRARY_CLIENT.authorizeJava(JOIN_SERVER), EXECUTOR);
        }
        return lastSignIn;
    }

    private static CompletableFuture<@Nullable String> tokenAfter(CompletableFuture<Void> signIn) {
        return signIn.handle((_, throwable) -> {
            // An unlinked account gets no library session, but its token comes with the answer all the same
            if (throwable != null && !(unwrap(throwable) instanceof EmoteLibraryException.AccountNotLinked)) {
                CommonData.LOGGER.warn("Failed to get the EmotecraftLibrary account token!", unwrap(throwable));
            }
            return EMOTE_LIBRARY_CLIENT.getAccountToken();
        });
    }

    /** Closes a stream opened through the client, logging a failure instead of throwing it. */
    public static void close(AutoCloseable closeable) {
        if (closeable == null) return; // it never opened
        try {
            closeable.close();
        } catch (Exception e) {
            CommonData.LOGGER.warn("Failed to close EmotecraftLibrary connection!", e);
        }
    }

    /** Peels the {@link CompletionException} wrappers off a future's failure to reach the real cause (e.g. an SDK error). */
    static Throwable unwrap(Throwable throwable) {
        while (throwable instanceof CompletionException && throwable.getCause() != null) {
            throwable = throwable.getCause();
        }
        return throwable;
    }

    static {
        Runtime.getRuntime().addShutdownHook(new Thread(EMOTE_LIBRARY_CLIENT::close, "emote-library-shoutdown-hook"));
    }

    @Override
    public String join(String serverId) {
        try {
            Minecraft mc = Minecraft.getInstance();
            User user = mc.getUser();
            McVersionCompat.INSTANCE.joinServer(mc, user.getProfileId(), user.getAccessToken(), serverId);
            return user.getName();
        } catch (AuthenticationUnavailableException e) {
            throw reason(e, I18n.get("disconnect.loginFailedInfo.serversUnavailable"));
        } catch (InvalidCredentialsException e) {
            throw reason(e, I18n.get("disconnect.loginFailedInfo.invalidSession"));
        } catch (InsufficientPrivilegesException e) {
            throw reason(e, I18n.get("disconnect.loginFailedInfo.insufficientPrivileges"));
        } catch (UserBannedException | ForcedUsernameChangeException e) {
            throw reason(e, I18n.get("disconnect.loginFailedInfo.userBanned"));
        } catch (AuthenticationException e) {
            throw reason(e, EmoteLibraryException.reason(e));
        }
    }

    private static EmoteLibraryException.AuthFailed reason(Throwable th, String reason) {
        return new EmoteLibraryException.AuthFailed(I18n.get("disconnect.loginFailedInfo", reason), th);
    }
}
