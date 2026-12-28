"""How a button is drawn, for ``page.js``: its fill, edge and words named by the page's own colours.

The owner's picks of 2026-12-28 (docs/superpowers/specs/2026-12-28-buttons-to-be-seen.md): no press is words alone. A
small one of a setting's kind is raised with a thin edge (``EDGE``); one at a song's line, or beside its words, is raised
with none, with a glyph in the accent that says what it does (``soft``).

    assert page.js(look("#clear-all")) == EDGE
"""

from __future__ import annotations

import json

_NAMES = ["--raised", "--border-strong", "--accent", "--review", "--muted", "--text"]


def look(selector: str) -> str:
    """The button ``selector`` finds: ``fill``, ``edge`` and ``words``, each the page's colour it is (else as computed),
    ``line`` (the words' underline), ``glyph`` (its name and colour, null for none) and ``raised``, whether it is 32 px
    high or more, as a finger's or a pointer's target of its own."""
    return """((b) => { const probe = document.createElement('i'); document.body.append(probe);
      const colours = %s.filter((n) => getComputedStyle(b).getPropertyValue(n)).map((n) => { probe.style.color = 'var(' + n + ')'; return [getComputedStyle(probe).color, n]; });
      probe.remove();
      const named = (v) => (/^rgba.*, 0\\)$/.test(v) ? 'none' : (colours.find(([c]) => c === v) || [0, v])[1]);
      const s = getComputedStyle(b), g = b.querySelector('svg');
      return { fill: named(s.backgroundColor), edge: named(s.borderTopColor), words: named(s.color),
               line: s.textDecorationLine, glyph: g && [(g.getAttribute('class') || '').replace(/^.*glyph-/, ''),
                 named(getComputedStyle(g).color)], raised: b.getBoundingClientRect().height >= 32 };
    })(document.querySelector(%s))""" % (json.dumps(_NAMES), json.dumps(selector))


EDGE = {"fill": "--raised", "edge": "--border-strong", "words": "--text", "line": "none", "glyph": None, "raised": True}


def soft(glyph: str, words: str = "--text") -> dict:
    """A soft button's look, with the glyph ``glyph``."""
    return {**EDGE, "edge": "none", "words": words, "glyph": [glyph, "--accent"]}
