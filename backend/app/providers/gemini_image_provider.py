"""
Google Gemini 图像生成 Provider。
使用 google-generativeai SDK 调用 Imagen / Gemini 图像生成。
"""

from __future__ import annotations

import base64
import os
import tempfile

from app.providers.base import BaseImageProvider
from app.schemas.provider import ImageGenerationRequest, ImageGenerationResult
from app.core.config import settings


class GeminiImageProvider(BaseImageProvider):
    """
    Gemini / Imagen 图像生成 Provider。

    支持模型:
      - imagen-3.0-generate-002  (Imagen 3)
      - gemini-2.0-flash-exp     (Gemini native image gen)

    配置（.env）:
      GEMINI_API_KEY=AIza...
      GEMINI_IMAGE_MODEL=imagen-3.0-generate-002
      GEMINI_IMAGE_BASE_URL=  # 可选代理
    """

    def __init__(self, config: dict | None = None):
        super().__init__("gemini_image", config)
        self.api_key = settings.GEMINI_API_KEY
        self.model = settings.GEMINI_IMAGE_MODEL or "imagen-3.0-generate-002"
        self.base_url = settings.GEMINI_IMAGE_BASE_URL or ""

    def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResult:
        if not self.api_key:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_auth_error",
                error_message="GEMINI_API_KEY 未配置"
            )

        try:
            import google.generativeai as genai
        except ImportError:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_unknown_error",
                error_message="请先安装 SDK: pip install google-generativeai"
            )

        try:
            genai.configure(api_key=self.api_key)

            prompt = request.prompt or "professional menswear product photo, clean white background, high quality"

            if self.model.startswith("imagen"):
                return self._generate_imagen(genai, request, prompt)
            else:
                return self._generate_gemini_native(genai, request, prompt)

        except Exception as e:
            err = str(e)
            category = "provider_unknown_error"
            if "api_key" in err.lower() or "403" in err or "401" in err:
                category = "provider_auth_error"
            elif "429" in err or "quota" in err.lower():
                category = "provider_rate_limited"
            elif "safety" in err.lower() or "blocked" in err.lower():
                category = "provider_content_policy_error"
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category=category,
                error_message=err[:500]
            )

    def _generate_imagen(self, genai, request: ImageGenerationRequest, prompt: str) -> ImageGenerationResult:
        """使用 Imagen 模型生成图片。"""
        imagen = genai.ImageGenerationModel(self.model)

        params = {
            "prompt": prompt,
            "number_of_images": 1,
            "aspect_ratio": self._pick_aspect_ratio(request.width, request.height),
        }

        if request.negative_prompt:
            params["negative_prompt"] = request.negative_prompt

        response = imagen.generate_images(**params)

        if not response.images:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_generation_error",
                error_message="Imagen 未返回图片"
            )

        img = response.images[0]
        suffix = f".{request.output_format or 'png'}"
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        img._pil_image.save(tmp.name)
        tmp.close()

        return ImageGenerationResult(
            success=True, provider=self.provider_name,
            local_output_path=tmp.name,
            model_name=self.model,
            output_format=request.output_format or "png",
        )

    def _generate_gemini_native(self, genai, request: ImageGenerationRequest, prompt: str) -> ImageGenerationResult:
        """使用 Gemini 原生图像生成（multimodal）。"""
        model = genai.GenerativeModel(self.model)

        contents = []
        if request.input_image_path and os.path.exists(request.input_image_path):
            import PIL.Image
            img = PIL.Image.open(request.input_image_path)
            contents.append(img)

        contents.append(prompt)

        response = model.generate_content(
            contents,
            generation_config=genai.GenerationConfig(
                response_mime_type="image/png",
            )
        )

        if not response.candidates:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_generation_error",
                error_message="Gemini 未返回图片"
            )

        # 从 response 中提取图片
        for part in response.candidates[0].content.parts:
            if hasattr(part, 'inline_data') and part.inline_data:
                img_bytes = part.inline_data.data
                suffix = f".{request.output_format or 'png'}"
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
                tmp.write(img_bytes)
                tmp.close()
                return ImageGenerationResult(
                    success=True, provider=self.provider_name,
                    local_output_path=tmp.name,
                    model_name=self.model,
                    output_format=request.output_format or "png",
                )

        return ImageGenerationResult(
            success=False, provider=self.provider_name,
            error_category="provider_generation_error",
            error_message="Gemini 响应中未找到图片数据"
        )

    def _pick_aspect_ratio(self, w: int, h: int) -> str:
        ratio = w / h if h else 1
        if ratio > 1.5:
            return "16:9"
        elif ratio > 1.2:
            return "4:3"
        elif ratio < 0.67:
            return "9:16"
        elif ratio < 0.83:
            return "3:4"
        else:
            return "1:1"
