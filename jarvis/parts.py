"""Build a 3D schematic by describing it: "make a car", "add a heavy engine",
"paint it red", "remove the bonnet".

It is still a schematic (boxes with labels), not a CAD model — but now you
construct it instead of only taking a fixed one apart. Every part is a dict
with a name, a size and a colour, so anything the parser understands becomes a
real object on screen.
"""
from __future__ import annotations

import re
from typing import Any

# --- the parts catalogue ---------------------------------------------------
# name: label, x, y, z, w, h, d, colour
TEMPLATES: dict[str, dict[str, Any]] = {
    "body":        {"label": "Body shell",  "x": 0,    "y": 0,   "z": 0,   "w": 300, "h": 60, "d": 130, "colour": "#2b4a6b"},
    "bonnet":      {"label": "Bonnet",      "x": -105, "y": -22, "z": 0,   "w": 90,  "h": 14, "d": 126, "colour": "#356089"},
    "roof":        {"label": "Roof",        "x": 10,   "y": -78, "z": 0,   "w": 150, "h": 12, "d": 118, "colour": "#3c6f9c"},
    "door_front":  {"label": "Front door",  "x": -35,  "y": -25, "z": -66, "w": 70,  "h": 52, "d": 8,   "colour": "#2f5878"},
    "door_rear":   {"label": "Rear door",   "x": 40,   "y": -25, "z": -66, "w": 66,  "h": 52, "d": 8,   "colour": "#2a4e6b"},
    "engine":      {"label": "Engine",      "x": -105, "y": 6,   "z": 0,   "w": 74,  "h": 40, "d": 74,  "colour": "#8a5a2b"},
    "battery":     {"label": "Battery",     "x": -58,  "y": 4,   "z": 26,  "w": 34,  "h": 24, "d": 34,  "colour": "#c9a227"},
    "suspension":  {"label": "Suspension",  "x": -92,  "y": 34,  "z": 0,   "w": 60,  "h": 12, "d": 118, "colour": "#9aa7b8"},
    "wheel_fl":    {"label": "Front left wheel",  "x": -92, "y": 44, "z": -62, "w": 46, "h": 46, "d": 20, "colour": "#14181f"},
    "wheel_fr":    {"label": "Front right wheel", "x": -92, "y": 44, "z": 62,  "w": 46, "h": 46, "d": 20, "colour": "#14181f"},
    "wheel_rl":    {"label": "Rear left wheel",   "x": 92,  "y": 44, "z": -62, "w": 46, "h": 46, "d": 20, "colour": "#14181f"},
    "wheel_rr":    {"label": "Rear right wheel",  "x": 92,  "y": 44, "z": 62,  "w": 46, "h": 46, "d": 20, "colour": "#14181f"},
    "headlights":  {"label": "Headlights",  "x": -146, "y": -4,  "z": 0,   "w": 12,  "h": 20, "d": 104, "colour": "#e8f6ff"},
    "taillights":  {"label": "Tail lights", "x": 148,  "y": -4,  "z": 0,   "w": 10,  "h": 20, "d": 100, "colour": "#ff6b6b"},
    "mirrors":     {"label": "Mirrors",     "x": -60,  "y": -50, "z": -72, "w": 18,  "h": 10, "d": 16,  "colour": "#7d8ea1"},
    "fuel_tank":   {"label": "Fuel tank",   "x": 96,   "y": 26,  "z": 0,   "w": 56,  "h": 22, "d": 84,  "colour": "#5b6a80"},
    "exhaust":     {"label": "Exhaust",     "x": 150,  "y": 40,  "z": 34,  "w": 40,  "h": 10, "d": 10,  "colour": "#8b96a5"},
    "spoiler":     {"label": "Spoiler",     "x": 150,  "y": -60, "z": 0,   "w": 60,  "h": 10, "d": 110, "colour": "#1f2937"},
    "turbo":       {"label": "Turbo",       "x": -128, "y": -10, "z": 30,  "w": 26,  "h": 26, "d": 26,  "colour": "#b45309"},
    "seat":        {"label": "Seat",        "x": -10,  "y": -30, "z": -30, "w": 34,  "h": 44, "d": 30,  "colour": "#334155"},
}

