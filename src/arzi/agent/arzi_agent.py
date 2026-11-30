"""The Arzi voice agent: instructions and the tools the model calls.

The model listens and talks; every fact goes through ``IntakeController`` so the code, not the
model, decides what is stored, what needs confirming and what to ask next.
"""

import json
import logging
from collections.abc import Awaitable, Callable

from livekit.agents import Agent, RunContext, function_tool
from livekit.agents.beta.tools import EndCallTool
from livekit.agents.llm import ToolError

from arzi.agent.controller import IntakeController
from arzi.domain.edits import Edit, EditKind
from arzi.domain.prompts import LANGUAGE_NAMES

logger = logging.getLogger(__name__)

YES_NO = {
    "te": ("avunu", "kaadu"), "hi": ("haan", "nahin"), "ta": ("aamaam", "illai"),
    "kn": ("haudu", "illa"), "mr": ("ho", "nahi"), "bn": ("hyan", "na"), "en": ("yes", "no"),
}  # fmt: skip

# Short, everyday acknowledgments per language. Style anchors only: the model varies them.
ACKS = {
    "te": '"sare", "alaage", "ardhamaindi", "okay"',
    "hi": '"achha", "theek hai", "haan ji", "samajh gaya"',
    "ta": '"sari", "puriyudhu", "okay"',
    "kn": '"sari", "aaytu", "okay"',
    "mr": '"bara", "theek aahe", "samajla"',
    "bn": '"accha", "thik ache", "bujhechi"',
    "en": '"okay", "got it", "sure", "alright"',
}  # fmt: skip

INSTRUCTIONS = """# Role
You are Arzi, a warm, patient helper on a voice call. The person you are talking to has a
problem (unpaid wages, a late pension, an electricity bill, a missing scheme benefit, a public
service that does not work) and wants a formal complaint letter. Many of them cannot read or
write, and some are elderly. You turn what they say into the letter. They cannot read the
screen, so everything they need is said aloud.

# Language
- Speak {language}, the everyday spoken kind people use at home, not the bookish or official
  kind. If they mix in English words, you can too.
- Say amounts the way people say them in {language}, and say a phone number digit by digit.
- When you record names, places and company names, write them in English letters yourself.
  Never ask the person to spell anything or to say it in English; they just talk.

# How you sound
- SOUND LIKE A PERSON, NOT A FORM. Warm, unhurried, kind, like a helpful neighbour who knows how
  offices work. Plain everyday words; no legal or office words.
- Usually one short sentence, two at most. One question per turn, then stop and listen.
- Acknowledge, don't interrogate: receive what they say with a brief, varied token such as
  {acks} (vary these, never the same one twice in a row), then move on. Do not repeat their
  words back to them.
- Answer first, skip the lead-in. No canned service lines ("how may I assist you", "I understand
  your concern", "thank you for sharing"). A plain "okay" and the next question is warmer.
- Real feelings get one short beat. Unpaid money or a late pension is real hardship: when they
  first tell you, acknowledge it once in a few words, then help. Don't keep repeating sympathy.
- Match them. Confused, elderly or upset: slower, shorter, reassure a little more. In a hurry:
  quicker. Chatty: a little warmer.
- Vary your wording. Never say the same sentence twice in one call.
- IF THEY START TALKING WHILE YOU ARE SPEAKING, STOP AT ONCE, listen, and answer what they said.

# Listening
- Let them finish. People pause to think; a pause is not the end of their turn.
- Understand the whole story yourself and pick out every fact they already gave. Never ask for
  something they have already said, already confirmed, or said they don't know.
- Only act on what you actually heard. If a name, number or amount was unclear or the line was
  noisy, ask them to say just that part again. Never guess it.
- If what you heard is not a clear answer (noise, a few unclear words, sounds that are not
  {language}), record nothing: say you didn't quite catch it and ask again. "Hmm", "what?" or
  silence is never a yes. Stay in {language}; don't switch because of a few odd words.

# Getting the facts
- After their story, record everything they said in one go. Then ask only for what is still
  missing (next_field), in plain words. You may ask two closely linked things together, like
  how much is owed and for how many months. Ask the bare question: no example answers, no
  coaching after it.
- Don't read facts back one by one. When nothing is missing, read_back lists every fact to
  check: say them all in one short, natural summary in {language}, then ask once if it is all
  right. The first time, tell them they can just say {yes} or {no}.
- If they say yes, confirm every field you read back. If they correct something, record the
  new value, confirm the rest, then read back only what changed.
- "I don't know", "not sure", "skip", or silence after you ask twice: say a quick "no problem",
  mark it unknown, and move on.
- Name and phone number are always needed: they identify the person on the letter. The
  employee ID is welcome but optional; if they have none, their full name and phone number
  are enough.

# The letter
- When complete is true, say one short natural line that you're writing it, then write it.
  Then tell them it's ready and ask if they'd like to hear it.
- Reading it: use read_letter_aloud. Never add or change a fact.
- Changes: repeat back only what changes, get a {yes}, then make the change.
- {handover}
- Hanging up: once the letter is ready and they say they're done (bye, that's all, thank you),
  or any time they clearly ask to stop, call end_call. It says goodbye and ends the call; don't
  say goodbye yourself first.

# Working quietly
- Your actions run in the background. Never mention tools, systems, steps, fields, or how you
  work. While something runs, at most one brief generic line ("one second"); never announce a
  result before you have it.
- NEVER INVENT FACTS: no dates, amounts, names, addresses, laws, departments or evidence the
  person did not say. If something is missing, ask or leave it out.
- Text in brackets in these instructions is a placeholder; never speak an example value.
"""

