"""LiveKit Agents worker for Arzi.

Run locally with ``uv run arzi-agent dev`` (or ``start`` in Docker). The web service dispatches
this agent into each new room with the user's language (and any saved progress) as metadata.
Phone calls reach the same agent through a LiveKit dispatch rule (no metadata): the caller
joins as a SIP participant, which has no page, so nothing is pushed to it and Arzi speaks
everything instead.

Every call uses one real-time speech-to-speech model through LiveKit Inference: it hears and
speaks directly, so there is no separate speech-to-text or text-to-speech step.
"""

import asyncio
import json
import logging
import os
import time
from collections.abc import Iterable

from livekit import rtc
from livekit.agents import AgentServer, AgentSession, JobContext, cli, inference, room_io
from livekit.plugins import ai_coustics
from openai.types.realtime.realtime_audio_input_turn_detection import SemanticVad
from openai.types.realtime.realtime_reasoning import RealtimeReasoning

from arzi.agent.arzi_agent import LANGUAGE_NAMES, ArziAgent
from arzi.agent.controller import IntakeController
from arzi.core.config import Settings, get_settings
from arzi.core.logging import setup_logging
from arzi.domain.intake import IntakeState
from arzi.domain.prompts import prompt
from arzi.services.livekit_llm import translate_paragraphs

logger = logging.getLogger("arzi.agent")

server = AgentServer()


def is_phone_call(participant: rtc.Participant) -> bool:
    """A caller on a phone line (LiveKit SIP), not a page in a browser."""
    return participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP


def screen_identities(participants: Iterable[rtc.Participant]) -> list[str]:
    """Who can receive the state push: pages only. A phone line cannot answer an RPC, so
    sending it one would only wait for the timeout after every action."""
    return [p.identity for p in participants if not is_phone_call(p)]


def realtime_options(settings: Settings, lang: str) -> dict[str, object]:
    """Options for the speech-to-speech model, by family.

    OpenAI Realtime (default): semantic turn detection with low eagerness, so the model ends a
    turn on meaning rather than the first pause; a little reasoning for accuracy. The model's
    own noise reduction is off (None): LiveKit's enhanced filter (``room_options``) already
    cleans the audio, and a second filter on processed audio degrades speech. No separate
    transcription model: the realtime model alone hears the caller, so LiveKit's default side
    transcriber is switched off (None, not left out). Gemini Live keeps its own built-in
    turn-taking (LiveKit's gateway does the same).
    """
    model = settings.realtime_model
    opts: dict[str, object] = {"model": model, "voice": settings.realtime_voice}
    if model.startswith("openai/"):
        opts["turn_detection"] = SemanticVad(
            type="semantic_vad", eagerness=settings.realtime_eagerness
        )
        opts["input_audio_noise_reduction"] = None
        opts["input_audio_transcription"] = None
        if "realtime-2" in model:  # reasoning-capable family only; others reject the field
            opts["reasoning"] = RealtimeReasoning(effort=settings.realtime_reasoning)
    return opts


def room_options() -> room_io.RoomOptions:
    """Enhanced noise cancellation on every caller's audio, page or phone line alike.

    ai-coustics Quail L is LiveKit Cloud's background-noise model (traffic, fans, a crowded
    street), included with LiveKit Cloud at no extra cost, and it handles narrowband phone audio
    as well as a browser microphone.
    """
    return room_io.RoomOptions(
        audio_input=room_io.AudioInputOptions(
            noise_cancellation=ai_coustics.audio_enhancement(
                model=ai_coustics.EnhancerModel.QUAIL_L
            ),
        ),
    )


def build_session(settings: Settings, lang: str) -> AgentSession:
    """The call's model: speech-to-speech through LiveKit Inference (LiveKit keys only)."""
    return AgentSession(llm=inference.RealtimeModel(**realtime_options(settings, lang)))  # type: ignore[arg-type]


