pluginManagement {
    repositories {
        maven("https://repo.redlance.org/public")
        maven("https://maven.msrandom.net/repository/cloche")
        maven("https://maven.msrandom.net/repository/root")
        maven("https://maven.fabricmc.net/")
        maven("https://maven.wagyourtail.xyz/releases")
        maven("https://maven.wagyourtail.xyz/snapshots")
        gradlePluginPortal()
    }
}

rootProject.name = "emotecraft"

include("emotesAPI")
include("emotesServer")
include("emotesAssets")
include("emotesMc")

// Minecraft mod
include("minecraft")

// Paper plugin
include("paper")

// Geyser ext
include("geyser")
