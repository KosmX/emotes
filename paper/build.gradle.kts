import me.modmuss50.mpp.ReleaseType

plugins {
    java
    alias(libs.plugins.paperweight)
    alias(libs.plugins.runpaper)
    `maven-publish`
    alias(libs.plugins.shadow)
    alias(libs.plugins.mpp)
    alias(libs.plugins.hpp)
}

base.archivesName = "${project["archives_base_name"]}-${name}-for-MC${libs.versions.minecraft261.get()}-${libs.versions.minecraft.get()}"
version = mod_version

val compileApi = configurations.register("compileApi").get()
configurations.api.configure { extendsFrom(compileApi) }

dependencies {
    paperweight.paperDevBundle("${libs.versions.minecraft.get()}+")

    compileApi(project(":emotesAssets"))
    compileApi(project(":emotesMc")) {
        capabilities {
            requireCapability("io.github.kosmx.emotes:emotesMc-lib")
        }
    }

    compileApi(libs.commonutils.reflect) {
        isTransitive = false
    }
}

tasks.runServer {
    minecraftVersion(libs.versions.minecraft.get())
}

tasks.processResources {
    inputs.property("version", version)
    inputs.property("description", project["mod_description"])
    inputs.property("mcversion", libs.versions.minecraft261.get())

    filesMatching("paper-plugin.yml") {
        expand("version" to version, "description" to project["mod_description"], "mcversion" to libs.versions.minecraft261.get())
    }
}

tasks.shadowJar {
    configurations = listOf(compileApi)
    archiveClassifier.set("")

    relocate("org.redlance.mocha", "io.github.kosmx.emotes.bukkit.lib.mochafloats")
    relocate("org.concentus", "io.github.kosmx.emotes.bukkit.lib.concentus")

    // Services
    filesMatching("META-INF/services/**") {
        duplicatesStrategy = DuplicatesStrategy.INCLUDE
    }
    mergeServiceFiles()
}

tasks.jar {
    archiveClassifier.set("dev")
}

tasks.assemble {
    dependsOn(tasks.shadowJar)
}

java {
    withSourcesJar()
}

shadow {
    addShadowVariantIntoJavaComponent = false
}

publishing {
    publications {
        register<MavenPublication>("mavenJava") {
            artifactId = "emotesBukkit"
            from(components["java"])
            withCustomPom("emotesBukkit", "Minecraft Emotecraft Paper plugin")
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

publishMods {
    modLoaders.add("paper")
    modLoaders.add("folia")
    file.set(tasks.shadowJar.get().archiveFile)
    type = ReleaseType.of(releaseType)
    changelog = changes
    dryRun = gradle.startParameter.isDryRun

    github {
        accessToken = providers.environmentVariable("GH_TOKEN")
        parent(rootProject.tasks.named("publishGithub"))
    }

    modrinth {
        announcementTitle = "Modrinth (Paper)"
        accessToken = providers.environmentVariable("MODRINTH_TOKEN")
        projectId = providers.gradleProperty("modrinth_id")
        minecraftVersions.addAll(release_minecraft_versions)
        displayName = "Emotecraft $mod_version for Paper"
        version = "$mod_version-paper"
        environment = SERVER_ONLY
    }
}

tasks.getByName("publishMods").dependsOn("publishPluginPublicationToHangar")

hangarPublish.publications.register("plugin") {
    version = mod_version
    channel = when (releaseType) { // convert to set channel names
        "stable" -> "Release"
        "beta" -> "Beta"
        else -> "Alpha"
    }
    id = providers.gradleProperty("hangar_id")
    apiKey = providers.environmentVariable("HANGAR_TOKEN")
    changelog = changes
    platforms.register("PAPER") {
        jar = tasks.shadowJar.flatMap { it.archiveFile }
        platformVersions = if (ENV["HANGAR_SKIP_LATEST"].toBoolean() && release_minecraft_versions.size > 1) {
            release_minecraft_versions.dropLast(1)
        } else {
            release_minecraft_versions
        }
    }
}
