"""Image generation through the local higgsfield CLI.

The CLI is signed in with OAuth (no API key needed) and exposes every image
model the account can reach — GPT Image 2.5, FLUX.2/3, Seedream, Ideogram,
Recraft, Nano Banana, Z-Image, plus editing and upscaling variants.
"""

from __future__ import annotations

from typing import Any

from tools._higgsfield.base import HiggsfieldCLITool
from tools.base_tool import (
    Determinism,
    ExecutionMode,
    ResourceProfile,
    RetryPolicy,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolStatus,
    ToolTier,
)

# Models worth surfacing in the schema. The CLI accepts any job type the
# account can reach — `higgsfield model list --json` prints the full catalogue.
_IMAGE_MODELS = [
    "gpt_image_2_5",
    "nano_banana_2",
    "nano_banana_2_1",
    "flux_3_image",
    "flux_2",
    "flux_2_pro_outpaint",
    "flux_kontext",
    "seedream_v5_pro",
    "seedream_5_0_flash",
    "ideogram_4_5",
    "ideogram_vector",
    "recraft_v4_1",
    "z_image",
    "image_background_remover",
    "bytedance_image_upscale",
    "topaz_image",
]


class HiggsfieldCLIImage(HiggsfieldCLITool):
    name = "higgsfield_cli_image"
    version = "0.1.0"
    tier = ToolTier.GENERATE
    capability = "image_generation"
    provider = "higgsfield_cli"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.STOCHASTIC
    runtime = ToolRuntime.API

    catalogue_type = "image"
    default_job_type = "gpt_image_2_5"
    default_timeout = 600

    dependencies = []
    install_instructions = (
        "Install the Higgsfield CLI and sign in once:\n"
        "  higgsfield auth login\n"
        "Credentials are stored in ~/.higgsfield/credentials.json — no API key "
        "is needed in .env for this tool."
    )
    agent_skills = ["ai-video-gen", "visual-style"]

    capabilities = ["text_to_image", "image_to_image", "image_edit", "upscale"]
    supports = {
        "text_to_image": True,
        "image_to_image": True,
        "image_edit": True,
        "upscale": True,
        "outpaint": True,
        "background_removal": True,
        "vector_output": True,
        "multi_model_routing": True,
    }
    best_for = [
        "premium image generation across GPT Image 2.5, FLUX.2/3, Seedream and Ideogram in one tool",
        "image editing and outpainting through FLUX Kontext and FLUX.2 Pro Outpaint",
        "style-controlled and vector (SVG) image output via Ideogram",
        "model comparison in one pass — the whole catalogue is reachable by name",
    ]
    not_good_for = [
        "offline generation",
        "paying per API call when the account is covered by a subscription",
    ]
    fallback_tools = ["openai_image", "seedream_image", "recraft_image", "flux_image"]
    quality_score = 0.85

    input_schema = {
        "type": "object",
        "required": ["prompt"],
        "properties": {
            "prompt": {"type": "string"},
            "model": {
                "type": "string",
                "description": (
                    "Higgsfield job type. Defaults to gpt_image_2_5. "
                    "Common: gpt_image_2_5, nano_banana_2, flux_3_image, flux_2, "
                    "seedream_v5_pro, ideogram_4_5, recraft_v4_1, z_image, "
                    "image_background_remover, bytedance_image_upscale, topaz_image. "
                    "Full catalogue: `higgsfield model list --json`."
                ),
                "default": "gpt_image_2_5",
            },
            "operation": {
                "type": "string",
                "enum": ["text_to_image", "image_to_image", "image_edit", "upscale"],
                "default": "text_to_image",
            },
            "image_path": {
                "type": "string",
                "description": "Local image for image_to_image / image_edit / upscale",
            },
            "aspect_ratio": {"type": "string", "default": "1:1"},
            "resolution": {"type": "string", "default": "2k"},
            "seed": {"type": "integer"},
            "params": {
                "type": "object",
                "description": "Extra model params passed as --name value to the CLI",
            },
            "timeout_seconds": {"type": "integer", "default": 600},
            "output_path": {"type": "string"},
        },
    }

    # Advertise the model catalogue to the routing layer so an explicit
    # `model=` in a selector call filters against real job types instead of
    # silently excluding this tool.
    _MODELS = {m: {"display": m} for m in _IMAGE_MODELS}

    resource_profile = ResourceProfile(
        cpu_cores=1, ram_mb=256, vram_mb=0, disk_mb=500, network_required=True
    )
    retry_policy = RetryPolicy(max_retries=1, retryable_errors=["timeout"])
    idempotency_key_fields = ["prompt", "model", "operation"]
    side_effects = ["writes image file to output_path", "spends Higgsfield credits"]
    user_visible_verification = ["Inspect the image for composition and text accuracy"]

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        if self.get_status() != ToolStatus.AVAILABLE:
            return ToolResult(success=False, error=self.cli.unavailable_reason())

        media: list[tuple[str, str]] = []
        if inputs.get("image_path"):
            media = [("--image-references", str(inputs["image_path"]))]

        return self._run_generation(inputs, media=media, suffix=".png")
