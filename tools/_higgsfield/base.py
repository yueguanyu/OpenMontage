"""Shared base class for the registry tools that drive the higgsfield CLI.

Split into one tool per capability so the selector can rank them independently:
image generation and video generation are different buys, with different
models, latency and failure modes.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from tools._higgsfield.cli import (
    CREDITS_TO_USD,
    HiggsfieldCLI,
    HiggsfieldCLIError,
)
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


class HiggsfieldCLITool(BaseTool):
    """Common behaviour for higgsfield CLI-backed generation tools."""

    tier = ToolTier.GENERATE
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.STOCHASTIC
    runtime = ToolRuntime.API
    provider = "higgsfield_cli"
    dependencies = []
    agent_skills = ["ai-video-gen"]
    resource_profile = ResourceProfile(
        cpu_cores=1, ram_mb=256, vram_mb=0, disk_mb=500, network_required=True
    )
    retry_policy = RetryPolicy(max_retries=1, retryable_errors=["timeout"])
    quality_score = 0.8

    #: catalogue type used to look up available job types
    catalogue_type = "image"
    #: default job type when the caller does not pick one
    default_job_type = ""
    #: default timeout for a generation, in seconds
    default_timeout = 900

    def __init__(self) -> None:
        self.cli = HiggsfieldCLI(timeout=self.default_timeout)

    # ------------------------------------------------------------------
    # Status / cost
    # ------------------------------------------------------------------

    def get_status(self) -> ToolStatus:
        if not self.cli.binary_path():
            return ToolStatus.UNAVAILABLE
        if not self.cli.is_available():
            return ToolStatus.UNAVAILABLE
        return ToolStatus.AVAILABLE

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        """Cost in USD, from the CLI's own credit estimate when possible."""
        prompt = str(inputs.get("prompt", ""))
        job_type = inputs.get("model") or self.default_job_type
        if not prompt or not job_type:
            return 0.0
        try:
            credits = self.cli.cost_credits(job_type, prompt)
        except HiggsfieldCLIError:
            return 0.0
        return round(credits * CREDITS_TO_USD, 4)

    def estimate_runtime(self, inputs: dict[str, Any]) -> float:
        return float(self.default_timeout)

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    def _run_generation(
        self,
        inputs: dict[str, Any],
        media: list[tuple[str, str]],
        suffix: str,
        extra_params: dict[str, Any] | None = None,
    ) -> ToolResult:
        start = time.time()
        prompt = str(inputs.get("prompt", ""))
        job_type = inputs.get("model") or self.default_job_type
        output_path = Path(
            inputs.get("output_path") or f"assets/generated/{self.name}-{int(time.time())}{suffix}"
        )

        params = {
            k: v
            for k, v in (inputs.get("params") or {}).items()
            if v is not None
        }
        for key in ("aspect_ratio", "duration", "resolution", "seed"):
            if inputs.get(key) is not None:
                params.setdefault(key, inputs[key])
        # Caller-supplied params (already filtered against the model) win.
        params.update({k: v for k, v in (extra_params or {}).items() if v is not None})

        try:
            jobs = self.cli.generate(
                job_type=job_type,
                prompt=prompt,
                params=params,
                media=media,
                timeout=int(inputs.get("timeout_seconds") or self.default_timeout),
            )
        except HiggsfieldCLIError as exc:
            return ToolResult(success=False, error=str(exc))

        urls = self.cli.result_urls(jobs)
        if not urls:
            return ToolResult(
                success=False,
                error=f"Higgsfield job {job_type} returned no result URL.",
            )

        try:
            saved = self.cli.download(urls[0], output_path)
        except Exception as exc:  # noqa: BLE001 - surfaced as a tool error
            return ToolResult(success=False, error=f"Failed to download result: {exc}")

        return ToolResult(
            success=True,
            data={
                "provider": self.provider,
                "model": job_type,
                "prompt": prompt,
                "operation": inputs.get("operation"),
                "output": str(saved),
                "output_path": str(saved),
                "job_ids": [j.get("id") for j in jobs if j.get("id")],
                "result_urls": urls,
                "params": params,
            },
            artifacts=[str(saved)],
            cost_usd=self.estimate_cost(inputs),
            duration_seconds=round(time.time() - start, 2),
            model=job_type,
        )
