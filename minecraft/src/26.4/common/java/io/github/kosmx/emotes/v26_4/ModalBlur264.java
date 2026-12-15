package io.github.kosmx.emotes.v26_4;

import com.mojang.blaze3d.pipeline.RenderPipeline;
import com.mojang.renderpearl.api.pipeline.BindGroupLayout;
import com.mojang.renderpearl.api.pipeline.ColorTargetState;
import com.mojang.renderpearl.api.pipeline.PrimitiveTopology;
import com.mojang.renderpearl.api.pipeline.UniformType;
import io.github.kosmx.emotes.arch.gui.blur.ModalBlur;
import net.minecraft.client.renderer.pipeline.RenderPipelines;

public final class ModalBlur264 {
    public static final RenderPipeline PIPELINE = RenderPipeline.builder(RenderPipelines.GLOBALS_SNIPPET)
            .withPrimitiveTopology(PrimitiveTopology.TRIANGLES)
            .withVertexShader("core/screentriangle")
            .withFragmentShader(ModalBlur.SHADER)
            .withLocation(ModalBlur.PIPELINE_ID)
            .withBindGroupLayout(BindGroupLayout.builder()
                    .withUniform("InSampler", UniformType.COMBINED_IMAGE_SAMPLER)
                    .withUniform("SamplerInfo", UniformType.UNIFORM_BUFFER)
                    .withUniform("BlurConfig", UniformType.UNIFORM_BUFFER)
                    .build()
            )
            .withColorTargetState(ColorTargetState.DEFAULT)
            .build();

    private ModalBlur264() {
    }
}
