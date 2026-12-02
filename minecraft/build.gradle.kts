import me.modmuss50.mpp.ReleaseType
import org.redlance.graft.excludeMinecraftLibs

plugins {
    alias(libs.plugins.graft)
    alias(libs.plugins.mpp)
    alias(libs.plugins.machete)
}

val commonModule = configurations.register("commonModule") {
    isTransitive = false
}.get()

dependencies {
    commonModule(project(":emotesAssets"))
    commonModule(project(":emotesAPI"))
    commonModule(project(":emotesServer"))
    commonModule(graft.graftLibrary(":emotesMc"))

    testImplementation(platform(libs.junit.bom))
    testImplementation("org.junit.jupiter:junit-jupiter-api")
    testRuntimeOnly("org.junit.jupiter:junit-jupiter-engine")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

graft {
    modId = "emotecraft"
    expand("description" to project["mod_description"])

    common {
        accessWideners.from(file("src/main/resources/emotes.classtweaker"))
        mixins.from(file("src/main/resources/emotecraft-arch.mixins.json"))

        dependencies {
            compileOnly("org.jetbrains:annotations:26.0.2")
            implementation(project(":emotesAssets"))
            implementation(project(":emotesAPI")) { excludeMinecraftLibs() }
            implementation(project(":emotesServer")) { excludeMinecraftLibs() }
            api(graftLibrary(":emotesMc")) { excludeMinecraftLibs() }

            api(libs.playeranimlib.core) { excludeMinecraftLibs() }
            modApi(libs.playeranimlib.minecraft) { excludeMinecraftLibs() }
            implementation(libs.concentus) { isTransitive = false }
            implementation(libs.redlanceemotes.sdk) { excludeMinecraftLibs() }
            implementation(libs.platformtools.common) { isTransitive = false }
            implementation(libs.platformtools.referer) { isTransitive = false }
        }

        includes {
            include(libs.concentus) { isTransitive = false }
            include(libs.redlanceemotes.sdk)
            include(libs.platformtools.common) { isTransitive = false }
            include(libs.platformtools.referer) { isTransitive = false }
        }
    }

    fabric {
        dependencies {
            modCompileOnly("com.blamejared.searchables:Searchables-fabric-26.2:${libs.versions.searchables.get()}") {
                isTransitive = false
            }
            modLocalRuntime("org.redlance.dima_dencep.mods:TranslationFallbacksFabric:${libs.versions.translationfallbacks.get()}")
        }

        includes {
            include("org.redlance.dima_dencep.mods:TranslationFallbacksFabric:${libs.versions.translationfallbacks.get()}")
        }
    }

    neoforge {
        mixins.from(file("src/neoforge/resources/emotecraft-neo.mixins.json"))

        dependencies {
            modCompileOnly("com.blamejared.searchables:Searchables-neoforge-26.2:${libs.versions.searchables.get()}") {
                isTransitive = false
            }
            modLocalRuntime("org.redlance.dima_dencep.mods:TranslationFallbacksNeo:${libs.versions.translationfallbacks.get()}")
        }

        includes {
            include("org.redlance.dima_dencep.mods:TranslationFallbacksNeo:${libs.versions.translationfallbacks.get()}")
        }
    }

    val pre263 = shared("pre263")
    val mc262Plus = shared("mc262Plus") {
        mixins.from(file("src/mc262Plus/resources/emotecraft-26_2_plus.mixins.json"))
    }
    val mc262PlusFabric = shared("mc262PlusFabric", "src/mc262Plus/fabric") {}

    version(libs.versions.minecraft.get()) {
        dependsOn(mc262Plus)
        expand(
            "playeranimlib_min" to "1.2.10",
            "neoforge_min" to "26.3.0.3-beta",
        )

        fabric {
            loaderVersion(libs.versions.fabricloader)
            fabricApi(libs.versions.fabricapi)
            cloche { dependsOn(mc262PlusFabric.target) }

            dependencies {
                modImplementation("com.terraformersmc:modmenu:${libs.versions.modmenu.get()}") {
                    exclude(group = "net.fabricmc.fabric-api")
                    exclude(module = "fabric-loader")
                }
            }
        }

        neoforge {
            loaderVersion(libs.versions.neoforge)
        }
    }

    version(libs.versions.minecraft262.get()) {
        dependsOn(pre263, mc262Plus)
        expand(
            "playeranimlib_min" to "1.2.10",
            "neoforge_min" to "26.2.0.88",
        )

        fabric {
            loaderVersion(libs.versions.fabricloader)
            fabricApi(libs.versions.fabricapi262)
            cloche { dependsOn(mc262PlusFabric.target) }

            dependencies {
                modImplementation("com.terraformersmc:modmenu:${libs.versions.modmenu262.get()}") {
                    exclude(group = "net.fabricmc.fabric-api")
                    exclude(module = "fabric-loader")
                }
            }
        }

        neoforge {
            loaderVersion(libs.versions.neoforge262)
        }
    }

    version(libs.versions.minecraft261.get()) {
        dependsOn(pre263)
        expand(
            "playeranimlib_min" to "1.2.10",
            "neoforge_min" to "26.1.0.19-beta",
        )

        common {
            mixins.from(file("src/26.1/common/resources/emotecraft-26_1.mixins.json"))
        }

        fabric {
            loaderVersion(libs.versions.fabricloader)
            fabricApi(libs.versions.fabricapi261)

            dependencies {
                modImplementation("com.terraformersmc:modmenu:${libs.versions.modmenu261.get()}") {
                    exclude(group = "net.fabricmc.fabric-api")
                    exclude(module = "fabric-loader")
                }
            }
        }

        neoforge {
            loaderVersion(libs.versions.neoforge261)
        }
    }

    combine("universal") {
        fromAllTargets()
        bundle(commonModule)
        archiveBaseName = "${project["archives_base_name"]}-for-MC${libs.versions.minecraft261.get()}-${libs.versions.minecraft.get()}"

        fabricDepends(
            "minecraft" to ">=${libs.versions.minecraft261.get()}",
            "player_animation_library" to ">=1.2.10",
        )
        neoforgeDepends(
            "minecraft" to "[${libs.versions.minecraft261.get()},)",
            "neoforge" to "[26.1.0.19-beta,)",
            "player_animation_library" to "[1.2.10,)",
        )
    }

    junitTests("${libs.versions.minecraft.get()}:fabric")
}

val universal = graft.combined("universal")

publishMods {
    modLoaders.add("fabric")
    modLoaders.add("neoforge")

    file.set(universal.output)

    type = ReleaseType.of(releaseType)
    changelog = changes
    dryRun = gradle.startParameter.isDryRun

    github {
        accessToken = providers.environmentVariable("GH_TOKEN")
        parent(rootProject.tasks.named("publishGithub"))
    }

    modrinth {
        announcementTitle = "Modrinth (Fabric/NeoForge)"
        accessToken = providers.environmentVariable("MODRINTH_TOKEN")
        projectId = providers.gradleProperty("modrinth_id")
        minecraftVersions.addAll(release_minecraft_versions)
        version = "$mod_version+mc${libs.versions.minecraft261.get()}-${libs.versions.minecraft.get()}"
        displayName = "Emotecraft $mod_version for ${removePreRc(libs.versions.minecraft261.get())}-${removePreRc(libs.versions.minecraft.get())}"
        environment = CLIENT_OR_SERVER_PREFERS_BOTH

        requires("player-animation-library")
        optional("bendable-cuboids")
        optional("searchables")
    }

    curseforge("curseforgeFabric") {
        announcementTitle = "CurseForge (Fabric/NeoForge)"
        accessToken = providers.environmentVariable("CURSEFORGE_TOKEN")
        changelogType = "markdown"
        displayName = "Emotecraft $mod_version for ${removePreRc(libs.versions.minecraft261.get())}-${removePreRc(libs.versions.minecraft.get())}"
        minecraftVersions.addAll(curseforge_minecraft_versions)

        javaVersions.add(project.java_version)
        client = true
        server = true

        projectId = providers.gradleProperty("curseforge_id_fabric")
        projectSlug = providers.gradleProperty("curseforge_slug_fabric")

        requires("player-animation-library")
        optional("bendable-cuboids")
        optional("searchables")
    }
}

publishing {
    publications {
        register<MavenPublication>("minecraft") {
            from(components["java"])
            withCustomPom("minecraft", "Minecraft Emotecraft mod")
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
