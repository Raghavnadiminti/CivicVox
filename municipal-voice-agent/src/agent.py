
import logging

from dotenv import load_dotenv

from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    RunContext,
    STTContextOptions,
    TurnHandlingOptions,
    cli,
    function_tool,
    inference,
    room_io,
)

from livekit.plugins import ai_coustics

from prompts.municipal_prompt import MUNICIPAL_PROMPT
from tools.complaints import (
    check_complaint_status,
    register_complaint,
)


# --------------------------------------------------
# Configuration and logging
# --------------------------------------------------

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("municipal-agent")

load_dotenv(".env.local")


# --------------------------------------------------
# Municipal Assistant
# --------------------------------------------------

class Assistant(Agent):

    def __init__(self):
        super().__init__(
            llm=inference.LLM(
                model="google/gemma-4-31b-it"
            ),
            instructions=MUNICIPAL_PROMPT,
        )

    @function_tool
    async def register_complaint(
        self,
        context: RunContext,
        confirmed: bool,
        category: str,
        description: str,
        location: str,
        landmark: str,
        preferred_language: str = "English",
        citizen_name: str | None = None,
        citizen_phone: str | None = None,
    ) -> dict:
        """Register a complaint after explicit confirmation."""

        logger.info("Register complaint tool called")

        return await register_complaint(
            confirmed=confirmed,
            category=category,
            description=description,
            location=location,
            landmark=landmark,
            preferred_language=preferred_language,
            citizen_name=citizen_name,
            citizen_phone=citizen_phone,
        )

    @function_tool
    async def check_complaint_status(
        self,
        context: RunContext,
        complaint_id: str,
    ) -> dict:
        """Check the status of an existing complaint."""

        logger.info("Check complaint status tool called")

        return await check_complaint_status(
            complaint_id=complaint_id
        )


# --------------------------------------------------
# LiveKit Agent Server
# --------------------------------------------------

server = AgentServer()


@server.rtc_session(agent_name="municipal-complaint-agent")
async def my_agent(ctx: JobContext):

    logger.info("========================================")
    logger.info("AGENT JOB RECEIVED")
    logger.info("Room: %s", ctx.room.name)
    logger.info("========================================")

    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    try:
        # 1. Connect agent to the LiveKit room
        logger.info("Connecting agent to LiveKit room...")

        await ctx.connect()

        logger.info("AGENT CONNECTED")
        logger.info("Room: %s", ctx.room.name)
        logger.info(
            "Agent identity: %s",
            ctx.room.local_participant.identity,
        )

        # 2. Initialize voice pipeline
        logger.info("Initializing voice pipeline...")

        session = AgentSession(
            # Speech-to-text
            stt=inference.STT(
                model="assemblyai/assemblyai-stt-3-7-realtime-agent"
            ),

            stt_context_options=STTContextOptions(
                keyterms=[
                    "municipal",
                    "complaint",
                    "garbage",
                    "road",
                    "drainage",
                    "water",
                    "streetlight",
                    "sanitation",
                ],
                keyterm_detection={
                    "enabled": True
                },
            ),

            # Text-to-speech
            tts=inference.TTS(
                model="fishaudio/s2.1-pro",
                voice="fa4c9eb3dccc4806b382b40d61c6b10a",
            ),

            turn_handling=TurnHandlingOptions(
                turn_detection=inference.TurnDetector(),
                preemptive_generation={
                    "enabled": True
                },
            ),

            expressive=True,
        )

        # 3. Start the session
        logger.info("Starting agent session...")

        await session.start(
            agent=Assistant(),
            room=ctx.room,
            room_options=room_io.RoomOptions(
                audio_input=room_io.AudioInputOptions(
                    noise_cancellation=ai_coustics.audio_enhancement(
                        model=ai_coustics.EnhancerModel.QUAIL_VF_S
                    ),
                ),
            ),
        )

        logger.info("AGENT SESSION STARTED")

        # 4. Generate initial greeting
        logger.info("Generating initial greeting...")

        await session.generate_reply(
            instructions=(
                "Greet the citizen in English, Telugu, or Hindi "
                "based on cues. Ask whether they want to register "
                "a complaint or check an existing complaint status."
            )
        )

        logger.info("Initial greeting generation completed")

    except Exception:
        logger.exception("AGENT SESSION FAILED")
        raise


# --------------------------------------------------
# Run agent
# --------------------------------------------------

if __name__ == "__main__":
    cli.run_app(server)
