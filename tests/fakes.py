"""Test doubles for exercising the real Google ADK agent pipeline offline.

``FakeLlm`` lets tests drive the actual ``agents/coordinator.py`` orchestration
(ParallelAgent + SequentialAgent, session state routing, output_schema
validation) without any network access or Gemini API key. Only the model
call itself is faked; everything else (Runner, SessionService, ADK's
instruction templating and output-key wiring) is real.
"""

from __future__ import annotations

import json
from collections.abc import Callable

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types


class FakeLlm(BaseLlm):
    """A ``BaseLlm`` whose response is computed by a plain Python callback.

    The callback receives the resolved system instruction text for the
    current agent turn (after ADK's ``{state_key}`` templating has already
    been applied) and returns either a plain string or a dict. Dicts are
    JSON-encoded automatically, which is what a real Gemini call would
    produce for an agent with ``output_schema`` set.
    """

    responder: Callable[[str], object]

    async def generate_content_async(self, llm_request, stream: bool = False):
        system_instruction = _extract_system_instruction(llm_request)
        response = self.responder(system_instruction)
        text = json.dumps(response) if isinstance(response, dict) else str(response)

        yield LlmResponse(
            content=types.Content(role="model", parts=[types.Part(text=text)]),
            partial=False,
        )


def _extract_system_instruction(llm_request) -> str:
    if llm_request.config and llm_request.config.system_instruction:
        instruction = llm_request.config.system_instruction
        return instruction if isinstance(instruction, str) else str(instruction)
    return ""


def patch_agent_models(agent, fake_llm: FakeLlm) -> None:
    """Recursively replace every sub-agent's model with ``fake_llm``."""
    if hasattr(agent, "model"):
        agent.model = fake_llm
    for sub_agent in getattr(agent, "sub_agents", None) or []:
        patch_agent_models(sub_agent, fake_llm)
