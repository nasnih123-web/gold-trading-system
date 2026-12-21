# AI Providers (design only — no API calls, no keys)

Gateway interface: `app/modules/ai/interfaces.py::LLMProvider`. Providers in priority order: OpenRouter, Groq, any OpenAI-compatible API with a usable free tier (free-tier limits change often; verify at time of setup).

Requirements implemented in Phase 1: key in Windows Credential Manager, provider/model selection, timeout, retry with jitter, rate-limit handling, circuit breaker, token & cost accounting, fallback provider, error history (UI already present on AI Center).

Hard rules: AI is never in the per-tick path; AI output is a *draft* that must pass schema validation; RiskEngine is final; prompt context excludes credentials and account numbers.
