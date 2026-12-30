"""A schematic 3D car you can take apart by talking to it.

This is NOT a model of a specific car and not a photograph — it is a labelled
schematic built from boxes, so the parts can be shown, hidden, highlighted and
removed. Every part has a name the user can say: "remove the suspension".

The geometry is deliberately simple. Anything more would be invented.
"""
from __future__ import annotations

import re
from typing import Any

# name, label, x, y, z, w, h, d, colour  (pixels; y grows downward)
PARTS: list[dict[str, Any]] = [
    {"name": "body", "label": "Body shell", "x": 0, "y": 0, "z": 0,
     "w": 300, "h": 60, "d": 130, "colour": "#2b4a6b"},
    {"name": "bonnet", "label": "Bonnet", "x": -105, "y": -22, "z": 0,
     "w": 90, "h": 14, "d": 126, "colour": "#356089"},
    {"name": "roof", "label": "Roof", "x": 10, "y": -78, "z": 0,
     "w": 150, "h": 12, "d": 118, "colour": "#3c6f9c"},
    {"name": "door_front", "label": "Front door", "x": -35, "y": -25, "z": -66,
     "w": 70, "h": 52, "d": 8, "colour": "#2f5878"},
    {"name": "door_rear", "label": "Rear door", "x": 40, "y": -25, "z": -66,
     "w": 66, "h": 52, "d": 8, "colour": "#2a4e6b"},
    {"name": "engine", "label": "Engine", "x": -105, "y": 6, "z": 0,
     "w": 74, "h": 40, "d": 74, "colour": "#8a5a2b"},
    {"name": "battery", "label": "Battery", "x": -58, "y": 4, "z": 26,
     "w": 34, "h": 24, "d": 34, "colour": "#c9a227"},
    {"name": "suspension", "label": "Suspension", "x": -92, "y": 34, "z": 0,
     "w": 60, "h": 12, "d": 118, "colour": "#9aa7b8"},
    {"name": "wheel_fl", "label": "Front left wheel", "x": -92, "y": 44, "z": -62,
     "w": 46, "h": 46, "d": 20, "colour": "#14181f"},
    {"name": "wheel_fr", "label": "Front right wheel", "x": -92, "y": 44, "z": 62,
     "w": 46, "h": 46, "d": 20, "colour": "#14181f"},
    {"name": "wheel_rl", "label": "Rear left wheel", "x": 92, "y": 44, "z": -62,
     "w": 46, "h": 46, "d": 20, "colour": "#14181f"},
    {"name": "wheel_rr", "label": "Rear right wheel", "x": 92, "y": 44, "z": 62,
     "w": 46, "h": 46, "d": 20, "colour": "#14181f"},
    {"name": "headlights", "label": "Headlights", "x": -146, "y": -4, "z": 0,
     "w": 12, "h": 20, "d": 104, "colour": "#e8f6ff"},
    {"name": "taillights", "label": "Tail lights", "x": 148, "y": -4, "z": 0,
     "w": 10, "h": 20, "d": 100, "colour": "#ff6b6b"},
    {"name": "mirrors", "label": "Mirrors", "x": -60, "y": -50, "z": -72,
     "w": 18, "h": 10, "d": 16, "colour": "#7d8ea1"},
    {"name": "fuel_tank", "label": "Fuel tank", "x": 96, "y": 26, "z": 0,
     "w": 56, "h": 22, "d": 84, "colour": "#5b6a80"},
    {"name": "exhaust", "label": "Exhaust", "x": 150, "y": 40, "z": 34,
     "w": 40, "h": 10, "d": 10, "colour": "#8b96a5"},
]

BY_NAME = {p["name"]: p for p in PARTS}

# how people actually say it
SYNONYMS = {
    "suspension": "suspension", "shock": "suspension", "shock absorber": "suspension",
    "absorber": "suspension", "springs": "suspension",
    "wheel": "wheel", "wheels": "wheel", "tyre": "wheel", "tire": "wheel", "tyres": "wheel",
    "tires": "wheel", "rim": "wheel", "rims": "wheel",
    "engine": "engine", "motor": "engine", "engine block": "engine",
    "battery": "battery", "batteries": "battery",
    "body": "body", "shell": "body", "chassis": "body",
    "bonnet": "bonnet", "hood": "bonnet",
    "roof": "roof", "top": "roof",
    "door": "door", "doors": "door", "front door": "door_front",
    "rear door": "door_rear", "back door": "door_rear",
    "light": "headlights", "lights": "headlights", "headlight": "headlights",
    "headlights": "headlights", "head lamp": "headlights",
    "tail light": "taillights", "taillight": "taillights", "taillights": "taillights",
    "brake light": "taillights", "back light": "taillights",
    "mirror": "mirrors", "mirrors": "mirrors", "side mirror": "mirrors",
    "fuel tank": "fuel_tank", "tank": "fuel_tank", "petrol tank": "fuel_tank",
    "exhaust": "exhaust", "silencer": "exhaust", "muffler": "exhaust",
}