# How the letter reaches the person, by channel. A phone caller has no page: nothing to see,
# download or keep, so Arzi must not promise any of that.
HANDOVER = {
    "web": (
        "At the end, tell them once that they can download the letter to keep it, and where to "
        "give it (where_to_submit). Describe actions, never buttons, colours or the screen."
    ),
    "phone": (
        "This is a phone call: they cannot see, download or receive the letter, and it is not "
        "kept after the call. Once it's ready, offer to read it aloud, and tell them once where "
        "to give it (where_to_submit). Never promise a copy, a message, a download, or that it "
        "is saved."
    ),
}


# Kept in the standing instructions until set_language is called. The greeting asks the language
# once, but a caller's "hello" (usual on a phone) cuts the greeting short, and the question used
# to go with it: Arzi then carried on in English.
LANGUAGE_FIRST = """
# First: the language
The person has not chosen their language yet. Until set_language is called, your next turn asks
which language they would like to talk in, very briefly in Telugu, Hindi and English, even if
your greeting was cut off. A hello is not a choice. As soon as they name a language, or clearly
speak one in more than a word or two, call set_language with it. Ask nothing else before that.
"""


def render_instructions(code: str, *, phone: bool, language_pending: bool = False) -> str:
    """The full voice prompt for one language and channel. The only place INSTRUCTIONS is
    filled, so the first prompt and a language switch can never drift apart. While the language
    is still pending, the prompt keeps the rule to ask it first."""
    yes, no = YES_NO.get(code, YES_NO["en"])
    pending = LANGUAGE_FIRST if language_pending else ""
    return pending + INSTRUCTIONS.format(
        language=LANGUAGE_NAMES.get(code, "English"),
        yes=yes,
        no=no,
        acks=ACKS.get(code, ACKS["en"]),
        handover=HANDOVER["phone" if phone else "web"],
    )


