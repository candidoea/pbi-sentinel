"""Cliente HTTP para Ollama — com timeout adaptativo e budget total."""
from __future__ import annotations
import time
import httpx

# Timeout por chamada individual
DEFAULT_TIMEOUT = 300      # llama3.2:1b
LARGE_MODEL_TIMEOUT = 600  # qwen2.5-coder:7b e modelos ≥7b

# Budget total de tempo LLM por auditoria
BUDGET_TOTAL = {
    "default": 300,   # llama3.2:1b — máximo acumulado
    "large":   600,   # qwen2.5-coder:7b — máximo acumulado
}


def _get_timeout(model: str) -> int:
    model_lower = (model or "").lower()
    if any(s in model_lower for s in ("7b", "13b", "30b", "70b", "coder")):
        return LARGE_MODEL_TIMEOUT
    return DEFAULT_TIMEOUT


def _get_budget(model: str) -> int:
    model_lower = (model or "").lower()
    if any(s in model_lower for s in ("7b", "13b", "30b", "70b", "coder")):
        return BUDGET_TOTAL["large"]
    return BUDGET_TOTAL["default"]


class OllamaClient:
    """
    Cliente Ollama com controle de timeout por chamada e budget total.
    Instancie uma vez por auditoria para acumular o tempo gasto.
    """

    def __init__(self, base_url: str = "http://localhost:11434", model: str = ""):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._elapsed_llm: float = 0.0
        self._budget = _get_budget(model)
        self._budget_exceeded = False

    @property
    def elapsed(self) -> float:
        return self._elapsed_llm

    @property
    def budget_exceeded(self) -> bool:
        return self._budget_exceeded

    def _remaining_budget(self) -> float:
        return max(0.0, self._budget - self._elapsed_llm)

    def classify(
        self,
        prompt: str,
        model: str = "",
        as_json: bool = True,
    ) -> dict:
        effective_model = model or self.model
        per_call_timeout = _get_timeout(effective_model)
        remaining = self._remaining_budget()

        if self._budget_exceeded or remaining <= 0:
            self._budget_exceeded = True
            return {
                "status": "AVISO",
                "justificativa": (
                    f"Budget LLM esgotado ({self._budget}s acumulados). "
                    "Diagnóstico pulado — revise manualmente."
                ),
            }

        effective_timeout = min(per_call_timeout, remaining)

        payload: dict = {
            "model": effective_model,
            "prompt": prompt,
            "stream": False,
        }
        if as_json:
            payload["format"] = "json"

        t0 = time.monotonic()
        try:
            resp = httpx.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=effective_timeout,
            )
            elapsed = time.monotonic() - t0
            self._elapsed_llm += elapsed

            if self._elapsed_llm >= self._budget:
                self._budget_exceeded = True

            resp.raise_for_status()
            data = resp.json()
            raw = data.get("response", "")

            if as_json:
                import json
                try:
                    return json.loads(raw)
                except Exception:
                    return {"status": "AVISO", "justificativa": raw[:200]}
            return {"status": "ATENDE", "justificativa": raw}

        except httpx.TimeoutException:
            elapsed = time.monotonic() - t0
            self._elapsed_llm += elapsed
            if self._elapsed_llm >= self._budget:
                self._budget_exceeded = True
            return {
                "status": "AVISO",
                "justificativa": (
                    f"Timeout na chamada LLM ({effective_timeout:.0f}s). "
                    "Diagnóstico não gerado — revise manualmente."
                ),
            }
        except Exception as exc:
            elapsed = time.monotonic() - t0
            self._elapsed_llm += elapsed
            return {
                "status": "AVISO",
                "justificativa": f"Erro na chamada LLM: {exc}",
            }

    def generate_text(self, prompt: str, model: str = "") -> str:
        result = self.classify(prompt, model=model, as_json=False)
        return result.get("justificativa", "")


# ── Funções standalone para compatibilidade com código existente ──────────────

def _default_client(ollama_url: str, model: str) -> OllamaClient:
    return OllamaClient(base_url=ollama_url, model=model)


def classify(
    prompt: str,
    ollama_url: str = "http://localhost:11434",
    model: str = "llama3.2:1b",
    as_json: bool = True,
) -> dict:
    return _default_client(ollama_url, model).classify(prompt, as_json=as_json)


def generate_text(
    prompt: str,
    ollama_url: str = "http://localhost:11434",
    model: str = "llama3.2:1b",
) -> str:
    return _default_client(ollama_url, model).generate_text(prompt)