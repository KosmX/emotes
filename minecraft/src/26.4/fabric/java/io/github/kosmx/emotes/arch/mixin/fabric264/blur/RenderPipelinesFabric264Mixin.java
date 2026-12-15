package io.github.kosmx.emotes.arch.mixin.fabric264.blur;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import com.mojang.blaze3d.pipeline.PipelineCache;
import io.github.kosmx.emotes.v26_4.ModalBlur264;
import net.minecraft.client.renderer.RenderPassLayouts;
import net.minecraft.client.renderer.pipeline.RenderPipelines;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

import java.util.stream.Stream;

@Mixin(RenderPipelines.class)
public abstract class RenderPipelinesFabric264Mixin {
    // Fabric API 26.4 has no render pipeline registry, and RenderPipelines.<clinit> seals STATIC_PIPELINES_TO_PRECOMPILE at class load
    @ModifyReturnValue(method = "staticPipelinesToPrecompile", at = @At("RETURN"))
    private static Stream<PipelineCache.Key> emotecraft$registerModalBlur(Stream<PipelineCache.Key> original) {
        return Stream.concat(original, Stream.of(new PipelineCache.Key(ModalBlur264.PIPELINE, RenderPassLayouts.COLOR_ONLY.subpass(0))));
    }
}
