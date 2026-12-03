"""A kazoo: a test instrument whose script draws its own pane in the rail (instruments.js ``rail``), with variants if
asked, registered as the page loads.

``kazoo(monkeypatch, *, rail=True, variants=False, throws=False)`` adds it to ``instruments.INSTRUMENTS`` and
``version.INSTRUMENTS`` and appends its registration to the script ``page._winds`` and ``book._winds`` give, so a
sheet or a songbook built afterwards registers it as it loads, its policy hashing the script with it. Its parts:

- ``rail(view, pane, ui)`` (unless ``rail`` is False; one that throws with ``throws``): ``p.kz-rail`` "Kazoo at
  <shift> · <n> chords", ``p.kz-var`` the variant played's name ("" for none), ``div.chips[data-f="var"]`` a
  ``button[data-var]`` a variant of ``view.data.winds.variants.kazoo``, the one played ``aria-pressed="true"``, its
  click ``ui.setVariant(id)``, and ``button.kz-again[data-f="kz"]``, whose click calls ``ui.again()``; each call
  counts in ``window.kzDrawn``;
- ``diagram`` and ``notes``: test_viewer_instruments_page.py ``REGISTER``'s ("hum <root>", the root's note).

With ``variants``: "a" (A, "in A", 69) and "b" (B, "in B", 71), "b" the default, and an easy table of its own,
``kazoo-keys``, relative to the variant's lowest note as a whistle's is: ((0, 5), (2, 9)).
"""

from __future__ import annotations

from caracole.viewer import book, instruments, page, version
from caracole.viewer.instruments import Instrument, Variant

VARIANTS = (Variant("a", "A", "in A", 69), Variant("b", "B", "in B", 71))

PARTS = """{
  diagram: (view, chord, bare) => { const p = document.createElement('p'); p.className = 'kz' + (bare ? ' bare' : '');
    p.textContent = 'hum ' + view.names[chord.root]; return p; },
  notes: (view, chord) => [60 + chord.root],
"""

RAIL = """  rail: (view, pane, ui) => {
    window.kzDrawn = (window.kzDrawn || 0) + 1;
    THROW
    const line = pane.appendChild(document.createElement('p'));
    line.className = 'kz-rail';
    line.textContent = view.instrument.name + ' at ' + view.shift + ' · ' + view.chords.length + ' chords';
    const named = pane.appendChild(document.createElement('p'));
    named.className = 'kz-var';
    named.textContent = view.variant ? view.variant.name : '';
    const chips = pane.appendChild(document.createElement('div'));
    chips.className = 'chips';
    chips.dataset.f = 'var';
    for (const [id, label] of (view.data.winds.variants || {}).kazoo || []) {
      const b = chips.appendChild(document.createElement('button'));
      b.type = 'button';
      b.dataset.var = id;
      b.textContent = label;
      b.setAttribute('aria-pressed', view.variant && view.variant.id === id ? 'true' : 'false');
      b.addEventListener('click', () => ui.setVariant(id));
    }
    const again = pane.appendChild(document.createElement('button'));
    again.type = 'button';
    again.className = 'kz-again';
    again.dataset.f = 'kz';
    again.textContent = 'Again';
    again.addEventListener('click', () => ui.again());
  },
"""


def registration(*, rail: bool = True, throws: bool = False) -> str:
    """The kazoo's registration with instruments.js, as a script."""
    parts = PARTS + (RAIL.replace("THROW", "throw new Error('kazoo');" if throws else "") if rail else "")
    return "\nwindow.caracoleInstruments.register('kazoo', " + parts + "});\n"


def kazoo(monkeypatch, *, rail: bool = True, variants: bool = False, throws: bool = False) -> Instrument:
    """The kazoo, added to the instruments and registered by every page built after (the module's docstring)."""
    if variants:
        inst = Instrument("kazoo", "Kazoo", "kazoo", capo=False, about="Hum along.", easy="kazoo-keys",
                          variants=VARIANTS, variant="b")
        monkeypatch.setitem(instruments.EASY, "kazoo-keys", ((0, 5), (2, 9)))
    else:
        inst = Instrument("kazoo", "Kazoo", "kazoo", capo=False, about="Hum along.")
    monkeypatch.setattr(instruments, "INSTRUMENTS", (*instruments.INSTRUMENTS, inst))
    monkeypatch.setattr(version, "INSTRUMENTS", (*version.INSTRUMENTS, inst))
    script = page._winds() + registration(rail=rail, throws=throws)
    monkeypatch.setattr(page, "_winds", lambda: script)
    monkeypatch.setattr(book, "_winds", lambda: script)
    return inst
