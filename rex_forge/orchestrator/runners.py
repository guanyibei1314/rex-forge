"""Pluggable AgentRunner interfaces: Antigravity Subagent Bridge + OpenAI / Anthropic / Gemini / Ollama APIs."""

from __future__ import annotations

import json
import os
import urllib.request
from abc import ABC, abstractmethod
from typing import Any

from rex_forge.core.models import AgentRole
from rex_forge.orchestrator.protocols import AGENT_PROMPTS


class BaseAgentRunner(ABC):
    """Abstract interface for invoking a fresh-context hardware engineering agent."""

    @abstractmethod
    def run_turn(self, role: AgentRole, task_brief: str, context_snapshot: dict[str, Any]) -> dict[str, Any]:
        """Execute a single isolated agent turn with a fresh context window."""


class SubagentBridgeRunner(BaseAgentRunner):
    """Generates self-contained fresh-context prompts for Antigravity native subagents (`invoke_subagent`)."""

    def run_turn(self, role: AgentRole, task_brief: str, context_snapshot: dict[str, Any]) -> dict[str, Any]:
        prompt = (
            f"=== FRESH CONTEXT HARDWARE ITERATION BRIEF ({role.value.upper()}) ===\n"
            f"Task:\n{task_brief}\n\n"
            f"Current Ledger Snapshot (JSON):\n{json.dumps(context_snapshot, indent=2)}\n"
        )
        return {
            "mode": "antigravity_subagent",
            "role": role.value,
            "system_prompt": AGENT_PROMPTS[role],
            "prompt": prompt,
        }


class OpenAICompatibleRunner(BaseAgentRunner):
    """Standalone HTTP runner compatible with OpenAI, OpenRouter, DeepSeek, Grok, and local Ollama."""

    def __init__(
        self,
        model: str = "gpt-4o",
        base_url: str | None = None,
        api_key: str | None = None,
    ):
        self.model = model
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")

    def run_turn(self, role: AgentRole, task_brief: str, context_snapshot: dict[str, Any]) -> dict[str, Any]:
        if not self.api_key and "localhost" not in self.base_url and "127.0.0.1" not in self.base_url:
            raise RuntimeError("OPENAI_API_KEY not set for OpenAICompatibleRunner.")
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": AGENT_PROMPTS[role]},
                {
                    "role": "user",
                    "content": f"{task_brief}\n\nCurrent Engineering Ledger State:\n{json.dumps(context_snapshot, indent=2)}",
                },
            ],
            "temperature": 0.2,
        }
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return {
            "mode": "openai_compatible",
            "model": self.model,
            "role": role.value,
            "response": data["choices"][0]["message"]["content"],
        }
