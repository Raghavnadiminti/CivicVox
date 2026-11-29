# Agent behavior is covered by the simulations in scenarios.yaml, which run full
# conversations against the agent on LiveKit Cloud (see README.md). The eval
# below is kept as an example of the in-process testing framework
# (https://docs.livekit.io/agents/start/testing/) for turn-level checks that
# don't need a live session. Uncomment it and run `uv run pytest` to use it.
#
# import textwrap
#
# import pytest
# from livekit.agents import AgentSession, inference, llm
#
# from agent import Assistant
#
#
# def _judge_llm() -> llm.LLM:
#     return inference.LLM(model="openai/gpt-4.1-mini")
#
#
# @pytest.mark.asyncio
# async def test_offers_assistance() -> None:
#     """Evaluation of the agent's friendly nature."""
#     async with (
#         _judge_llm() as judge_llm,
#         AgentSession() as session,
#     ):
#         await session.start(Assistant())
#
#         # Run an agent turn following the user's greeting
#         result = await session.run(user_input="Hello")
#
#         # Evaluate the agent's response for friendliness
#         await (
#             result.expect.next_event()
#             .is_message(role="assistant")
#             .judge(
#                 judge_llm,
#                 intent=textwrap.dedent(
#                     """\
#                     Greets the user in a friendly manner.
#
#                     Optional context that may or may not be included:
#                     - Offer of assistance with any request the user may have
#                     - Other small talk or chit chat is acceptable, so long as it is friendly and not too intrusive
#                     """
#                 ),
#             )
#         )
#
#         # Ensures there are no function calls or other unexpected events
#         result.expect.no_more_events()

import pytest

from tools import complaints


@pytest.mark.asyncio
async def test_register_requires_confirmation():
    result = await complaints.register_complaint(
        confirmed=False,
        category="Road damage",
        description="Pothole",
        location="Madhapur",
        landmark="Metro station",
    )
    assert result["success"] is False
    assert result["error"] == "confirmation_required"


@pytest.mark.asyncio
async def test_status_not_found(monkeypatch):
    class MockResponse:
        status_code = 404

    class MockClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url):
            return MockResponse()

    monkeypatch.setattr(complaints.httpx, "AsyncClient", lambda timeout: MockClient())
    result = await complaints.check_complaint_status(complaint_id="MUN-2026-999999")
    assert result["success"] is False
    assert result["error"] == "complaint_not_found"