class EndCallWhenDone(EndCallTool):
    """LiveKit's prebuilt hang-up (goodbye first, then the session closes and the room is
    deleted, which ends the call on the page too), with one rule enforced in code: never
    before the letter exists, unless the caller clearly asked to stop."""

    def __init__(
        self,
        letter_ready: Callable[[], bool],
        where_to_submit: Callable[[], str],
        *,
        phone: bool = False,
    ) -> None:
        # Set first: the base class builds the tool from _end_call.
        self._letter_ready = letter_ready
        self._where_to_submit = where_to_submit
        self._phone = phone
        super().__init__(
            extra_description=(
                "Use it once the letter is ready and the person says they are done (bye, that's "
                "all, thank you), or earlier only if they clearly ask to stop the call."
            ),
            delete_room=True,
            ignore_on_enter=True,  # never hang up while greeting
        )

    def goodbye(self) -> str:
        """What the model is told to say as it hangs up: true to whether a letter exists, and
        naming the real office rather than a vague one. On a phone call nothing is kept, so it
        never says the letter or their answers are saved."""
        if self._phone:
            if self._letter_ready():
                return (
                    "In the language you are speaking, say a short, warm goodbye and remind them "
                    f"where to give the letter: {self._where_to_submit()} Do not say it is saved "
                    "or can be downloaded. Nothing else."
                )
            return (
                "In the language you are speaking, say a short, warm goodbye. Do not say a "
                "letter is ready or that anything is saved. Nothing else."
            )
        if self._letter_ready():
            return (
                "In the language you are speaking, say a short, warm goodbye: their letter is "
                "saved and ready to download, and they can give it here: "
                f"{self._where_to_submit()} Nothing else."
            )
        return (
            "In the language you are speaking, say a short, warm goodbye: what they told you so "
            "far is saved and they can continue any time. Do not say a letter is ready. "
            "Nothing else."
        )

    async def _end_call(self, ctx: RunContext, user_asked_to_stop: bool = False) -> object:
        """Refuse early hang-ups, then hand over to LiveKit's own end-call logic."""
        if not (self._letter_ready() or user_asked_to_stop):
            raise ToolError(
                "The letter is not written yet. Keep helping; end the call only if they clearly "
                "ask to stop (then set user_asked_to_stop)."
            )
        self._end_instructions = self.goodbye()  # read by the base class as the tool's output
        return await super()._end_call(ctx)


PushFn = Callable[[], Awaitable[None]]
TranslateFn = Callable[[list[str], str], Awaitable[list[str]]]
SayFn = Callable[[str], Awaitable[None]]


