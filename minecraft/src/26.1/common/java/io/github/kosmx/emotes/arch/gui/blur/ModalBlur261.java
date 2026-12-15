package io.github.kosmx.emotes.arch.gui.blur;

import com.mojang.blaze3d.pipeline.ColorTargetState;
import com.mojang.blaze3d.pipeline.RenderPipeline;
import com.mojang.blaze3d.shaders.UniformType;
import net.minecraft.client.renderer.RenderPipelines;

public final class ModalBlur261 {
    public static final RenderPipeline PIPELINE = RenderPipeline.builder(RenderPipelines.POST_PROCESSING_SNIPPET)
            .withVertexShader("core/screenquad")
            .withFragmentShader(ModalBlur.SHADER_PRE263)
            .withLocation(ModalBlur.PIPELINE_ID)
            .withSampler("InSampler")
            .withUniform("SamplerInfo", UniformType.UNIFORM_BUFFER)
            .withUniform("BlurConfig", UniformType.UNIFORM_BUFFER)
            .withColorTargetState(ColorTargetState.DEFAULT)
            .build();

    private ModalBlur261() {
    }
}
