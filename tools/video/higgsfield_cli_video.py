"""Video generation through the local higgsfield CLI.

The CLI is signed in with OAuth (no API key needed) and reaches every video
model the account can use — Seedance 2.5, Kling 4.0, Veo 3.1, WAN 3.0, MiniMax
H3 / Hailuo, Grok, Topaz — plus video editing, upscaling and background
removal.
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
_VIDEO_MODELS = [
    "seedance_2_5",
    "seedance_2_0",
    "seedance1_5",
    "kling4_0",
    "kling3_0",
    "kling_o3_flf",
    "veo3_1",
    "veo3",
    "wan3_0",
    "wan2_7",
    "minimax_h3_max",
    "minimax_h3",
    "minimax_hailuo",
    "grok_video",
    "flux_3_video_edit",
    "topaz_video",
    "topaz_hyperion_2_5",
    "video_upscale",
    "video_background_remover",
    "video_deflicker",
    "fps_boost",
]


class HiggsfieldCLIVideo(HiggsfieldCLITool):
    name = "higgsfield_cli_video"
    version = "0.1.0"
    tier = ToolTier.GENERATE
    capability = "video_generation"
    provider = "higgsfield_cli"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.STOCHASTIC
    runtime = ToolRuntime.API

    catalogue_type = "video"
    default_job_type = "seedance_2_5"
    default_timeout = 1800

    dependencies = []
    install_instructions = (
        "Install the Higgsfield CLI and sign in once:\n"
        "  higgsfield auth login\n"
        "Credentials are stored in ~/.config/higgsfield/credentials.json — no API "
        "key is needed in .env for this tool."
    )
    agent_skills = ["ai-video-gen", "seedance-2-0"]

    capabilities = [
        "text_to_video",
        "image_to_video",
        "reference_to_video",
        "first_last_frame_to_video",
        "video_edit",
        "video_upscale",
    ]
    supports = {
        "text_to_video": True,
        "image_to_video": True,
        "reference_to_video": True,
        "first_last_frame_to_video": True,
        "video_edit": True,
        "video_upscale": True,
        "background_removal": True,
        "multi_model_routing": True,
        "native_audio": True,
    }
    best_for = [
        "premium video generation across Seedance 2.5, Kling 4.0, Veo 3.1 and WAN 3.0 in one tool",
        "video editing, upscaling, deflicker and background removal as first-class operations",
        "model comparison in one pass — the whole catalogue is reachable by name",
        "clip work on a subscription account instead of per-call API billing",
    ]
    not_good_for = [
        "offline generation",
        "jobs that need more than the CLI's exposed model params",
    ]
    fallback_tools = ["seedance_video", "kling_video", "veo_video", "minimax_video"]
    quality_score = 0.85

    input_schema = {
        "type": "object",
        "required": ["prompt"],
        "properties": {
            "prompt": {"type": "string"},
            "model": {
                "type": "string",
                "description": (
                    "Higgsfield job type. Defaults to seedance_2_5. Common: "
                    "seedance_2_5, seedance_2_0, kling4_0, veo3_1, wan3_0, "
                    "minimax_h3_max, grok_video, topaz_video, video_upscale. "
                    "Full catalogue: `higgsfield model list --json`."
                ),
                "default": "seedance_2_5",
            },
            "operation": {
                "type": "string",
                "enum": [
                    "text_to_video",
                    "image_to_video",
                    "reference_to_video",
                    "first_last_frame_to_video",
                    "video_edit",
                    "video_upscale",
                ],
                "default": "text_to_video",
            },
            "image_path": {
                "type": "string",
                "description": "Local reference image (auto-uploaded by the CLI)",
            },
            "first_frame_path": {
                "type": "string",
                "description": "Local first frame for first_last_frame_to_video",
            },
            "last_frame_path": {
                "type": "string",
                "description": "Local last frame for first_last_frame_to_video",
            },
            "video_path": {
                "type": "string",
                "description": "Local source video for video_edit / video_upscale",
            },
            "duration": {"type": "string", "default": "5"},
            "aspect_ratio": {"type": "string", "default": "16:9"},
            "resolution": {"type": "string", "default": "1080p"},
            "seed": {"type": "integer"},
            "params": {
                "type": "object",
                "description": "Extra model params passed as --name value to the CLI",
            },
            "timeout_seconds": {"type": "integer", "default": 1800},
            "output_path": {"type": "string"},
        },
    }

    # Advertise the model catalogue to the routing layer so an explicit
    # `model=` in a selector call filters against real job types instead of
    # silently excluding this tool.
    _MODELS = {m: {"display": m} for m in _VIDEO_MODELS}

    resource_profile = ResourceProfile(
        cpu_cores=1, ram_mb=256, vram_mb=0, disk_mb=1000, network_required=True
    )
    retry_policy = RetryPolicy(max_retries=1, retryable_errors=["timeout"])
    idempotency_key_fields = ["prompt", "model", "operation"]
    side_effects = ["writes video file to output_path", "spends Higgsfield credits"]
    user_visible_verification = ["Watch the clip for motion coherence and continuity"]

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        if self.get_status() != ToolStatus.AVAILABLE:
            return ToolResult(success=False, error=self.cli.unavailable_reason())

        operation = inputs.get("operation", "text_to_video")
        media: list[tuple[str, str]] = []
        extra: dict[str, Any] = {}

        if operation == "first_last_frame_to_video":
            if inputs.get("first_frame_path"):
                media.append(("--start-image", str(inputs["first_frame_path"])))
            if inputs.get("last_frame_path"):
                media.append(("--end-image", str(inputs["last_frame_path"])))
        elif operation in ("video_edit", "video_upscale"):
            if inputs.get("video_path"):
                media.append(("--video-references", str(inputs["video_path"])))
            if inputs.get("image_path"):
                media.append(("--image-references", str(inputs["image_path"])))
        elif inputs.get("image_path"):
            media.append(("--image-references", str(inputs["image_path"])))
            # Image-to-video on this CLI is the model's reference mode, not a
            # separate "i2v" mode: seedance_2_5 accepts t2v, omni_reference,
            # video_edit and video_extension only, and the CLI rejects
            # reference media while the mode is still t2v.
            extra["mode"] = "omni_reference"

        return self._run_generation(inputs, media=media, suffix=".mp4", extra_params=extra)
