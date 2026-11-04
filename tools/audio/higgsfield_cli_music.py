"""Music and audio generation through the local higgsfield CLI.

The CLI is signed in with OAuth (no API key needed) and reaches every audio
model the account can use — ElevenLabs Music v2 / v2.5, Seed Audio 1.0, Sonilo
Music, Mirelo text-to-audio, plus several TTS voices.

Models disagree about which params they accept — ``seed_audio`` takes no
``duration``, ``elevenlabs_music_v2_5`` requires one — so params are filtered
against ``higgsfield model get <job_type>`` before they are sent.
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

# Audio job types reachable from the CLI account.
_AUDIO_MODELS = [
    "seed_audio",
    "elevenlabs_music_v2_5",
    "elevenlabs_music_v2",
    "sonilo_music",
    "mirelo_text_to_audio",
    "text2speech_v2",
    "inworld_text_to_speech",
    "qwen_audio_tts",
    "elevenlabs_v4",
    "elevenlabs_v4_turbo",
]


class HiggsfieldCLIMusic(HiggsfieldCLITool):
    name = "higgsfield_cli_music"
    version = "0.1.0"
    tier = ToolTier.GENERATE
    capability = "music_generation"
    provider = "higgsfield_cli"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.STOCHASTIC
    runtime = ToolRuntime.API

    catalogue_type = "audio"
    default_job_type = "seed_audio"
    default_timeout = 900

    dependencies = []
    install_instructions = (
        "Install the Higgsfield CLI and sign in once:\n"
        "  higgsfield auth login\n"
        "Credentials are stored in ~/.config/higgsfield/credentials.json — no API "
        "key is needed in .env for this tool."
    )
    agent_skills = ["music", "sound-effects"]

    capabilities = ["text_to_music", "text_to_speech", "music_generation"]
    supports = {
        "text_to_music": True,
        "music_generation": True,
        "text_to_speech": True,
        "lyrics": True,
        "instrumental_only": True,
        "voice_direction": True,
        "multi_model_routing": True,
    }
    best_for = [
        "music beds and stingers from ElevenLabs Music v2.5 or Seed Audio 1.0 in one tool",
        "instrumental tracks with lyrics, including force-instrumental for beds under narration",
        "voice and speech direction through the same account (Seed Audio voice_id, Inworld, Qwen Audio)",
        "model comparison in one pass — every audio job type the account can reach is selectable by name",
    ]
    not_good_for = [
        "offline generation",
        "jobs needing more than the CLI's exposed model params",
    ]
    fallback_tools = ["music_gen", "elevenlabs_soundtrack", "comfyui_music"]
    quality_score = 0.8

    input_schema = {
        "type": "object",
        "required": ["prompt"],
        "properties": {
            "prompt": {
                "type": "string",
                "description": (
                    "Style / mood / genre description, or the text to speak for "
                    "a TTS model."
                ),
            },
            "model": {
                "type": "string",
                "description": (
                    "Higgsfield audio job type. Defaults to seed_audio. Music: "
                    "seed_audio, elevenlabs_music_v2_5, elevenlabs_music_v2, "
                    "sonilo_music. Speech: mirelo_text_to_audio, text2speech_v2, "
                    "inworld_text_to_speech, qwen_audio_tts, elevenlabs_v4. "
                    "Full catalogue: `higgsfield model list --json`."
                ),
                "default": "seed_audio",
            },
            "duration": {
                "type": "number",
                "description": "Seconds. Required by elevenlabs_music_* and mirelo; ignored by models that do not take it.",
                "default": 30,
            },
            "lyrics": {"type": "string", "description": "Optional lyrics for music models."},
            "force_instrumental": {
                "type": "boolean",
                "description": "Music models only: suppress vocals.",
            },
            "format": {
                "type": "string",
                "enum": ["wav", "mp3", "pcm", "ogg_opus"],
                "description": "Output format, where the model accepts one.",
            },
            "sample_rate": {"type": "integer", "enum": [8000, 16000, 24000, 32000, 44100]},
            "voice_id": {"type": "string", "description": "Seed Audio voice id."},
            "voice_type": {"type": "string", "enum": ["preset", "element"]},
            "pitch_rate": {"type": "integer", "description": "Seed Audio pitch offset."},
            "loudness_rate": {"type": "integer", "description": "Seed Audio loudness offset."},
            "speech_rate": {"type": "integer", "description": "Seed Audio speech-rate offset."},
            "params": {
                "type": "object",
                "description": "Extra model params, filtered against what the model accepts.",
            },
            "timeout_seconds": {"type": "integer", "default": 900},
            "output_path": {"type": "string"},
        },
    }

    # Advertise the catalogue to the routing layer so an explicit `model=` in a
    # selector call filters against real job types instead of excluding this tool.
    _MODELS = {m: {"display": m} for m in _AUDIO_MODELS}

    resource_profile = ResourceProfile(
        cpu_cores=1, ram_mb=256, vram_mb=0, disk_mb=500, network_required=True
    )
    retry_policy = RetryPolicy(max_retries=1, retryable_errors=["timeout"])
    idempotency_key_fields = ["prompt", "model", "duration"]
    side_effects = ["writes audio file to output_path", "spends Higgsfield credits"]
    user_visible_verification = ["Listen for timing, artefacts and whether the genre matches"]

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        """Cost in USD, from the CLI's own credit estimate when possible."""
        prompt = str(inputs.get("prompt", ""))
        job_type = inputs.get("model") or self.default_job_type
        if not prompt or not job_type:
            return 0.0
        extra = self._extra_args(inputs, job_type)
        try:
            credits = self.cli.cost_credits(job_type, prompt, extra)
        except Exception:
            return 0.0
        from tools._higgsfield.cli import CREDITS_TO_USD

        return round(credits * CREDITS_TO_USD, 4)

    def _extra_args(self, inputs: dict[str, Any], job_type: str) -> list[str]:
        """Prompt-independent params, as CLI flags, filtered per model."""
        params = self._model_params(inputs, job_type)
        args: list[str] = []
        for key in ("duration", "lyrics", "force_instrumental", "format", "sample_rate"):
            if key in params and inputs.get(key) is not None:
                args.extend([f"--{key}", str(inputs[key])])
        return args

    def _model_params(self, inputs: dict[str, Any], job_type: str) -> dict[str, Any]:
        candidates = {
            "duration": inputs.get("duration"),
            "lyrics": inputs.get("lyrics"),
            "force_instrumental": inputs.get("force_instrumental"),
            "format": inputs.get("format"),
            "sample_rate": inputs.get("sample_rate"),
            "voice_id": inputs.get("voice_id"),
            "voice_type": inputs.get("voice_type"),
            "pitch_rate": inputs.get("pitch_rate"),
            "loudness_rate": inputs.get("loudness_rate"),
            "speech_rate": inputs.get("speech_rate"),
        }
        try:
            accepted = self.cli.model_params(job_type)
        except Exception:
            return {}
        return {k: v for k, v in candidates.items() if k in accepted and v is not None}

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        if self.get_status() != ToolStatus.AVAILABLE:
            return ToolResult(success=False, error=self.cli.unavailable_reason())

        job_type = inputs.get("model") or self.default_job_type
        prompt = str(inputs.get("prompt", ""))

        # Params the model actually accepts.
        params = self._model_params(inputs, job_type)
        extra = dict(inputs.get("params") or {})
        params.update(extra)
        params = self.cli.filter_params(job_type, params)

        # The CLI needs --flag value pairs; the shared base handles that.
        result = self._run_generation(
            inputs,
            media=[],
            suffix=".mp3",
            extra_params=params,
        )
        if result.success:
            result.data["job_type"] = job_type
            result.data["params"] = params
        return result
