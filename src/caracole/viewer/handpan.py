"""The handpan: a steel pan of tone fields round a central ding, each field one note, which the viewer draws from
above and lights by pitch class. On top of theory.py and winds.py.

**The one pan**, the owner's decision of 2026-12-01 (docs/superpowers/specs/2026-12-01-instruments-in-the-rail-design.md
§4.3): **D Kurd 10**, ding D3, tone fields A3 B♭3 C4 D4 E4 F4 G4 A4 C5: D natural minor, all seven notes, below A3
only the ding, and the tenth note, C5, on top. Its notes are the makers' listings, read on 2026-12-01 (Sela,
Schlagwerk, Nebula, Meinl Sonic Energy, Lark in the Morning, Thomann): every maker sells the D Kurd with these.
No 9-note pan and no bottom notes ("9+2"): none is shipped, so ``Pan`` has no field for them; a later pan is new
rows of ``PANS``, and the handpan's instrument names its pan by its ``layout`` (instruments.py ``HANDPAN``).

**Where each field sits** follows the owner's own D Kurd 10, from their photo of 2026-12-01, mirrored as they play it
(B♭3 to the left of A3), with D4, B♭3 and F4 moved down from the photo at their word: a row a field, ``(note, angle,
distance)``, the **angle** in degrees clockwise from the far side of the pan as it sits on the player's lap (0°
farthest, 180° nearest the player, 90° their right, 270° their left), the **distance** from the centre in
hundredths of the shell's radius (0.73 is 73): three integers, so the page's static block holds no decimal for
Python and Kotlin to format apart, and the page divides by 100. A field on the axis (A3, at 180°) is on neither
side.

**A chord on the pan** (``chord_on_pan``) is every note of the pan whose pitch class is one of the chord's tones
(``winds.chord_steps`` on its root), in every octave, the ding too, and the tones it has no note for, by their
steps; **a key** (``key_on_pan``) the same of its scale (``theory.SCALES``). An A♯ is the pan's B♭3: a pitch class
names a note, never a spelling. ``static_data`` is what the page's static block carries (``winds.pans``), ``pdf_lines`` what a song's PDF on the
pan starts with; the answers are copies.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from collections.abc import Mapping

from caracole.viewer import harmony
from caracole.viewer.theory import SCALES, Chord, Key, spelling
from caracole.viewer.winds import chord_steps


@dataclass(frozen=True)
class Pan:
    """A handpan: its name ("D Kurd 10"), its ding's note (MIDI), and a row a tone field, low to high: its note, its
    angle and its distance in hundredths of the shell's radius (the module's docstring)."""

    name: str
    ding: int
    fields: tuple[tuple[int, int, int], ...]


PANS: dict[str, Pan] = {
    "d-kurd-10": Pan("D Kurd 10", 50, (
        (57, 180, 73),  # A3, nearest the player, on the axis
        (58, 226, 73),  # Bb3, lower left
        (60, 130, 71),  # C4, lower right
        (62, 270, 75),  # D4, level with the ding, on the left
        (64, 90, 79),  # E4, level with the ding, on the right
        (65, 310, 79),  # F4, a little above G4, on the left
        (67, 56, 79),  # G4
        (69, 354, 80),  # A4, the farthest, just left of the axis
        (72, 22, 79),  # C5, just right of it
    )),
}


def pan_notes(pan: Pan) -> list[int]:
    """The pan's notes: its ding, then its fields' notes, low to high."""
    return [pan.ding, *(note for note, _, _ in pan.fields)]


def _on_pan(pan: Pan, root: int, steps: list[int] | tuple[int, ...]) -> tuple[list[int], list[int]]:
    notes = pan_notes(pan)
    held = {n % 12 for n in notes}
    wanted = {(root + s) % 12 for s in steps}
    return sorted(n for n in notes if n % 12 in wanted), [s for s in steps if (root + s) % 12 not in held]


def chord_on_pan(pan: Pan, chord: Chord) -> tuple[list[int], list[int]]:
    """The pan's notes whose pitch class is one of ``chord``'s tones, low to high, and the chord's steps
    (``winds.chord_steps``) it has no note for."""
    return _on_pan(pan, chord.root, chord_steps(chord))


def key_on_pan(pan: Pan, key: Key) -> tuple[list[int], list[int]]:
    """The same of ``key``'s scale: the pan's notes in it, low to high, and the scale's steps it has no note for."""
    return _on_pan(pan, key.tonic, SCALES[key.mode])


def static_data() -> dict[str, dict[str, Any]]:
    """The page's static block's ``winds.pans``: each pan by its id, ``{"name", "ding", "fields": [[note, angle,
    distance], …]}``, every number an integer. A fresh copy."""
    return {pan_id: {"name": pan.name, "ding": pan.ding, "fields": [list(row) for row in pan.fields]}
            for pan_id, pan in PANS.items()}


def pdf_lines(pan: Pan, key: Key | None, readable: Mapping[str, Chord]) -> list[str]:
    """What a song on the handpan starts with in its PDF (pdf_text.py): the pan, its ding then its fields, each note
    named in the key's spelling with its octave ("Handpan D Kurd 10: D3 · A3 Bb3 C4 D4 E4 F4 G4 A4 C5"); a line a
    chord of ``readable`` (each by its name as the song writes it), every note of the pan it lights, low to high, the
    ding too, and the tones it lacks by their names in the key ("E7: D3 D4 E4 · no G#, B"; "B: not on the pan");
    then an empty line."""
    names = spelling(key)

    def named(note: int) -> str:
        return f"{names[note % 12]}{note // 12 - 1}"

    lines = [f"Handpan {pan.name}: {named(pan.ding)} · " + " ".join(named(n) for n, _, _ in pan.fields)]
    for name, chord in readable.items():
        lit, lacks = chord_on_pan(pan, chord)
        if not lit:
            lines.append(f"{name}: not on the pan")
            continue
        tones = [tone for tone, _ in harmony.chord_tones(chord, key)]
        steps = chord_steps(chord)
        missing = [tones[k] if k < len(tones) else names[(chord.root + s) % 12]
                   for k, s in enumerate(steps) if s in lacks]
        lines.append(f"{name}: " + " ".join(named(n) for n in lit) + (f" · no {', '.join(missing)}" if missing else ""))
    return [*lines, ""]
