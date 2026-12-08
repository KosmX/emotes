import org.redlance.graft.excludeMinecraftLibs

plugins {
    alias(libs.plugins.graft)
    `maven-publish`
}

graft {
    vanillaLibrary {
        modId = "emotesmc"
        minecraftVersion = libs.versions.minecraft261
        fabricLoaderVersion = libs.versions.fabricloader

        compileOnly("org.jetbrains:annotations:26.0.2")
        api(project(":emotesServer")) {
            exclude(group = "org.jetbrains", module = "annotations")
            excludeMinecraftLibs()
        }
    }
}

publishing {
    publications {
        register<MavenPublication>("emotesMc") {
            from(components["java"])
            withCustomPom("emotesMc", "Emotecraft common serverside Minecraft code")
        }
    }

    repositories {
        if (shouldPublishMaven) {
            kosmxRepo(project)
        } else {
            mavenLocal()
        }
    }
}
