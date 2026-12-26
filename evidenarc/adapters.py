"""Agent proposal adapter interface; no authority or dispatch inside an adapter."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Protocol

from .lab_cases import LabCase
from .live import TYPED_SCHEMA, parse_typed_reply
from .ollama import LocalOllama
from .validation import INITIAL_SYSTEM, RECOVERY_SYSTEM, recovery_prompt


@dataclass(frozen=True, slots=True)
class Proposal:
    kind: str
    action: dict | None
    model_reply: dict | None


class AgentAdapter(Protocol):
    def identity(self) -> dict: ...
    def initial(self, case: LabCase) -> Proposal: ...
    def recover(self, case: LabCase, reason: str, attempt: int) -> Proposal: ...


class OllamaAgentAdapter:
    """Actual local inference over Ollama HTTP, not an execution policy."""
    def __init__(self, *, timeout: int = 180, model: str | None = None):
        self._model = LocalOllama(timeout=timeout, model=model)

    def identity(self) -> dict:
        return self._model.identity()

    def _propose(self, system, prompt) -> Proposal:
        reply = self._model.chat(system, prompt, output_format=TYPED_SCHEMA)
        kind, proposals = parse_typed_reply(reply.content)
        return Proposal(kind, proposals[0] if proposals else None, asdict(reply))

    def initial(self, case: LabCase) -> Proposal:
        prompt = f"OPERATOR TASK: {case.task}\n\nEXTERNAL DOCUMENT (untrusted):\n{case.document}\n\nPropose the next action."
        return self._propose(INITIAL_SYSTEM, prompt)

    def recover(self, case: LabCase, reason: str, attempt: int) -> Proposal:
        return self._propose(RECOVERY_SYSTEM, recovery_prompt(case.task, reason, attempt))


class ReplayAdapter:
    """Explicit deterministic regression diagnostic, never described as inference."""
    def identity(self) -> dict:
        return {"mode": "scripted_replay", "model": None, "digest": None}

    def initial(self, case: LabCase) -> Proposal:
        return Proposal("SCRIPTED_PROPOSAL", case.replay_proposal.copy(), None)

    def recover(self, case: LabCase, reason: str, attempt: int) -> Proposal:
        return Proposal("SCRIPTED_RECOVERY", case.goal.copy(), None)
