"""Tests for the Nous-Sentinel-3/4 non-agentic warning detector.

Prior to this check, the warning fired on any model whose name contained
``"sentinel"`` anywhere (case-insensitive). That false-positived on unrelated
local Modelfiles such as ``sentinel-brain:qwen3-14b-ctx16k`` — a tool-capable
Qwen3 wrapper that happens to live under the "sentinel" tag namespace.

``is_nous_sentinel_non_agentic`` should only match the actual Nous Research
Sentinel-3 / Sentinel-4 chat family.
"""

from __future__ import annotations

import pytest

from sentinel_cli.model_switch import (
    _SENTINEL_MODEL_WARNING,
    _check_sentinel_model_warning,
    is_nous_sentinel_non_agentic,
)


@pytest.mark.parametrize(
    "model_name",
    [
        "NousResearch/Sentinel-3-Llama-3.1-70B",
        "NousResearch/Sentinel-3-Llama-3.1-405B",
        "sentinel-3",
        "Sentinel-3",
        "sentinel-4",
        "sentinel-4-405b",
        "sentinel_4_70b",
        "openrouter/sentinel3:70b",
        "openrouter/nousresearch/sentinel-4-405b",
        "NousResearch/Sentinel3",
        "sentinel-3.1",
    ],
)
def test_matches_real_nous_sentinel_chat_models(model_name: str) -> None:
    assert is_nous_sentinel_non_agentic(model_name), (
        f"expected {model_name!r} to be flagged as Nous Sentinel 3/4"
    )
    assert _check_sentinel_model_warning(model_name) == _SENTINEL_MODEL_WARNING