BASE_CAR = ["body", "bonnet", "roof", "door_front", "door_rear", "engine", "battery",
            "suspension", "wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr",
            "headlights", "taillights", "mirrors", "fuel_tank", "exhaust"]

# styles the parser recognises, with what each one adds or scales
STYLES = {
    "sports": {"scale": {"body": (1.0, 0.7, 1.0), "roof": (0.9, 0.6, 1.0),
                         "wheel_fl": (1.3, 1.3, 1.0), "wheel_fr": (1.3, 1.3, 1.0),
                         "wheel_rl": (1.3, 1.3, 1.0), "wheel_rr": (1.3, 1.3, 1.0)},
               "extra": ["spoiler", "turbo"]},
    "suv": {"scale": {"body": (1.0, 1.25, 1.05), "roof": (1.0, 1.2, 1.05),
                      "wheel_fl": (1.25, 1.25, 1.0), "wheel_fr": (1.25, 1.25, 1.0),
                      "wheel_rl": (1.25, 1.25, 1.0), "wheel_rr": (1.25, 1.25, 1.0)},
            "extra": []},
    "truck": {"scale": {"body": (1.35, 1.15, 1.1), "roof": (1.1, 1.1, 1.0),
                        "wheel_fl": (1.35, 1.35, 1.0), "wheel_fr": (1.35, 1.35, 1.0),
                        "wheel_rl": (1.35, 1.35, 1.0), "wheel_rr": (1.35, 1.35, 1.0)},
              "extra": ["spoiler"]},
}

COLOURS = {
    "red": "#c0392b", "blue": "#2563eb", "green": "#16a34a", "yellow": "#eab308",
    "orange": "#f97316", "purple": "#7c3aed", "pink": "#ec4899", "black": "#14181f",
    "white": "#e5e7eb", "silver": "#9aa7b8", "grey": "#6b7280", "gray": "#6b7280",
    "beige": "#c9bfa8", "brown": "#8b6f47", "cream": "#e8dcc0",
}

# size words -> (width x, height x, depth x)
SIZES = {
    "heavy": (1.3, 1.5, 1.3), "big": (1.4, 1.4, 1.4), "large": (1.4, 1.4, 1.4),
    "huge": (1.8, 1.8, 1.8), "small": (0.7, 0.7, 0.7), "tiny": (0.5, 0.5, 0.5),
    "long": (1.6, 1.0, 1.0), "wide": (1.0, 1.0, 1.5), "tall": (1.0, 1.6, 1.0),
    "thin": (1.0, 0.6, 1.0), "light": (0.8, 0.8, 0.8),
}

SYNONYMS = {
    "suspension": "suspension", "shock": "suspension", "absorber": "suspension",
    "engine": "engine", "motor": "engine", "battery": "battery", "body": "body",
    "shell": "body", "chassis": "body", "bonnet": "bonnet", "hood": "bonnet",
    "roof": "roof", "mirror": "mirrors", "mirrors": "mirrors", "side mirror": "mirrors",
    "fuel tank": "fuel_tank", "tank": "fuel_tank", "petrol tank": "fuel_tank",
    "exhaust": "exhaust", "silencer": "exhaust", "muffler": "exhaust",
    "headlight": "headlights", "headlights": "headlights", "head lamp": "headlights",
    "taillight": "taillights", "tail light": "taillights", "taillights": "taillights",
    "brake light": "taillights", "spoiler": "spoiler", "wing": "spoiler",
    "turbo": "turbo", "turbocharger": "turbo", "seat": "seat", "seats": "seat",
    "door": "door", "doors": "door", "wheel": "wheel", "wheels": "wheel",
    "tyre": "wheel", "tyres": "wheel", "tire": "wheel", "tires": "wheel",
}

REMOVE_WORDS = r"(remove|take off|take out|hide|delete|drop|detach|strip)"
SHOW_WORDS = r"(show|put back|restore|attach|fit|bring back)"
HIGHLIGHT_WORDS = r"(highlight|focus|point at|zoom to)"
ADD_WORDS = r"(add|put|attach|spawn|place|install|fit)"


