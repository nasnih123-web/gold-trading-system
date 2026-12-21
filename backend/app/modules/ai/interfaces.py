"""Interface for the ai module. Provider-agnostic LLM gateway (OpenRouter, Groq, ...). Not in tick hot path."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LLMProvider(Protocol):
    async def complete(self, messages: list[dict], model: str, timeout_s: float) -> dict: ...
    def name(self) -> str: ...
