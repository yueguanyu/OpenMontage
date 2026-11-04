"""ComfyUI image generation via a local or remote ComfyUI server.

Default workflow: FLUX 2 Dev (NVFP4) with Mistral text encoder.
Supports custom workflows via the ``workflow_json`` input.
"""

from __future__ import annotations

import json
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
from tools._comfyui.client import ComfyUIClient, ComfyUIError
from tools._comfyui.library import (
    default_workflow_key,
    descriptor_models,
    get_descriptor,
    list_workflow_keys,
    resolve_default_workflow,
    resolve_workflow_file,
)
from tools._comfyui.metadata import (
    BUNDLED_MODEL_STACKS,
    COMFYUI_SETUP_OFFER,
    missing_models_payload,
    model_stack,
    workflow_hash,
)

_WORKFLOWS = Path(__file__).resolve().parent.parent / "_comfyui" / "workflows"

# Models required by the bundled flux2-txt2img workflow
_REQUIRED_MODELS = [
    "flux2-dev-nvfp4.safetensors",
    "mistral_3_small_flux2_fp4_mixed.safetensors",
    "flux2-vae.safetensors",
]


class ComfyUIImage(BaseTool):
    name = "comfyui_image"
    version = "0.1.0"
    tier = ToolTier.GENERATE
    capability = "image_generation"
    provider = "comfyui"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.SEEDED
    runtime = ToolRuntime.LOCAL_GPU

    dependencies = []  # checked at runtime via server health
    setup_offer = COMFYUI_SETUP_OFFER
    install_instructions = (
        "Start a ComfyUI server and set COMFYUI_SERVER_URL "
        "(default http://localhost:8188).\n"
        "See https://github.com/comfyanonymous/ComfyUI for setup.\n"
        "Running a separate ComfyUI instance for images? Set COMFYUI_IMAGE_SERVER_URL "
        "instead -- it takes priority over COMFYUI_SERVER_URL for this tool only."
    )
    agent_skills = ["comfyui", "flux-best-practices"]

    capabilities = ["text_to_image"]
    supports = {
        "seed": True,
        "custom_size": True,
        "custom_workflow": True,
        "custom_output_node": True,
        "offline": True,
    }
    best_for = [
        "local GPU generation without API costs",
        "Blackwell / DGX Spark hardware where diffusers is unsupported",
        "full control over sampling via custom ComfyUI workflows",
    ]
    not_good_for = [
        "setups without a running ComfyUI server",
        "CPU-only machines",
    ]
    fallback = "flux_image"
    fallback_tools = ["flux_image", "local_diffusion", "openai_image"]

    input_schema = {
        "type": "object",
        "required": ["prompt"],
        "properties": {
            "prompt": {"type": "string", "description": "Text prompt for image generation"},
            "width": {"type": "integer", "default": 1024},
            "height": {"type": "integer", "default": 1024},
            "steps": {"type": "integer", "default": 20},
            "guidance": {"type": "number", "default": 3.5},
            "seed": {"type": "integer", "description": "Random if omitted"},
            "output_path": {"type": "string", "description": "Where to save the image"},
            "workflow_json": {
                "type": "string",
                "description": "Optional full ComfyUI workflow JSON. Requires output_node.",
            },
            "workflow_path": {
                "type": "string",
                "description": "Optional path to a ComfyUI workflow JSON file. Requires output_node.",
            },
            "workflow_key": {
                "type": "string",
                "description": (
                    "Key of a workflow in the shared library "
                    "(tools/_comfyui/workflows/). Resolved by file stem, so "
                    "'qwen-image-2.1-t2i' finds qwen-image-2.1-t2i.json. "
                    "Requires output_node."
                ),
            },
            "workflow_prompt_node": {
                "type": "string",
                "description": (
                    "Node id in a custom workflow whose prompt input should "
                    "receive this call's prompt — lets one exported workflow be "
                    "reused for every shot."
                ),
            },
            "workflow_prompt_input": {
                "type": "string",
                "default": "text",
                "description": "Input name on that node (usually 'text').",
            },
            "output_node": {
                "type": "string",
                "description": "ComfyUI output node ID for custom workflow_json/workflow_path.",
            },
            "workflow_name": {
                "type": "string",
                "description": "Optional human-readable provenance label for a custom workflow.",
            },
            "workflow_model": {
                "type": "string",
                "description": "Optional model/provenance label for a custom workflow.",
            },
            "workflow_model_stack": {
                "type": "array",
                "description": (
                    "Optional provenance metadata for custom workflow dependencies. "
                    "Items should include name, role, quantization, and LoRA strengths when known."
                ),
                "items": {"type": "object"},
            },
        },
    }

    resource_profile = ResourceProfile(
        cpu_cores=2, ram_mb=8000, vram_mb=8000, disk_mb=500, network_required=False,
    )
    retry_policy = RetryPolicy(max_retries=1, retryable_errors=["timeout"])
    idempotency_key_fields = ["prompt", "width", "height", "steps", "seed"]
    side_effects = ["writes image file to output_path"]
    user_visible_verification = ["Inspect generated image for quality and prompt adherence"]

    def __init__(self) -> None:
        self._client = ComfyUIClient(capability="image")

    def get_status(self) -> ToolStatus:
        if not self._client.is_available():
            return ToolStatus.UNAVAILABLE
        _, missing = self._client.check_models(self._default_models())
        if missing:
            return ToolStatus.DEGRADED
        return ToolStatus.AVAILABLE

    @staticmethod
    def _default_models() -> list[str]:
        """Models required by the workflow this instance will actually run."""
        resolved = resolve_default_workflow("image")
        if resolved:
            _key, _path, descriptor = resolved
            required, _optional = descriptor_models(descriptor)
            if required:
                return required
        return list(_REQUIRED_MODELS)

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        return 0.0

    def estimate_runtime(self, inputs: dict[str, Any]) -> float:
        return float(inputs.get("steps", 20)) * 1.5

    def get_info(self) -> dict[str, Any]:
        info = super().get_info()
        info["setup_offer"] = self.setup_offer
        key = default_workflow_key("image")
        info["default_workflow"] = key
        info["bundled_model_stack"] = BUNDLED_MODEL_STACKS.get(
            key, BUNDLED_MODEL_STACKS["flux2-txt2img"]
        )
        return info

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        custom_workflow = bool(
            inputs.get("workflow_json")
            or inputs.get("workflow_path")
            or inputs.get("workflow_key")
        )
        if custom_workflow and not inputs.get("output_node"):
            return ToolResult(
                success=False,
                error=(
                    "Custom ComfyUI workflows require output_node so OpenMontage "
                    "knows which ComfyUI node to download artifacts from."
                ),
            )

        if not self._client.is_available():
            return ToolResult(
                success=False,
                error=self._client.unavailable_reason(),
            )

        if not custom_workflow:
            default_key = default_workflow_key("image")
            required = self._default_models()
            _, missing = self._client.check_models(required)
            if missing:
                return ToolResult(
                    success=False,
                    data=missing_models_payload(
                        missing,
                        workflow_key=default_key,
                        workflow_name=f"{default_key}.json",
                    ),
                    error=(
                        f"ComfyUI server is running but missing required models: "
                        f"{', '.join(missing)}.\n"
                        f"See data.missing_models for destination hints and download URLs."
                    ),
                )

        start = time.time()
        seed = inputs.get("seed") or ComfyUIClient.random_seed()
        width = inputs.get("width", 1024)
        height = inputs.get("height", 1024)
        steps = inputs.get("steps", 20)
        guidance = inputs.get("guidance", 3.5)
        output_path = Path(inputs.get("output_path", f"comfyui_image_{seed}.png"))

        try:
            if custom_workflow:
                workflow = self._load_custom_workflow(inputs)
                output_node = str(inputs["output_node"])
            else:
                workflow, output_node = self._load_default_workflow(
                    inputs,
                    width=width,
                    height=height,
                    steps=steps,
                    guidance=guidance,
                    seed=seed,
                    filename_prefix=output_path.stem,
                )

            provenance = self._workflow_provenance(
                inputs, custom_workflow, output_node, workflow
            )
            paths = self._client.generate(
                workflow, output_node=output_node, dest=output_path, timeout=600,
            )

        except ComfyUIError as exc:
            return ToolResult(success=False, error=str(exc))
        except Exception as exc:
            return ToolResult(success=False, error=f"ComfyUI image generation failed: {exc}")

        model_name = self._model_name(inputs, custom_workflow)
        return ToolResult(
            success=True,
            data={
                "provider": "comfyui",
                "model": model_name,
                "prompt": inputs["prompt"],
                "width": width,
                "height": height,
                "steps": steps,
                "guidance": guidance,
                "output": str(paths[0]),
                "format": "png",
                "workflow_provenance": provenance,
            },
            artifacts=[str(p) for p in paths],
            cost_usd=0.0,
            duration_seconds=round(time.time() - start, 2),
            seed=seed,
            model=model_name,
        )

    @staticmethod
    def _load_default_workflow(
        inputs: dict[str, Any],
        *,
        width: int,
        height: int,
        steps: int,
        guidance: float,
        seed: int,
        filename_prefix: str,
    ) -> tuple[dict, str]:
        """Load the default workflow and inject the call's parameters.

        The default is chosen by ``COMFYUI_DEFAULT_IMAGE_WORKFLOW`` (or the
        generic ``COMFYUI_DEFAULT_WORKFLOW``) and falls back to the bundled
        FLUX.2 template. The descriptor decides which node receives the
        prompt, the size, the steps, the seed and the output filename.
        """
        resolved = resolve_default_workflow("image")
        if resolved is None:
            key = default_workflow_key("image")
            raise ComfyUIError(
                f"Default image workflow {key!r} could not be resolved from "
                f"{_WORKFLOWS}. Available: {list_workflow_keys()}"
            )
        key, path, descriptor = resolved
        workflow = ComfyUIClient.load_workflow(path)

        values = {
            "prompt": inputs["prompt"],
            "width": width,
            "height": height,
            "steps": steps,
            "guidance": guidance,
            "seed": seed,
            "batch_size": 1,
            "filename_prefix": filename_prefix,
        }
        patches: dict[str, dict[str, Any]] = {}
        for spec in descriptor.get("patch", []):
            param = spec.get("param")
            node = str(spec.get("node"))
            node_input = spec.get("input")
            if not param or node_input is None or param not in values:
                continue
            patches.setdefault(node, {})[str(node_input)] = values[param]
        if patches:
            workflow = ComfyUIClient.patch_workflow(workflow, patches)

        output_node = str(descriptor.get("output_node") or "13")
        return workflow, output_node

    @staticmethod
    def _load_custom_workflow(inputs: dict[str, Any]) -> dict:
        if inputs.get("workflow_json"):
            workflow = json.loads(inputs["workflow_json"])
        elif inputs.get("workflow_key"):
            path = resolve_workflow_file(str(inputs["workflow_key"]))
            if path is None:
                raise ComfyUIError(
                    f"Unknown workflow_key {inputs['workflow_key']!r}. "
                    f"Available: {list_workflow_keys()}"
                )
            workflow = ComfyUIClient.load_workflow(path)
        else:
            workflow = ComfyUIClient.load_workflow(Path(inputs["workflow_path"]))
        # Inject the pipeline's prompt into the workflow's own prompt input, so
        # one exported workflow can be reused across shots without editing it.
        node_id = inputs.get("workflow_prompt_node")
        if node_id:
            input_name = inputs.get("workflow_prompt_input") or "text"
            if str(node_id) not in workflow:
                raise ComfyUIError(
                    f"workflow_prompt_node {node_id!r} is not in the workflow. "
                    f"Available nodes: {list(workflow.keys())}"
                )
            workflow = ComfyUIClient.patch_workflow(
                workflow, {str(node_id): {input_name: inputs.get("prompt", "")}}
            )
        return workflow

    @staticmethod
    def _model_name(inputs: dict[str, Any], custom_workflow: bool) -> str:
        if not custom_workflow:
            return "flux2-dev-nvfp4"
        return (
            inputs.get("workflow_model")
            or inputs.get("model")
            or inputs.get("workflow_name")
            or "custom-comfyui-workflow"
        )

    @staticmethod
    def _workflow_provenance(
        inputs: dict[str, Any],
        custom_workflow: bool,
        output_node: str,
        workflow: dict[str, Any],
    ) -> dict[str, Any]:
        if not custom_workflow:
            return {
                "source": "bundled",
                "workflow": "flux2-txt2img.json",
                "workflow_hash_sha256": workflow_hash(workflow),
                "model_stack": model_stack("flux2-txt2img", inputs),
                "output_node": output_node,
            }
        return {
            "source": "user_supplied",
            "workflow_name": inputs.get("workflow_name"),
            "workflow_path": inputs.get("workflow_path"),
            "model": inputs.get("workflow_model") or inputs.get("model"),
            "workflow_hash_sha256": workflow_hash(workflow),
            "model_stack": model_stack(None, inputs),
            "model_stack_source": (
                "caller_supplied"
                if inputs.get("workflow_model_stack")
                else "unknown_custom_workflow"
            ),
            "output_node": output_node,
        }