class Car:
    """A buildable schematic. Starts empty; 'make a car' fills it in."""

    def __init__(self) -> None:
        self.parts: list[dict[str, Any]] = []
        self.highlighted: str | None = None
        self.rotation = {"x": -18, "y": 26}
        self.kind = "car"          # or "building"
        self.floors = 8

    # --- helpers ---------------------------------------------------------
    @staticmethod
    def _make(name: str, scale: tuple[float, float, float] = (1, 1, 1),
              colour: str | None = None, label_suffix: str = "") -> dict[str, Any]:
        t = TEMPLATES[name]
        return {
            "id": f"{name}-{len(Car._counter) if False else 0}",
            "name": name,
            "label": t["label"] + label_suffix,
            "x": t["x"], "y": t["y"], "z": t["z"],
            "w": round(t["w"] * scale[0]), "h": round(t["h"] * scale[1]), "d": round(t["d"] * scale[2]),
            "colour": colour or t["colour"],
        }

    def _add(self, name: str, scale: tuple[float, float, float] = (1, 1, 1),
             colour: str | None = None, label_suffix: str = "") -> dict[str, Any]:
        # adding a part that already exists replaces it (so "add heavy engine" upgrades)
        self.parts = [p for p in self.parts if p["name"] != name]
        part = self._make(name, scale, colour, label_suffix)
        part["id"] = f"{name}-{len(self.parts)}"
        self.parts.append(part)
        return part

    def _remove_kind(self, kind: str) -> int:
        before = len(self.parts)
        self.parts = [p for p in self.parts if p["name"] != kind]
        return before - len(self.parts)

    def _build_building(self, floors: int = 8) -> None:
        """A tower block: one tall core, a balcony slab and a window strip per floor."""
        self.kind = "building"
        self.floors = max(1, min(int(floors), 30))
        height = self.floors * 46
        self.parts = [{
            "id": "core-0", "name": "core", "label": f"Tower block ({self.floors} floors)",
            "x": 0, "y": 0, "z": 0, "w": 130, "h": height, "d": 130, "colour": "#c9bfa8",
        }]
        for i in range(self.floors):
            y = -height / 2 + 23 + i * 46
            self.parts.append({"id": f"balcony-{i}", "name": "balcony",
                               "label": f"Balcony, floor {i + 1}", "x": 70, "y": y, "z": 0,
                               "w": 26, "h": 8, "d": 96, "colour": "#a89f8a"})
            self.parts.append({"id": f"window-{i}", "name": "window",
                               "label": f"Windows, floor {i + 1}", "x": -20, "y": y, "z": -66,
                               "w": 70, "h": 16, "d": 4, "colour": "#3b4a5a"})
        self.highlighted = None

    def _build_base(self, style: str = "") -> None:
        """A standard car, optionally a named style (sports, suv, truck)."""
        self.parts = []
        spec = STYLES.get(style, {})
        for name in BASE_CAR:
            self._add(name, spec.get("scale", {}).get(name, (1, 1, 1)))
        for extra in spec.get("extra", []):
            self._add(extra)

    def state(self) -> dict[str, Any]:
        return {
            "parts": self.parts,
            "highlighted": self.highlighted,
            "rotation": self.rotation,
            "removed": [],
            "count": len(self.parts),
            "note": "Schematic, not a photograph or an accurate model of a real car.",
        }

    # --- the command parser ---------------------------------------------
    def command(self, text: str) -> dict[str, Any]:
        text = (text or "").strip()
        low = text.lower()
        if not low:
            return {"error": "try: make a car · add a heavy engine · paint it red", **self.state()}

        # whole-model commands
        if re.search(r"\b(make|build|create)\b.*\b(building|tower|block|apartment)\b", low):
            self._build_building(self.floors if self.kind == "building" else 8)
            return {"done": "built", "style": "building", "label": "apartment building",
                    "message": f"Built a {self.floors}-floor apartment block. "
                               "Try: 'add 3 floors', 'remove a balcony', 'paint it beige'.",
                    **self.state()}

        m = re.search(r"\badd\b.*?(\d+)\s*floors?\b|\badd\b.*\bfloors?\b", low)
        if m and self.kind == "building":
            extra = int(m.group(1)) if m.group(1) else 1
            self._build_building(self.floors + extra)
            return {"done": "floors", "message": f"Now {self.floors} floors.",
                    **self.state()}

        if re.search(r"\b(make|build|create)\b.*\bcar\b", low):
            style = next((s for s in STYLES if re.search(rf"\b{s}\b", low)), "")
            self._build_base(style)
            label = f"{style} car" if style else "car"
            return {"done": "built", "style": style or "car", "label": label,
                    "message": f"Built a {label} with {len(self.parts)} parts. "
                    "Add to it: 'add a heavy engine', 'add big wheels', 'paint it red'.",
                    **self.state()}

        if re.search(r"\b(clear|empty|delete everything|remove everything|start over)\b", low):
            self.parts = []
            self.highlighted = None
            return {"done": "cleared", "message": "Cleared. Say 'make a car' to start again.",
                    **self.state()}

        if re.search(r"\b(reset|put it back together)\b", low):
            self._build_base()
            self.highlighted = None
            self.rotation = {"x": -18, "y": 26}
            return {"done": "reset", "message": "Back to the standard car.", **self.state()}

        if re.search(r"\b(rotate|turn|spin)\b", low):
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

        # paint
        m = re.search(r"\b(paint|colour|color)\b.*\b(" + "|".join(COLOURS) + r")\b", low) or \
            re.search(r"\b(" + "|".join(COLOURS) + r")\b", low)
        if m and re.search(r"\b(paint|colour|color|make it|make the car)\b", low):
            colour = m.group(m.lastindex)
            for p in self.parts:
                if p["name"] in ("body", "bonnet", "roof", "door_front", "door_rear", "core"):
                    p["colour"] = COLOURS[colour]
            return {"done": "painted", "message": f"Painted it {colour}.", **self.state()}

        # add / remove / highlight
        action = None
        if re.search(ADD_WORDS, low):
            action = "add"
        elif re.search(REMOVE_WORDS, low):
            action = "remove"
        elif re.search(HIGHLIGHT_WORDS, low):
            action = "highlight"
        elif re.search(SHOW_WORDS, low):
            action = "add"

        if action is None:
            return {"error": "I understand: make a car, add <part>, remove <part>, "
                    "paint it <colour>, rotate left/right, clear.", **self.state()}

        # longest matching part word wins, so "fuel tank" beats "tank"
        keys = sorted(SYNONYMS, key=len, reverse=True)
        kind = None
        for key in keys:
            if key in low:
                kind = SYNONYMS[key]
                break
        if kind is None:
            return {"error": "I do not know that part. Try: engine, battery, wheel, "
                    "spoiler, turbo, seat, door, bonnet, roof, lights, exhaust.",
                    **self.state()}

        if action == "remove":
            if kind == "wheel":
                n = sum(self._remove_kind(w) for w in
                        ("wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr"))
                return {"done": "removed", "message": f"Removed {n} wheels.", **self.state()}
            if kind == "door":
                n = sum(self._remove_kind(d) for d in ("door_front", "door_rear"))
                return {"done": "removed", "message": f"Removed {n} doors.", **self.state()}
            n = self._remove_kind(kind)
            msg = f"Removed the {kind.replace('_', ' ')}." if n else "That part is not there."
            return {"done": "removed", "message": msg, **self.state()}

        if action == "highlight":
            self.highlighted = kind
            return {"done": "highlighted", "message": f"Highlighting the {kind.replace('_', ' ')}.",
                    **self.state()}

        # add
        size_word = next((w for w in SIZES if re.search(rf"\b{w}\b", low)), None)
        scale = SIZES.get(size_word, (1, 1, 1))
        suffix = f" ({size_word})" if size_word else ""
        if kind == "wheel":
            added = 0
            for w in ("wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr"):
                if not any(p["name"] == w for p in self.parts):
                    self._add(w, scale, None, suffix)
                    added += 1
            return {"done": "added", "message": f"Added {added or 4} wheels{(' (' + size_word + ')') if size_word else ''}.",
                    **self.state()}
        if kind == "door":
            self._add("door_front", scale, None, suffix)
            self._add("door_rear", scale, None, suffix)
            return {"done": "added", "message": "Added two doors.", **self.state()}
        if kind not in TEMPLATES:
            return {"error": f"I do not have a '{kind}' part.", **self.state()}
        self._add(kind, scale, None, suffix)
        return {"done": "added",
                "message": f"Added a {size_word + ' ' if size_word else ''}{kind.replace('_', ' ')}.",
                **self.state()}


STATE = Car()
