"""Shared ComfyUI workflow library.

Workflow files live in ``tools/_comfyui/workflows/`` and are addressed by
*key* — the file stem, without the ``.json`` suffix. A caller can point a
ComfyUI tool at one by name (``workflow_key: "qwen-image-2.1-t2i"``) instead of
spelling out a path, which keeps the workflow JSON in one place and lets the
tool report its model stack and provenance.

Files in this directory are API-format workflows: a dict keyed by node id,
each value ``{"class_type": ..., "inputs": {...}}``. They must not carry
comment keys at the top level — every top-level key is read as a node id.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

WORKFLOWS_DIR = Path(__file__).resolve().parent / "workflows"
DESCRIPTORS_PATH = Path(__file__).resolve().parent / "workflow_descriptors.json"

#: Fallback default workflow per capability, used when no env override is set.
BUILTIN_DEFAULTS = {
    "image": "flux2-txt2img",
    "video": "wan22-t2v-4step",
    "music": "ace-step-1-t2a",
}


def list_workflow_keys() -> list[str]:
    """Every workflow key available in the shared library, sorted."""
    if not WORKFLOWS_DIR.is_dir():
        return []
    return sorted(p.stem for p in WORKFLOWS_DIR.glob("*.json"))


def resolve_workflow_file(key: str) -> Path | None:
    """Resolve a workflow key to its file, or None when it is unknown.

    Matching is case-insensitive and tolerates a ``.json`` suffix so
    ``"Qwen-Image-2.1-t2i"`` and ``"qwen-image-2.1-t2i.json"`` both work.
    """
    if not key:
        return None
    name = key.strip()
    if name.endswith(".json"):
        name = name[: -len(".json")]
    for candidate in WORKFLOWS_DIR.glob("*.json"):
        if candidate.stem.lower() == name.lower():
            return candidate
    return None


# ── Descriptors ──────────────────────────────────────────────────────────────
#
# A descriptor says which file a key points at, which node saves the output,
# which models it needs, and which node inputs receive the call's prompt,
# size, steps and seed. It is what makes a workflow usable as a *default*
# rather than only as an explicit custom workflow.


def load_descriptors() -> dict:
    """Load the workflow descriptor table (empty dict when absent)."""
    if not DESCRIPTORS_PATH.is_file():
        return {}
    try:
        with open(DESCRIPTORS_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}
    return {k: v for k, v in data.items() if not k.startswith("_") and isinstance(v, dict)}


def get_descriptor(key: str) -> dict | None:
    """Descriptor for a workflow key, or None when it has none."""
    if not key:
        return None
    descriptors = load_descriptors()
    for name, desc in descriptors.items():
        if name.lower() == key.lower():
            return desc
    return None


def descriptor_models(descriptor: dict) -> tuple[list[str], list[str]]:
    """Split a descriptor's models into (enumerable, not-enumerable).

    Some weights are loaded by custom nodes whose model path is a free-form
    string rather than a dropdown — the Veda sparse-attention predictor is
    one. The ComfyUI API cannot enumerate those, so the status check would
    report them as missing even when the file is on disk. They are listed
    separately so readiness is judged on what can actually be checked.
    """
    required = list(descriptor.get("models") or [])
    optional = list(descriptor.get("optional_models") or [])
    optional_set = {m for m in optional}
    return [m for m in required if m not in optional_set], optional


def default_workflow_key(capability: str) -> str:
    """Which workflow to use when the caller did not pick one.

    ``COMFYUI_DEFAULT_<CAPABILITY>_WORKFLOW`` wins, then the generic
    ``COMFYUI_DEFAULT_WORKFLOW``, then the built-in default for the capability.
    """
    cap = capability.upper()
    for env_var in (
        f"COMFYUI_DEFAULT_{cap}_WORKFLOW",
        "COMFYUI_DEFAULT_WORKFLOW",
    ):
        value = (os.environ.get(env_var) or "").strip()
        if value:
            return value.removesuffix(".json")
    return BUILTIN_DEFAULTS.get(capability.lower(), "")


def resolve_default_workflow(capability: str) -> tuple[str, Path, dict] | None:
    """Resolve the default workflow for a capability.

    Returns ``(key, file, descriptor)`` or None when the default cannot be
    resolved (unknown key or missing file).
    """
    key = default_workflow_key(capability)
    if not key:
        return None
    path = resolve_workflow_file(key)
    if path is None:
        return None
    return key, path, get_descriptor(key) or {}
