"""The website call's live transcript: Sarvam re-sends a caller's whole turn while they keep
talking, so the page must update the caller's line in place instead of adding a copy.

The cases replay what Sarvam's browser SDK sent on a real call (2026-12-13), run through
`static/transcript.js` with Node.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

MODULE = Path(__file__).resolve().parents[2] / "src" / "arzi" / "web" / "static" / "transcript.js"

pytestmark = pytest.mark.skipif(
    shutil.which("node") is None, reason="needs Node to run the page's JS"
)


def merged(messages: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """The bubbles the page ends up showing, in order, after these transcript messages."""
    script = f"""
import {{ TurnMerger }} from {json.dumps(MODULE.as_uri())};
const m = new TurnMerger();
const shown = [];
for (const [role, text] of {json.dumps(messages)}) {{
  const turn = m.push(role, text);
  if (!turn) continue;
  const at = turn.id ? shown.findIndex((b) => b.id === turn.id) : -1;
  if (at >= 0) shown[at] = turn; else shown.push(turn);
}}
console.log(JSON.stringify(shown.map((b) => [b.role, b.text])));
"""
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True
    )
    return [tuple(b) for b in json.loads(out.stdout)]


def test_a_growing_turn_is_one_line_and_after_arzi_only_the_new_words_show() -> None:
    sent = [
        ("user", "Hi, you know."),
        ("user", "hi Snom. So we can talk in English. So I'm here to register like."),
        (
            "user",
            "Hi, you know, so we can talk in English. So I'm here to register, like, underpaid.",
        ),
        ("arzi", "I am sorry to hear that you were underpaid. Hmm, let me just note that down."),
        (
            "user",
            "Hi, you know, so we can talk in English. So I'm here to register like underpaid. "
            "I'm not getting a proper salary according to the market value.",
        ),
        (
            "user",
            "Hi, you know, so we can talk in English. So I'm here to register like underpaid. "
            "I'm not getting a proper salary according to the market value. "
            "I need to raise a complaint.",
        ),
        ("arzi", "I am sorry to hear that. Before we go on, am I speaking with Karthik Rommula?"),
    ]
    assert merged(sent) == [
        (
            "user",
            "Hi, you know, so we can talk in English. So I'm here to register, like, underpaid.",
        ),
        ("arzi", "I am sorry to hear that you were underpaid. Hmm, let me just note that down."),
        (
            "user",
            "I'm not getting a proper salary according to the market value. "
            "I need to raise a complaint.",
        ),
        ("arzi", "I am sorry to hear that. Before we go on, am I speaking with Karthik Rommula?"),
    ]


def test_separate_turns_stay_separate() -> None:
    sent = [
        ("arzi", "May I have your full name?"),
        ("user", "Ramesh Kumar."),
        ("arzi", "Thank you. Where do you work?"),
        ("user", "Ramesh Kumar works at a construction site."),
        ("arzi", "Which town?"),
        ("user", "Yes."),
        ("arzi", "Is that right?"),
        ("user", "Yes, that's right."),
    ]
    assert merged(sent) == [(r, t) for r, t in sent]


def test_a_resent_turn_with_nothing_new_adds_nothing() -> None:
    turn = "My salary has not been paid for two months."
    assert merged([("user", turn), ("arzi", "How much is owed?"), ("user", turn)]) == [
        ("user", turn),
        ("arzi", "How much is owed?"),
    ]
