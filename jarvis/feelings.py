"""Reading the human in the message.

A small, fast keyword model — no API call, no cost, microseconds. It decides
what expression Jarvis wears and, more importantly, what care instructions go
into the prompt for that turn.

It is deliberately conservative: it never diagnoses, never names a medicine,
and anything that looks urgent is pushed towards a real human.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# expression -> the colour the UI uses
EXPRESSIONS = {
    "calm": "cyan",
    "warm": "green",
    "concerned": "amber",
    "urgent": "red",
    "happy": "green",
    "thoughtful": "violet",
}

URGENT_HEALTH = re.compile(
    r"(chest pain|can'?t breathe|cannot breathe|breathless|unconscious|bleeding heavily|"
    r"severe pain|crushing pain|numb(ness)? on one side|slurred speech|"
    r"suicide|kill myself|end my life|self harm|hurt myself|overdose)",
    re.I,
)

SELF_HARM = re.compile(r"(suicide|kill myself|end my life|self harm|hurt myself|overdose|don'?t want to live)", re.I)

PAIN = re.compile(
    r"\b(burning|burn|pain|painful|hurts?|hurting|ache|aching|sore|cramp|sting|"
    r"injur(y|ed)|sprain|fracture|broken|swollen|numb|throbbing)\b", re.I,
)
ILLNESS = re.compile(
    r"\b(fever|temperature|sick|ill|nausea|nauseous|vomit|throwing up|diarr?hea|"
    r"headache|migraine|cough|cold|flu|infection|rash|dizzy|dizziness|weak|fatigue)\b", re.I,
)
SAD = re.compile(r"\b(sad|down|depressed|crying|cried|lonely|alone|hopeless|empty|miserable|"
                 r"heartbroken|grief|miss (him|her|them))\b", re.I)
ANXIOUS = re.compile(r"\b(anxious|anxiety|worried|worry|nervous|scared|afraid|panic|"
                     r"stressed|stress|overwhelmed|pressure)\b", re.I)
ANGRY = re.compile(r"\b(angry|furious|annoyed|irritated|frustrated|fed up|sick of|hate)\b", re.I)
TIRED = re.compile(r"\b(tired|exhausted|drained|no sleep|sleepless|burn(ed)? out|fatigue)\b", re.I)
HAPPY = re.compile(r"\b(happy|great|awesome|excited|love it|wonderful|amazing|"
                   r"good news|passed|promoted|won)\b", re.I)
THANKS = re.compile(r"\b(thanks|thank you|thx|appreciate it|grateful)\b", re.I)
CONFUSED = re.compile(r"\b(confused|don'?t understand|not sure|no idea|lost|unclear)\b", re.I)


@dataclass
class Mood:
    emotion: str = "neutral"
    expression: str = "calm"
    colour: str = "cyan"
    urgent: bool = False
    guidance: str = ""
    signals: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "emotion": self.emotion,
            "expression": self.expression,
            "colour": self.colour,
            "urgent": self.urgent,
        }


GUIDANCE = {
    "self_harm": (
        "The user may be thinking about harming themselves. Answer with warmth and without "
        "judgement or a lecture. Do not ask them to justify it, do not give any method, and do "
        "not promise secrecy. Encourage them to speak to someone now and mention that in India "
        "Tele-MANAS can be reached on 14416 (24x7), or emergency services on 112. Keep it short "
        "and human."
    ),
    "urgent_health": (
        "This sounds potentially urgent. Tell them clearly and calmly to contact emergency "
        "services or a doctor now - in India, 112. Do not diagnose, do not name medicines or "
        "doses, and do not try to talk them out of getting help."
    ),
    "pain": (
        "The user is describing physical pain or injury. Acknowledge it first in one short, warm "
        "sentence before anything else. Ask at most one useful question (how long, how bad, "
        "where). Do not diagnose and do not recommend medicines or dosages. If it is severe, "
        "sudden, or getting worse, say plainly that they should see a doctor."
    ),
    "illness": (
        "The user is unwell. Be gentle and practical: rest, fluids, and see a doctor if it lasts "
        "or worsens. No diagnosis, no medicine names, no dosages."
    ),
    "sad": (
        "The user sounds low. Acknowledge the feeling briefly and without fixing it, then be "
        "useful. Do not pile on advice. If it sounds like more than a bad day, gently suggest "
        "talking to someone they trust or a professional."
    ),
    "anxious": (
        "The user sounds anxious or overwhelmed. Steady the reply: short sentences, one concrete "
        "next step, no lists of everything that could go wrong."
    ),
    "angry": (
        "The user is frustrated. Do not argue and do not over-apologise. Acknowledge the "
        "frustration in one line, then get straight to the practical fix."
    ),
    "tired": (
        "The user is tired. Be brief, low-effort to read, and suggest rest if the task can wait."
    ),
    "happy": (
        "The user is in a good mood. Match it lightly, without overdoing it."
    ),
    "thanks": (
        "The user is thanking you. One short, warm line is enough - no gushing."
    ),
    "confused": (
        "The user is unsure. Explain plainly, in the simplest correct terms, and offer a concrete "
        "example instead of more abstractions."
    ),
}


def detect(text: str) -> Mood:
    """Classify one user message. Never raises."""
    text = text or ""
    mood = Mood()

    # order matters: the most serious reading wins
    if SELF_HARM.search(text):
        mood.emotion, mood.expression, mood.urgent = "distress", "urgent", True
        mood.signals.append("self_harm")
        mood.guidance = GUIDANCE["self_harm"]
    elif URGENT_HEALTH.search(text):
        mood.emotion, mood.expression, mood.urgent = "alarm", "urgent", True
        mood.signals.append("urgent_health")
        mood.guidance = GUIDANCE["urgent_health"]
    elif PAIN.search(text):
        mood.emotion, mood.expression = "pain", "concerned"
        mood.signals.append("pain")
        mood.guidance = GUIDANCE["pain"]
    elif ILLNESS.search(text):
        mood.emotion, mood.expression = "unwell", "concerned"
        mood.signals.append("illness")
        mood.guidance = GUIDANCE["illness"]
    elif SAD.search(text):
        mood.emotion, mood.expression = "sad", "concerned"
        mood.signals.append("sad")
        mood.guidance = GUIDANCE["sad"]
    elif ANXIOUS.search(text):
        mood.emotion, mood.expression = "anxious", "concerned"
        mood.signals.append("anxious")
        mood.guidance = GUIDANCE["anxious"]
    elif ANGRY.search(text):
        mood.emotion, mood.expression = "frustrated", "amber"
        mood.signals.append("angry")
        mood.guidance = GUIDANCE["angry"]
    elif TIRED.search(text):
        mood.emotion, mood.expression = "tired", "calm"
        mood.signals.append("tired")
        mood.guidance = GUIDANCE["tired"]
    elif HAPPY.search(text):
        mood.emotion, mood.expression = "happy", "happy"
        mood.signals.append("happy")
        mood.guidance = GUIDANCE["happy"]
    elif THANKS.search(text):
        mood.emotion, mood.expression = "grateful", "warm"
        mood.signals.append("thanks")
        mood.guidance = GUIDANCE["thanks"]
    elif CONFUSED.search(text):
        mood.emotion, mood.expression = "confused", "thoughtful"
        mood.signals.append("confused")
        mood.guidance = GUIDANCE["confused"]

    mood.colour = EXPRESSIONS.get(mood.expression, "cyan")
    return mood