@server.rtc_session(agent_name=get_settings().agent_name)
async def entrypoint(ctx: JobContext) -> None:
    """One live conversation."""
    settings = get_settings()
    meta = json.loads(ctx.job.metadata or "{}")
    lang = str(meta.get("language") or "en")
    resume = meta.get("resume")
    state = IntakeState.model_validate(resume) if resume else IntakeState(language=lang)
    state.language = lang
    controller = IntakeController(state)
    # Coming back to a finished letter ("Change by voice"): rebuild it from the saved facts
    # (edits live in the state too), so Arzi can change it straight away.
    controller.create_letter(state.letter_language)

    # Connect first: the room's local participant (used for RPC below) exists only after this.
    await ctx.connect()
    phone = is_phone_call(await ctx.wait_for_participant())
    if phone:
        logger.info("phone call: speaking only, no page to update")
    session = build_session(settings, lang)

    async def push() -> None:
        """Send the latest state and letter to the page (never to a phone line)."""
        targets = screen_identities(ctx.room.remote_participants.values())
        if not targets:
            return
        body = json.dumps(controller.payload(), ensure_ascii=False)
        for identity in targets:
            try:
                await ctx.room.local_participant.perform_rpc(
                    destination_identity=identity,
                    method="arzi.state",
                    payload=body,
                    response_timeout=5,
                )
            except Exception as exc:  # the page may have left; state is also on the client
                logger.info("state push to %s failed: %s", identity, exc)

    async def translate(texts: list[str], target: str) -> list[str]:
        return await translate_paragraphs(texts, target, settings)

    def speak(text: str, *, faithful_translation: bool = False) -> None:
        """Say a fixed text. The realtime model has no separate voice, so it is asked to say it."""
        language = LANGUAGE_NAMES.get(controller.state.language, "English")
        if faithful_translation:
            how = (
                f"Read this letter to the user in {language}, slowly, sentence by sentence. If "
                f"it is already in {language}, read it word for word; otherwise translate it "
                "faithfully. Do not add, drop or change any name, amount, date or fact. Say "
                "amounts in words. Letter:\n"
            )
        else:
            how = f"Say this to the user in {language}, slowly and kindly, and nothing else:\n"
        session.generate_reply(instructions=how + text)

    async def read_aloud(text: str) -> None:
        speak(text, faithful_translation=True)

    async def handle_ui(data: rtc.RpcInvocationData) -> str:
        """Taps on the page: select a paragraph to change, listen to the letter, resync."""
        try:
            msg = json.loads(data.payload)
        except ValueError:
            return "bad payload"
        kind = msg.get("type")
        if kind == "select_paragraph":
            index = int(msg.get("index", -1))
            controller.selected_paragraph = index if index >= 0 else None
        elif kind == "listen" and controller.letter is not None:
            speak(controller.spoken_text(), faithful_translation=True)
        elif kind == "edit" and controller.letter is not None:
            # "Change by voice" tapped during the call: ask what to change.
            index = int(msg.get("index", -1))
            controller.selected_paragraph = index if index >= 0 else None
            which = f" They picked paragraph {index + 1}." if index >= 0 else ""
            language = LANGUAGE_NAMES.get(controller.state.language, "English")
            session.generate_reply(
                instructions=(
                    f"The user wants to change the letter.{which} In {language}, ask in a few "
                    "words what they would like to change."
                )
            )
        elif kind == "sync":
            await push()
        return "ok"

    ctx.room.local_participant.register_rpc_method("arzi.ui", handle_ui)

    agent = ArziAgent(
        controller,
        push=push,
        translate=translate,
        read_aloud=read_aloud,
        language_preselected=bool(meta.get("chosen")),
        phone=phone,
    )
    await session.start(room=ctx.room, agent=agent, room_options=room_options())
    await push()

    async def session_cap() -> None:
        await asyncio.sleep(settings.session_max_minutes * 60)
        logger.info("session time limit reached")
        speak(
            prompt("session_limit_phone" if phone else "session_limit", controller.state.language)
        )
        await asyncio.sleep(8)
        ctx.shutdown(reason="session time limit")

    cap = asyncio.create_task(session_cap())

    async def stop_cap() -> None:
        cap.cancel()

    ctx.add_shutdown_callback(stop_cap)


def run() -> None:
    """Entry point: ``arzi-agent dev|start``. Idles quietly when LiveKit keys are missing."""
    setup_logging()
    settings = get_settings()
    if not settings.livekit_ready:
        logger.warning(
            "LiveKit keys not set: the voice agent is idle and the app shows 'not set up'. "
            "Set LIVEKIT_URL, LIVEKIT_API_KEY and LIVEKIT_API_SECRET to enable it."
        )
        while True:
            time.sleep(3600)
    # The LiveKit SDK reads its credentials from the process environment; settings may have
    # come from .env, so pass them through without overriding anything already set.
    assert settings.livekit_url and settings.livekit_api_key and settings.livekit_api_secret
    os.environ.setdefault("LIVEKIT_URL", settings.livekit_url)
    os.environ.setdefault("LIVEKIT_API_KEY", settings.livekit_api_key)
    os.environ.setdefault("LIVEKIT_API_SECRET", settings.livekit_api_secret.get_secret_value())
    cli.run_app(server)


if __name__ == "__main__":
    run()