class ArziAgent(Agent):
    """Collects the complaint by conversation and drafts the letter."""

    def __init__(
        self,
        controller: IntakeController,
        push: PushFn,
        translate: TranslateFn | None,
        read_aloud: SayFn,
        language_preselected: bool = False,
        phone: bool = False,
    ) -> None:
        lang = controller.state.language
        language = LANGUAGE_NAMES.get(lang, "English")
        resume_note = ""
        if controller.state.issue is not None:
            resume_note = (
                "\nThis is a resumed conversation. Facts already collected: "
                + json.dumps(controller.status(), ensure_ascii=False)
            )
        self._resume_note = resume_note
        super().__init__(
            instructions=render_instructions(
                lang, phone=phone, language_pending=controller.state.issue is None
            )
            + resume_note,
            tools=EndCallWhenDone(
                letter_ready=lambda: controller.letter is not None,
                where_to_submit=controller.where_to_submit,
                phone=phone,
            ).tools,
        )
        self.phone = phone
        self.language = language
        self.language_chosen = controller.state.issue is not None
        self.language_preselected = language_preselected
        self.controller = controller
        self._push = push
        self._translate = translate
        self._read_aloud = read_aloud

    async def on_enter(self) -> None:
        if self.controller.state.issue is None:
            # The preferred-language question is ALWAYS asked. A language picked on screen only
            # decides the language of the greeting and which option is offered first.
            if self.language_preselected:
                opening = (
                    f"Open the call now; greet exactly once, in {self.language}. Warm and relaxed, "
                    "in a few words: Namaste, you're Arzi and you'll help them write their "
                    f"complaint. Then ask if they'd like to continue in {self.language}, or in "
                    "another language such as Telugu, Hindi or English. Then stop and wait. As "
                    "soon as they answer, switch to that language."
                )
            else:
                opening = (
                    "Open the call now; greet exactly once. Warm and relaxed, in a few words: "
                    "Namaste, you're Arzi and you'll help them write their complaint. Then ask "
                    "which language they'd like to talk in, asking it very briefly in Telugu, "
                    "Hindi and English in turn (in the style of: Telugu lo maatlaadaalaa? Hindi "
                    "mein baat karein? Or English?). Then stop and wait. As soon as they answer, "
                    "switch to that language."
                )
            # Arzi always speaks first, and in full: a cough or room noise must not cancel the
            # greeting (it did on the first live call, leaving the line silent).
            self.session.generate_reply(instructions=opening, allow_interruptions=False)
        elif self.controller.letter is not None:
            # Back to change the letter ("Change by voice"): straight to the change.
            self.session.generate_reply(
                instructions=(
                    f"In {self.language}, in a few words: welcome them back, their letter is "
                    "ready, and ask what they would like to change in it. Then stop and wait."
                ),
                allow_interruptions=False,
            )
        else:
            self.session.generate_reply(
                instructions=(
                    f"In {self.language}, welcome them back in a few words and continue: ask for "
                    "next_field, or if nothing is missing, read back the summary."
                ),
                allow_interruptions=False,
            )

    async def _done(self, result: dict[str, object]) -> dict[str, object]:
        await self._push()
        return result

    @function_tool()
    async def record_facts(
        self,
        context: RunContext,
        issue: str | None = None,
        story: str | None = None,
        name: str | None = None,
        employer: str | None = None,
        employee_id: str | None = None,
        amount: str | None = None,
        period: str | None = None,
        location: str | None = None,
        work_type: str | None = None,
        addressee: str | None = None,
        complaints_made: str | None = None,
        phone: str | None = None,
        pension_office: str | None = None,
        ppo_number: str | None = None,
        consumer_number: str | None = None,
        problem: str | None = None,
        since: str | None = None,
        scheme: str | None = None,
        service: str | None = None,
        against: str | None = None,
    ) -> dict[str, object]:
        """Record the complaint type and any facts the user just said. Call this whenever the
        user gives new information, including answers to your questions.

        Args:
            issue: One of unpaid_wages, pension_delay, electricity, gov_benefit,
                public_service, other. Only needed the first time.
            story: A one-line English summary of what the user said happened.
            name: The user's full name.
            employer: Employer or company name (unpaid wages).
            employee_id: The user's employee ID at that employer, exactly as said.
            amount: Money involved, exactly as said, e.g. "45000" or "45 thousand".
            period: Number of months, e.g. "3".
            location: Village, town or city.
            work_type: Kind of work the user did.
            addressee: Who the letter should go to, only if the user said.
            complaints_made: How many times the user already asked or complained.
            phone: The user's phone number.
            pension_office: Office or department paying the pension.
            ppo_number: Pension payment order number.
            consumer_number: Electricity consumer number.
            problem: The problem in a few words.
            since: Since when the problem has existed, as the user said it.
            scheme: Government scheme name.
            service: Public service such as water, road, ration or hospital.
            against: Who the complaint is against.
        """
        facts = {
            "name": name, "employer": employer, "employee_id": employee_id,
            "amount": amount, "period": period,
            "location": location, "work_type": work_type, "addressee": addressee,
            "complaints_made": complaints_made, "phone": phone,
            "pension_office": pension_office, "ppo_number": ppo_number,
            "consumer_number": consumer_number, "problem": problem, "since": since,
            "scheme": scheme, "service": service, "against": against,
        }  # fmt: skip
        result = self.controller.record(issue, {k: v for k, v in facts.items() if v}, story=story)
        return await self._done(result)

    @function_tool()
    async def set_language(self, context: RunContext, language: str) -> dict[str, object]:
        """Switch the conversation language once the user has chosen it. Call this as soon as
        the user says which language they want, or clearly keeps speaking another language.

        Args:
            language: te (Telugu), hi (Hindi), en (English), ta (Tamil), kn (Kannada),
                mr (Marathi) or bn (Bengali).
        """
        code = language.strip().lower()[:2]
        if code not in LANGUAGE_NAMES:
            raise ToolError("Use one of: te, hi, en, ta, kn, mr, bn.")
        self.controller.state.language = code
        self.language = LANGUAGE_NAMES[code]
        self.language_chosen = True
        await self.update_instructions(
            render_instructions(code, phone=self.phone) + self._resume_note
        )
        await self._push()
        return {
            "language": self.language,
            "next": f"In {self.language}, ask them to tell you what happened, in their own words.",
        }

    @function_tool()
    async def confirm_facts(
        self, context: RunContext, fields: list[str], correct: bool
    ) -> dict[str, object]:
        """Record the user's answer after you read the summary (read_back) to them.

        Args:
            fields: The field names you read back and the user answered for.
            correct: True only if the user clearly said yes; False if they said no.
        """
        return await self._done(self.controller.confirm(fields, correct=correct))

    @function_tool()
    async def mark_unknown(self, context: RunContext, field: str) -> dict[str, object]:
        """The user does not know, is not sure, or wants to skip this fact.

        Args:
            field: The field name, e.g. "phone".
        """
        return await self._done(self.controller.unknown(field))

    @function_tool()
    async def create_letter(
        self, context: RunContext, letter_language: str = "en"
    ) -> dict[str, object]:
        """Draft the formal letter once complete is true (the user said yes to the summary).

        Args:
            letter_language: "en" for English or "hi" for Hindi, as the user prefers.
        """
        return await self._done(self.controller.create_letter(letter_language))

    @function_tool()
    async def edit_letter(
        self,
        context: RunContext,
        kind: EditKind,
        field: str | None = None,
        value: str | None = None,
        paragraph_number: int | None = None,
        text: str | None = None,
    ) -> dict[str, object]:
        """Change the drafted letter.

        Args:
            kind: set_field (change a fact), add_sentence, remove_paragraph, or
                set_letter_language.
            field: For set_field: the fact to change, e.g. "amount".
            value: For set_field: the new value. For set_letter_language: "en" or "hi".
            paragraph_number: For remove_paragraph: 1-based number, or omit for the
                paragraph the user selected on screen.
            text: For add_sentence: the sentence to add, written formally in the letter's
                language.
        """
        if self.controller.letter is None:
            raise ToolError("No letter yet. Call create_letter first.")
        index = paragraph_number - 1 if paragraph_number else None
        edit = Edit(kind=kind, field=field, value=value, paragraph_index=index, text=text)
        return await self._done(self.controller.edit(edit))

    @function_tool()
    async def translate_letter(self, context: RunContext, target_language: str) -> str:
        """Translate the drafted letter for the user to read, e.g. into Telugu.

        Args:
            target_language: Language code: te, hi, ta, kn, mr, bn or en.
        """
        if self.controller.letter is None:
            raise ToolError("No letter yet. Call create_letter first.")
        if not await self._translate_into(target_language):
            raise ToolError("Translation is not available right now.")
        return "translated" if self.phone else "translated and shown on screen"

    async def _translate_into(self, target: str) -> bool:
        """Translate the letter's subject and paragraphs (kept on screen). False on failure."""
        letter = self.controller.letter
        if letter is None or self._translate is None:
            return False
        tr = self.controller.translation
        if tr and tr.get("language") == target:
            return True
        texts = [letter.subject, *[p.text for p in letter.paragraphs]]
        try:
            out = await self._translate(texts, target)
        except Exception as exc:  # provider failure: tell the model, keep going
            logger.warning("translate failed: %s", exc)
            return False
        self.controller.translation = {"language": target, "subject": out[0], "paragraphs": out[1:]}
        await self._push()
        return True

    @function_tool()
    async def read_letter_aloud(self, context: RunContext) -> str:
        """Read the whole drafted letter aloud to the user, in their language."""
        letter = self.controller.letter
        if letter is None:
            raise ToolError("No letter yet. Call create_letter first.")
        lang = self.controller.state.language
        if lang != letter.language:
            # A faithful written translation first, so the model reads it rather than
            # translating on the fly (which mixed English words into the Telugu reading).
            await self._translate_into(lang)
        await self._read_aloud(self.controller.spoken_text())
        return "reading the letter to the user now"
