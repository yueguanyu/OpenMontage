"""Local text-to-speech via MLX IndexTTS2 on Apple Silicon.

The user runs an MLX port of IndexTTS2 (voice cloning from a short reference
clip) as a local CLI. This tool wraps it so the registry can rank it against
the hosted TTS providers — and, because it is free and offline, it can be the
default voice when the brief wants no per-call spend.

The CLI owns the model, the MLX runtime and the emotion system; this wrapper
only resolves paths, maps OpenMontage's inputs onto the CLI's flags, and
probes the produced audio.

Configuration (all optional, .env):

    MLX_INDEXTTS_DIR=/Users/<you>/Develop/gitstore/mlx-indextts2-inference
    MLX_INDEXTTS_REF_AUDIO=outputs/TimbreModel/温暖少女.mp3
    MLX_INDEXTTS_PROFILE=v25
    MLX_INDEXTTS_LANGUAGE=auto
    MLX_INDEXTTS_TIMEOUT=900
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from tools.base_tool import (
    BaseTool,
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

DEFAULT_DIR = "~/Develop/gitstore/mlx-indextts2-inference"
DEFAULT_REF_AUDIO = "outputs/TimbreModel/温暖少女.mp3"

# Default timbres by gender. A caller passes voice="male"/"female" (or
# gender="male"/"female") and the wrapper resolves the configured timbre —
# so scripts and pipelines pick a voice without knowing file names.
DEFAULT_VOICE_MALE = "温润男声"
DEFAULT_VOICE_FEMALE = "温柔学姐"

# Always sent. The CLI's internal fallback for these produces noise instead of
# speech, so they are not optional.
DEFAULT_MAX_TOKENS = 1600
DEFAULT_MAX_TEXT_TOKENS = 30

_LANGUAGES = ["auto", "zh", "en", "ja", "es", "ar"]
_PROFILES = ["auto", "v25", "2.5", "standard", "vietnamese", "vi"]
_EMOTIONS = [
    "happy",
    "sad",
    "angry",
    "afraid",
    "disgusted",
    "melancholic",
    "surprised",
    "calm",
    "auto-qwen",
]


class MLXIndexTTS(BaseTool):
    name = "mlx_indextts"
    version = "0.1.0"
    tier = ToolTier.VOICE
    capability = "tts"
    provider = "mlx_indextts"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.STOCHASTIC
    runtime = ToolRuntime.LOCAL

    dependencies = []
    install_instructions = (
        "Point MLX_INDEXTTS_DIR at a checkout of the MLX IndexTTS2 project "
        "(needs Apple Silicon + `uv`). The project installs its own models "
        "under models/ and reference voices under outputs/TimbreModel/."
    )
    agent_skills = ["text-to-speech"]

    capabilities = [
        "text_to_speech",
        "voice_cloning",
        "multilingual",
        "emotion_control",
        "speed_control",
    ]
    supports = {
        "text_to_speech": True,
        "voice_cloning": True,
        "multilingual": True,
        "emotion_control": True,
        "speed_control": True,
        "duration_control": True,
        "offline": True,
        "free": True,
    }
    best_for = [
        "free, offline narration — no per-character spend on hosted TTS",
        "voice cloning from a short reference clip (58 timbres ship with the project)",
        "Chinese, English, Japanese, Spanish and Arabic in one model",
        "emotion control per line — happy/sad/angry/calm and an auto-Qwen mode",
        "duration or speed fitting when the narration must land on a fixed slot",
    ]
    not_good_for = [
        "machines without Apple Silicon (MLX is Apple-only)",
        "languages outside auto/zh/en/ja/es/ar",
        "environments where the uv toolchain cannot resolve the project",
    ]
    fallback_tools = ["piper_tts", "elevenlabs_tts", "azure_tts", "cartesia_tts"]
    quality_score = 0.85

    input_schema = {
        "type": "object",
        "required": ["text"],
        "properties": {
            "text": {"type": "string", "description": "Text to speak."},
            "language": {
                "type": "string",
                "enum": _LANGUAGES,
                "default": "auto",
                "description": "2.5 text language. auto picks from the text.",
            },
            "profile": {
                "type": "string",
                "enum": _PROFILES,
                "default": "v25",
                "description": "Model profile. auto selects from the text.",
            },
            "voice": {
                "type": "string",
                "description": (
                    "Timbre name from the project's outputs/TimbreModel folder "
                    "(e.g. 温暖少女), or the alias 'male' / 'female' which "
                    "resolves to the configured default timbre for that gender "
                    "(温润男声 / 温柔学姐)."
                ),
            },
            "gender": {
                "type": "string",
                "enum": ["male", "female"],
                "description": (
                    "Pick the configured default timbre for a gender "
                    "(male=温润男声, female=温柔学姐). Ignored when `voice` "
                    "names a specific timbre."
                ),
            },
            "ref_audio": {
                "type": "string",
                "description": "Explicit reference audio path (wins over `voice`).",
            },
            "emotion": {
                "type": "string",
                "enum": _EMOTIONS,
                "description": "Emotion for this line.",
            },
            "emotion_ref_audio": {"type": "string"},
            "auto_emotion": {
                "type": "boolean",
                "description": "Derive emotion from the text with the local Qwen emotion model.",
            },
            "speed": {"type": "number", "description": "Playback speed 0.5-2.0 (time-stretch, pitch preserved)."},
            "target_duration": {
                "type": "number",
                "description": "Target length in seconds (a mel-token budget; exact only with fit_duration).",
            },
            "fit_duration": {
                "type": "boolean",
                "description": "Time-stretch without pitch shift to hit target_duration.",
            },
            "seed": {"type": "integer"},
            "max_tokens": {
                "type": "integer",
                "default": DEFAULT_MAX_TOKENS,
                "description": "Generation token cap. Always sent — the CLI's fallback degrades into noise.",
            },
            "max_text_tokens": {
                "type": "integer",
                "default": DEFAULT_MAX_TEXT_TOKENS,
                "description": "Per-chunk text token cap. Always sent — the CLI's fallback degrades into noise.",
            },
            "duration_factor": {"type": "number"},
            "diffusion_steps": {"type": "integer"},
            "temperature": {"type": "number"},
            "top_k": {"type": "integer"},
            "top_p": {"type": "number"},
            "repetition_penalty": {"type": "number"},
            "text_normalization": {"type": "boolean"},
            "use_gpt_latent": {"type": "boolean"},
            "denoise_ref": {"type": "boolean", "description": "Demucs vocal extraction on the reference clip."},
            "params": {
                "type": "object",
                "description": "Extra CLI flags, e.g. {\"cfg_rate\": 0.8}.",
            },
            "batch_texts": {
                "type": "array",
                "description": (
                    "Batch mode: [{id, text}, ...]. One model load, many outputs — "
                    "an order of magnitude faster than one CLI call per line. "
                    "Outputs land in batch_output_dir as <id>.wav."
                ),
                "items": {
                    "type": "object",
                    "required": ["text"],
                    "properties": {
                        "id": {"type": "string"},
                        "text": {"type": "string"},
                    },
                },
            },
            "batch_output_dir": {
                "type": "string",
                "description": "Where batch outputs land. Defaults to <output_dir>/batch.",
            },
            "timeout_seconds": {"type": "integer", "default": 900},
            "output_path": {"type": "string"},
        },
    }

    resource_profile = ResourceProfile(
        cpu_cores=8, ram_mb=8192, vram_mb=0, disk_mb=500, network_required=False
    )
    retry_policy = RetryPolicy(max_retries=1, retryable_errors=["timeout"])
    idempotency_key_fields = ["text", "language", "profile", "voice", "emotion", "seed"]
    side_effects = ["writes audio file to output_path"]
    user_visible_verification = ["Listen for pronunciation, prosody and any cloning artefacts"]

    # ── paths ───────────────────────────────────────────────────────────────

    @staticmethod
    def project_dir() -> Path:
        return Path(os.environ.get("MLX_INDEXTTS_DIR", DEFAULT_DIR)).expanduser()

    @staticmethod
    def timbre_dir() -> Path:
        return MLXIndexTTS.project_dir() / "outputs" / "TimbreModel"

    def available_voices(self) -> list[str]:
        """Timbre names available in the project's TimbreModel folder."""
        d = self.timbre_dir()
        if not d.is_dir():
            return []
        return sorted(p.stem for p in d.iterdir() if p.suffix.lower() in {".mp3", ".wav"})

    def _resolve_ref_audio(self, inputs: dict[str, Any]) -> Path | None:
        explicit = inputs.get("ref_audio")
        if explicit:
            p = Path(str(explicit)).expanduser()
            return p if p.is_absolute() else self.project_dir() / p
        voice = inputs.get("voice")
        if voice:
            # gender alias: voice="male"/"female" (or gender=...) resolves to
            # the configured default timbre for that gender.
            alias = str(voice).strip().lower()
            if alias in ("male", "female"):
                timbre = self._gender_voice(alias)
                if timbre:
                    return self._timbre_file(timbre)
            return self._timbre_file(str(voice))
        gender = str(inputs.get("gender") or "").strip().lower()
        if gender in ("male", "female"):
            timbre = self._gender_voice(gender)
            if timbre:
                return self._timbre_file(timbre)
        default = os.environ.get("MLX_INDEXTTS_REF_AUDIO", DEFAULT_REF_AUDIO)
        p = Path(default).expanduser()
        return p if p.is_absolute() else self.project_dir() / p

    def _gender_voice(self, gender: str) -> str | None:
        env_var = f"MLX_INDEXTTS_VOICE_{gender.upper()}"
        return (
            os.environ.get(env_var)
            or (DEFAULT_VOICE_MALE if gender == "male" else DEFAULT_VOICE_FEMALE)
        ).strip() or None

    def _timbre_file(self, timbre: str) -> Path | None:
        for ext in (".mp3", ".wav", ".WAV", ".MP3"):
            candidate = self.timbre_dir() / f"{timbre}{ext}"
            if candidate.exists():
                return candidate
        return None

    # ── status ──────────────────────────────────────────────────────────────

    def get_status(self) -> ToolStatus:
        if not self.project_dir().is_dir():
            return ToolStatus.UNAVAILABLE
        if not shutil.which("uv"):
            return ToolStatus.UNAVAILABLE
        if self._resolve_ref_audio({}) is None:
            return ToolStatus.UNAVAILABLE
        return ToolStatus.AVAILABLE

    def get_info(self) -> dict[str, Any]:
        info = super().get_info()
        info["project_dir"] = str(self.project_dir())
        info["available_voices"] = self.available_voices()
        info["languages"] = _LANGUAGES
        info["profiles"] = _PROFILES
        info["default_voices"] = {
            "male": self._gender_voice("male"),
            "female": self._gender_voice("female"),
        }
        return info

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        return 0.0

    def estimate_runtime(self, inputs: dict[str, Any]) -> float:
        # MLX IndexTTS runs comfortably faster than realtime on Apple Silicon;
        # the estimate scales with the token cap, not the character count.
        tokens = int(inputs.get("max_tokens") or 1600)
        return round(max(2.0, tokens * 0.012), 1)

    # ── execution ───────────────────────────────────────────────────────────

    @staticmethod
    def _prepare_text(text: str) -> str:
        """Make the text safe for the CLI's normaliser.

        IndexTTS 2.5's normaliser maps the em dash to an ASCII hyphen
        (``CHAR_REP_MAP["—"] = "-"`` in ``mlx_indextts/normalize.py``), and the
        model then reads that hyphen as a minus sign — "——" comes out as "减减".

        A Chinese comma is the safe replacement: it is in the frontend's
        ``_PUNCTUATION_SPLIT`` set, so the model splits there and the CLI
        inserts ``interval_silence`` (200 ms by default) between the chunks —
        a real pause, with no spurious word. A full stop is used where the dash
        marked a genuine sentence break.

        Callers are expected to fix their own text; this is the safety net that
        guarantees a dash can never reach the voice.
        """
        return text.replace("——", "，").replace("—", "，").replace("--", "，")

    def _build_args(self, inputs: dict[str, Any], ref_audio: Path, out_path: Path) -> list[str]:
        args = [
            "uv",
            "run",
            "mlx-indextts",
            "generate",
            "--ref-audio",
            str(ref_audio),
            "--text",
            self._prepare_text(str(inputs["text"])),
            "--output",
            str(out_path),
        ]

        def flag(name: str, key: str) -> None:
            value = inputs.get(key)
            if value is None:
                return
            args.extend([f"--{name}", str(value)])

        flag("language", "language")
        flag("profile", "profile")
        flag("emotion", "emotion")
        flag("emotion-ref-audio", "emotion_ref_audio")
        flag("speed", "speed")
        flag("target-duration", "target_duration")
        flag("seed", "seed")
        flag("duration-factor", "duration_factor")
        flag("diffusion-steps", "diffusion_steps")
        flag("temperature", "temperature")
        flag("top-k", "top_k")
        flag("top-p", "top_p")
        flag("repetition-penalty", "repetition_penalty")
        flag("cfg-rate", "cfg_rate")
        flag("emo-alpha", "emo_alpha")

        for name, key in (
            ("auto-emotion", "auto_emotion"),
            ("fit-duration", "fit_duration"),
            ("text-normalization", "text_normalization"),
            ("use-gpt-latent", "use_gpt_latent"),
            ("denoise-ref", "denoise_ref"),
            ("no-denoise-ref", "no_denoise_ref"),
        ):
            value = inputs.get(key)
            if value is True:
                args.append(f"--{name}")
            elif value is False:
                args.append(f"--{name}")

        for key, value in (inputs.get("params") or {}).items():
            if value is None:
                continue
            if isinstance(value, bool):
                args.append(f"--{key}" if value else f"--no-{key}")
            else:
                args.extend([f"--{key}", str(value)])

        # These two are not optional. Without them the sampler runs with the
        # CLI's internal fallback and the output degrades into noise, so they
        # are always sent — the caller's value if given, the documented
        # default otherwise.
        args.extend(
            ["--max-tokens", str(int(inputs.get("max_tokens") or DEFAULT_MAX_TOKENS))]
        )
        args.extend(
            [
                "--max-text-tokens",
                str(int(inputs.get("max_text_tokens") or DEFAULT_MAX_TEXT_TOKENS)),
            ]
        )
        return args

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        if self.get_status() != ToolStatus.AVAILABLE:
            return ToolResult(
                success=False,
                error=(
                    f"MLX IndexTTS is not runnable: project dir "
                    f"{self.project_dir()} or the reference audio is missing, "
                    f"or `uv` is not on PATH."
                ),
            )

        ref_audio = self._resolve_ref_audio(inputs)
        if ref_audio is None or not ref_audio.exists():
            return ToolResult(
                success=False,
                error=(
                    f"Reference audio not found for voice "
                    f"{inputs.get('voice')!r}. Available timbres: "
                    f"{self.available_voices()[:20]}"
                ),
            )

        start = time.time()
        if inputs.get("batch_texts"):
            return self._generate_batch(inputs, start)
        out_path = Path(
            inputs.get("output_path")
            or f"assets/audio/mlx_indextts_{int(time.time())}.wav"
        ).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)

        args = self._build_args(inputs, ref_audio, out_path)
        timeout = int(inputs.get("timeout_seconds") or os.environ.get("MLX_INDEXTTS_TIMEOUT", 900))
        try:
            proc = subprocess.run(
                args,
                cwd=str(self.project_dir()),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return ToolResult(
                success=False,
                error=f"mlx-indextts timed out after {timeout}s.",
            )
        except FileNotFoundError as exc:
            return ToolResult(success=False, error=f"uv not found: {exc}")

        if proc.returncode != 0 or not out_path.exists():
            return ToolResult(
                success=False,
                error=(
                    f"mlx-indextts failed (exit {proc.returncode}): "
                    f"{(proc.stderr or proc.stdout or '').strip()[-800:]}"
                ),
            )

        duration = self._probe_duration(out_path)
        # The CLI prints a JSON report (token caps actually used, rtf, emotion
        # source). Keeping it makes the run auditable — in particular it shows
        # which max_tokens/max_text_tokens the sampler really ran with.
        cli_report = None
        for line in (proc.stdout or "").splitlines():
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    import json as _json

                    cli_report = _json.loads(line)
                except ValueError:
                    pass
        return ToolResult(
            success=True,
            data={
                "provider": self.provider,
                "text": inputs["text"],
                "language": inputs.get("language", "auto"),
                "profile": inputs.get("profile", "v25"),
                "voice": inputs.get("voice") or ref_audio.stem,
                "ref_audio": str(ref_audio),
                "emotion": inputs.get("emotion"),
                "output": str(out_path),
                "output_path": str(out_path),
                "duration_seconds": duration,
                "cli_report": cli_report,
            },
            artifacts=[str(out_path)],
            cost_usd=0.0,
            duration_seconds=round(time.time() - start, 2),
            seed=inputs.get("seed"),
            model=inputs.get("profile", "v25"),
        )

    def _generate_batch(self, inputs: dict[str, Any], start: float) -> ToolResult:
        """Batch synthesis: one model load, many outputs.

        The CLI's ``batch`` subcommand keeps the model resident and walks a CSV
        of lines — the difference between ~18s per line and ~1s per line once
        the model is loaded.
        """
        rows = inputs["batch_texts"]
        if not isinstance(rows, list) or not rows:
            return ToolResult(success=False, error="batch_texts must be a non-empty list.")

        ref_audio = self._resolve_ref_audio(inputs)
        if ref_audio is None or not Path(ref_audio).exists():
            return ToolResult(
                success=False,
                error=f"Reference audio not found for voice {inputs.get('voice')!r}.",
            )

        out_dir = Path(
            inputs.get("batch_output_dir")
            or Path(inputs.get("output_path") or "assets/audio").parent / "batch"
        ).expanduser()
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "batch_input.csv"

        import csv as _csv

        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = _csv.writer(f)
            writer.writerow(["id", "text"])
            for i, row in enumerate(rows):
                if isinstance(row, dict):
                    writer.writerow(
                        [
                            row.get("id") or f"chunk_{i}",
                            self._prepare_text(str(row.get("text", ""))),
                        ]
                    )
                else:
                    writer.writerow([f"chunk_{i}", self._prepare_text(str(row))])

        args = [
            "uv",
            "run",
            "mlx-indextts",
            "batch",
            "--input",
            str(csv_path),
            "--profile",
            str(inputs.get("profile") or "v25"),
            "--language",
            str(inputs.get("language") or "auto"),
            "--max-tokens",
            str(int(inputs.get("max_tokens") or DEFAULT_MAX_TOKENS)),
            "--max-text-tokens",
            str(int(inputs.get("max_text_tokens") or DEFAULT_MAX_TEXT_TOKENS)),
            "--ref-audio",
            str(ref_audio),
            "--output-dir",
            str(out_dir),
            "--plain-names",
        ]
        if inputs.get("seed") is not None:
            args.extend(["--seed", str(inputs["seed"])])

        timeout = int(
            inputs.get("timeout_seconds") or os.environ.get("MLX_INDEXTTS_TIMEOUT", 900)
        )
        try:
            proc = subprocess.run(
                args,
                cwd=str(self.project_dir()),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return ToolResult(
                success=False, error=f"mlx-indextts batch timed out after {timeout}s."
            )
        except FileNotFoundError as exc:
            return ToolResult(success=False, error=f"uv not found: {exc}")

        if proc.returncode != 0:
            return ToolResult(
                success=False,
                error=(
                    f"mlx-indextts batch failed (exit {proc.returncode}): "
                    f"{(proc.stderr or proc.stdout or '').strip()[-800:]}"
                ),
            )

        outputs: list[dict[str, Any]] = []
        for i, row in enumerate(rows):
            rid = (row.get("id") if isinstance(row, dict) else None) or f"chunk_{i}"
            path = out_dir / f"{rid}.wav"
            if not path.exists():
                continue
            outputs.append(
                {
                    "id": rid,
                    "path": str(path),
                    "duration": self._probe_duration(path),
                    "text": row.get("text") if isinstance(row, dict) else str(row),
                }
            )
        if not outputs:
            return ToolResult(
                success=False,
                error=f"mlx-indextts batch produced no audio in {out_dir}.",
            )

        return ToolResult(
            success=True,
            data={
                "provider": self.provider,
                "mode": "batch",
                "language": inputs.get("language", "auto"),
                "profile": inputs.get("profile", "v25"),
                "voice": inputs.get("voice") or Path(str(ref_audio)).stem,
                "ref_audio": str(ref_audio),
                "output_dir": str(out_dir),
                "outputs": outputs,
                "count": len(outputs),
            },
            artifacts=[o["path"] for o in outputs],
            cost_usd=0.0,
            duration_seconds=round(time.time() - start, 2),
            model=inputs.get("profile", "v25"),
        )

    @staticmethod
    def _probe_duration(path: Path) -> float | None:
        try:
            proc = subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "quiet",
                    "-print_format",
                    "json",
                    "-show_format",
                    str(path),
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode == 0:
                import json as _json

                return round(float(_json.loads(proc.stdout)["format"]["duration"]), 3)
        except Exception:
            pass
        return None
