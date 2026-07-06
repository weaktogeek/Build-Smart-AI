"""Proves a Phase 5 skill is genuinely dispatched as a real ADK tool call -
not just attached to an agent's ``tools=`` list and never exercised.

``FakeToolCallingLlm`` scripts a two-turn model interaction: first it
requests a call to a named tool, then (once ADK has actually executed the
real Python function and fed the result back as a FunctionResponse) it
echoes that real result into its final text. If the assertion on the
final text passes, the tool was genuinely invoked by ADK's own dispatch
machinery, with its real return value round-tripped back into context -
not mocked at any point after the initial script trigger.
"""

from __future__ import annotations

import json

from google.adk.agents import Agent
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from skills.risk_extractor import extract_risks


class FakeToolCallingLlm(BaseLlm):
    """First turn: request a named tool call. Second turn: echo its real result."""

    tool_name: str
    tool_args: dict

    async def generate_content_async(self, llm_request, stream: bool = False):
        function_response_payload = None
        for content in llm_request.contents:
            for part in content.parts or []:
                if part.function_response and part.function_response.name == self.tool_name:
                    function_response_payload = part.function_response.response

        if function_response_payload is None:
            yield LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[types.Part(function_call=types.FunctionCall(name=self.tool_name, args=self.tool_args))],
                ),
                partial=False,
            )
        else:
            yield LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[types.Part(text=f"TOOL_RESULT_SEEN: {json.dumps(function_response_payload)}")],
                ),
                partial=False,
            )


def test_extract_risks_tool_is_genuinely_invoked_through_adk_dispatch() -> None:
    fake_llm = FakeToolCallingLlm(
        model="fake-model",
        tool_name="extract_risks",
        tool_args={"text": "Concrete delivery was delayed by two days."},
    )
    agent = Agent(
        name="risk_analysis_agent",
        model=fake_llm,
        instruction="irrelevant - the fake model ignores this and scripts its own turns",
        tools=[extract_risks],
        output_key="risk_analysis",
    )

    session_service = InMemorySessionService()
    runner = Runner(agent=agent, app_name="test_app", session_service=session_service)

    import asyncio

    async def _run() -> dict:
        await session_service.create_session(app_name="test_app", user_id="u", session_id="s")
        message = types.Content(role="user", parts=[types.Part(text="go")])
        async for _event in runner.run_async(user_id="u", session_id="s", new_message=message):
            pass
        session = await session_service.get_session(app_name="test_app", user_id="u", session_id="s")
        return session.state

    state = asyncio.run(_run())

    # This is the REAL return value of extract_risks("Concrete delivery was
    # delayed by two days.") - computed independently here, then compared
    # against what came back through the full ADK tool-dispatch round trip.
    expected_real_result = extract_risks("Concrete delivery was delayed by two days.")

    assert "TOOL_RESULT_SEEN:" in state["risk_analysis"]
    embedded_json = state["risk_analysis"].removeprefix("TOOL_RESULT_SEEN: ")
    # ADK's FunctionTool wraps non-dict return values (e.g. list[dict], as
    # extract_risks returns) under a "result" key in the FunctionResponse -
    # the same convention observed in the MCP SDK's structured tool output.
    assert json.loads(embedded_json) == {"result": expected_real_result}
    assert expected_real_result[0]["category"] == "schedule"