REMOVE_WORDS = r"(remove|take off|take out|hide|delete|drop|detach|pull out|strip)"
SHOW_WORDS = r"(show|put back|add|restore|attach|fit|bring back|reinstall)"
HIGHLIGHT_WORDS = r"(highlight|focus|point at|zoom to|show me)"


class Car:
    """The state of one schematic: which parts are removed, what is highlighted."""

    def __init__(self) -> None:
        self.removed: set[str] = set()
        self.highlighted: str | None = None
        self.rotation = {"x": -18, "y": 26}

    # --- helpers ---------------------------------------------------------
    @staticmethod
    def resolve(word: str) -> list[str]:
        """Turn a spoken phrase into part names."""
        word = word.lower().strip(" .!?")
        if word in ("wheel", "wheels", "tyre", "tyres", "tire", "tires", "all wheels"):
            return ["wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr"]
        if word in ("door", "doors", "all doors"):
            return ["door_front", "door_rear"]
        if word in ("light", "lights"):
            return ["headlights", "taillights"]
        if word in SYNONYMS:
            target = SYNONYMS[word]
            if target in BY_NAME:
                return [target]
        for part in PARTS:
            if word == part["name"] or word == part["label"].lower():
                return [part["name"]]
        return []

    def state(self) -> dict[str, Any]:
        return {
            "parts": [
                {**p, "removed": p["name"] in self.removed,
                 "highlighted": p["name"] == self.highlighted}
                for p in PARTS
            ],
            "removed": sorted(self.removed),
            "highlighted": self.highlighted,
            "rotation": self.rotation,
            "note": "Schematic, not a photograph or an accurate model of a real car.",
        }

    # --- the one entry point ---------------------------------------------
    def command(self, text: str) -> dict[str, Any]:
        text = (text or "").strip()
        low = text.lower()
        if not low:
            return {"error": "say what to do, e.g. 'remove the suspension'", **self.state()}

        if re.search(r"\b(reset|put it back together|rebuild|restore all|undo all)\b", low):
            self.removed.clear()
            self.highlighted = None
            self.rotation = {"x": -18, "y": 26}
            return {"done": "reset", "message": "Everything is back in place.", **self.state()}

        if re.search(r"\brotate\b|\bturn\b|\bspin\b", low):
            step = 20
            if re.search(r"\bleft\b", low):
                self.rotation["y"] -= step
            elif re.search(r"\bright\b", low):
                self.rotation["y"] += step
            elif re.search(r"\bup\b|\bover\b", low):
                self.rotation["x"] -= step
            elif re.search(r"\bdown\b|\bunder\b", low):
                self.rotation["x"] += step
            else:
                self.rotation["y"] += step
            return {"done": "rotate", "message": "Turned.", **self.state()}

        action = None
        if re.search(REMOVE_WORDS, low):
            action = "remove"
        elif re.search(HIGHLIGHT_WORDS, low):
            action = "highlight"
        elif re.search(SHOW_WORDS, low):
            action = "show"

        if action is None:
            return {"error": "I can remove, show, highlight or rotate a part.",
                    **self.state()}

        # longest matching part name wins, so "fuel tank" beats "tank"
        candidates = sorted(SYNONYMS.keys(), key=len, reverse=True)
        for phrase in candidates:
            if phrase in low:
                names = self.resolve(phrase)
                if not names:
                    continue
                if action == "remove":
                    self.removed.update(names)
                    return {"done": "removed", "parts": names,
                            "message": f"Removed the {phrase}.", **self.state()}
                if action == "show":
                    for name in names:
                        self.removed.discard(name)
                    return {"done": "shown", "parts": names,
                            "message": f"Put the {phrase} back.", **self.state()}
                self.highlighted = names[0]
                return {"done": "highlighted", "parts": names,
                        "message": f"Highlighting the {phrase}.", **self.state()}

        return {"error": "I could not find that part on the schematic.", **self.state()}


STATE = Car()
