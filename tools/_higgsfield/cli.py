"""Thin wrapper around the local ``higgsfield`` CLI.

The CLI is the user-facing surface of Higgsfield: it signs in with OAuth PKCE
against ``~/.higgsfield/credentials.json``, exposes every job type the account
can reach (image, video, 3D, audio), and returns machine-readable JSON with
``--json``.

This module is the shared plumbing for the registry tools that drive it:
``tools/graphics/higgsfield_cli_image.py`` and
``tools/video/higgsfield_cli_video.py``.

Nothing here talks to the Higgsfield API directly — the CLI owns auth, retries
and upload handling. Media flags on the CLI accept local paths and auto-upload
them, so no separate upload step is needed here.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

# Higgsfield bills in credits; the CLI reports them directly via
# `generate cost`. This is the rough USD equivalent used for budget tracking
# only — the credit figure is the authoritative number.
CREDITS_TO_USD = 0.015

DEFAULT_BINARY = "higgsfield"
DEFAULT_TIMEOUT = 900
# The CLI stores OAuth PKCE credentials under the XDG config dir; older builds
# used a dot-dir in $HOME. Check both.
CREDENTIALS_PATHS = (
    Path.home() / ".config" / "higgsfield" / "credentials.json",
    Path.home() / ".higgsfield" / "credentials.json",
)


class HiggsfieldCLIError(RuntimeError):
    """Raised when the higgsfield CLI fails or returns unusable output."""


class HiggsfieldCLI:
    """Subprocess wrapper around the ``higgsfield`` binary."""

    def __init__(
        self,
        binary: str | None = None,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        self.binary = binary or shutil.which(DEFAULT_BINARY) or DEFAULT_BINARY
        self.timeout = timeout

    # ------------------------------------------------------------------
    # Availability
    # ------------------------------------------------------------------

    def binary_path(self) -> str | None:
        return shutil.which(self.binary)

    def is_available(self) -> bool:
        """True when the CLI is installed and has stored credentials."""
        if not self.binary_path():
            return False
        return any(p.exists() for p in CREDENTIALS_PATHS)

    def unavailable_reason(self) -> str:
        if not self.binary_path():
            return (
                f"The '{self.binary}' CLI was not found on PATH.\n"
                "Install the Higgsfield CLI, then run `higgsfield auth login`."
            )
        if not self.is_available():
            return (
                "The higgsfield CLI is installed but not signed in "
                "(no credentials.json in "
                + " or ".join(str(p.parent) for p in CREDENTIALS_PATHS)
                + ").\nRun `higgsfield auth login` to authenticate."
            )
        return "The higgsfield CLI is available."

    # ------------------------------------------------------------------
    # Process plumbing
    # ------------------------------------------------------------------

    def run(self, args: list[str], timeout: int | None = None) -> Any:
        """Run the CLI with *args* and return its parsed JSON output."""
        cmd = [self.binary, "--json", *args]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout or self.timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise HiggsfieldCLIError(
                f"higgsfield CLI timed out after {timeout or self.timeout}s: "
                f"{' '.join(args)}"
            ) from exc
        except FileNotFoundError as exc:
            raise HiggsfieldCLIError(
                f"The '{self.binary}' CLI is not on PATH."
            ) from exc

        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip()
            raise HiggsfieldCLIError(
                f"higgsfield {' '.join(args)} failed (exit {proc.returncode}): {detail}"
            )

        out = (proc.stdout or "").strip()
        if not out:
            raise HiggsfieldCLIError(f"higgsfield {' '.join(args)} returned no output.")
        try:
            return json.loads(out)
        except json.JSONDecodeError as exc:
            raise HiggsfieldCLIError(
                f"higgsfield {' '.join(args)} did not return JSON: {out[:300]}"
            ) from exc

    # ------------------------------------------------------------------
    # Catalogue
    # ------------------------------------------------------------------

    def models(self) -> list[dict[str, Any]]:
        """Return the account's model catalogue (job_type / type / display_name)."""
        data = self.run(["model", "list"])
        if isinstance(data, dict):
            data = data.get("models", [])
        return [m for m in data if isinstance(m, dict)]

    def models_of_type(self, model_type: str) -> list[str]:
        """Job types available for a catalogue type ('image', 'video', ...)."""
        return [
            m["job_type"]
            for m in self.models()
            if m.get("type") == model_type and m.get("job_type")
        ]

    def cost_credits(self, job_type: str, prompt: str, extra: list[str] | None = None) -> float:
        """Ask the CLI what a generation would cost, in credits."""
        args = ["generate", "cost", job_type, "--prompt", prompt]
        if extra:
            args.extend(extra)
        data = self.run(args, timeout=120)
        if isinstance(data, list) and data:
            data = data[0]
        if isinstance(data, dict):
            for key in ("credits", "cost", "credit_cost"):
                if key in data:
                    return float(data[key])
        return 0.0

    def model_params(self, job_type: str) -> dict[str, Any]:
        """Accepted params for a job type, as {name: spec}.

        Models differ in what they take — seed_audio has no ``duration``,
        elevenlabs_music_v2_5 requires one — so params are filtered against
        this before they are sent.
        """
        data = self.run(["model", "get", job_type], timeout=60)
        if isinstance(data, list) and data:
            data = data[0]
        params = (data or {}).get("params") or []
        return {p["name"]: p for p in params if isinstance(p, dict) and p.get("name")}

    def filter_params(self, job_type: str, params: dict[str, Any]) -> dict[str, Any]:
        """Keep only the params this job type accepts."""
        if not params:
            return {}
        accepted = self.model_params(job_type)
        return {k: v for k, v in params.items() if k in accepted and v is not None}

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------

    def generate(
        self,
        job_type: str,
        prompt: str,
        params: dict[str, Any] | None = None,
        media: list[tuple[str, str]] | None = None,
        wait: bool = True,
        timeout: int | None = None,
    ) -> list[dict[str, Any]]:
        """Create a generation job and (by default) wait for it to finish.

        *media* is a list of ``(flag, path)`` pairs — the CLI exposes several
        distinct media flags (``--image-references``, ``--video-references``,
        ``--start-image``, ``--end-image``) and accepts local paths, which it
        uploads itself.

        Returns the list of completed job dicts, each carrying at least
        ``result_url``.
        """
        args = ["generate", "create", job_type, "--prompt", prompt]
        for key, value in (params or {}).items():
            if value is None:
                continue
            args.extend([f"--{key}", str(value)])
        for flag, path in media or []:
            args.extend([flag, str(path)])
        if wait:
            args.extend(
                ["--wait", "--wait-timeout", f"{int((timeout or self.timeout) / 60)}m"]
            )

        data = self.run(args, timeout=(timeout or self.timeout) + 120)
        if isinstance(data, dict):
            data = [data]
        jobs = [j for j in (data or []) if isinstance(j, dict)]
        failed = [j for j in jobs if j.get("status") not in (None, "completed", "succeeded")]
        if failed and not jobs:
            raise HiggsfieldCLIError(f"Higgsfield job failed: {failed}")
        return jobs

    @staticmethod
    def result_urls(jobs: list[dict[str, Any]]) -> list[str]:
        """Every downloadable URL from a job list, best quality first."""
        urls: list[str] = []
        for job in jobs:
            for key in ("result_url", "min_result_url", "url", "output_url"):
                url = job.get(key)
                if url and url not in urls:
                    urls.append(url)
            for item in job.get("results") or []:
                url = item.get("url") if isinstance(item, dict) else item
                if url and url not in urls:
                    urls.append(url)
        return urls

    @staticmethod
    def download(url: str, dest: Path) -> Path:
        """Download a result URL to *dest*."""
        import requests

        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.suffix:
            suffix = Path(url.split("?")[0]).suffix or ".bin"
            dest = dest.with_suffix(suffix)
        resp = requests.get(url, timeout=300)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
        return dest
