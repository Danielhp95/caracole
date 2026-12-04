# The sheets' design version: the newer page wins, and a redraw asked first

The owner's request of 2026-12-04, after 0.9.9 showed the laptop's older sheet pages on the phone: "Make it so
that newer versions are preferred. … when a new version of the app is made that changes the design of the sheets,
… the user is notified with a small pop-up and is asked if they want to re-do their sheets. I also want a place
where this redrawing can be triggered manually."

## What is true today

- A page caracole writes (`sheet.html`, `sheet (auto).html`, `version-<tab>.html`, `harmonica-N.html`,
  `songbook.html`) carries nothing that says what made it.
- The computer records each written page's SHA-256 and size alone (render.py `_note_written`, kv `render:files:`);
  `viewer.page.build_version()` is a hash, used for songbooks. caracole's own version is 0.1.0 and never moves.
- The phone records, for each song, the unit's digest and its build (kv `render:<id>:phone`; RenderBuild: a hash of
  the app's versionName, its code and its data), and redraws its own pages by itself at its start when that build
  changed (PhoneRender.stale, Assembly.start).
- A phone synced with a computer serves the computer's page of a song whenever the computer made one of the song as
  the phone holds it (PhoneRender, LibraryFiles), however old the computer's caracole is.

So nothing can say which of two pages is newer.

## The owner's decisions (2026-12-04)

1. The newer page is preferred.
2. A design change asks before redrawing; an update that fixes pages without changing their design redraws them
   silently, as today.
3. Both sides ask: the phone and the computer's library page.
4. The redraw by hand lives in the phone's Settings, in the Your library card.

## The design

### A number for the sheets' design

- `PAGES_VERSION`, an integer in Python (`src/caracole/viewer/page.py`), bumped by hand by a change that alters how
  a page looks or works for its reader (layout, controls, words), never for a change of bytes alone. It starts at
  **2**: every page written before it is version 1. The root AGENTS.md says when to bump it.
- The Kotlin side reads it from the conformance corpus (never retyped), as it reads the rest of page.py's data.
- Every page caracole writes carries it in its head: `<meta name="caracole-pages" content="2">`. A page without the
  tag is version 1. Both sides write the same bytes (the corpus's page vectors regenerated).

### The newer page wins on the phone

- For each song, the phone compares the mirror's page's version (read from its tag) with the design the phone draws
  in now (below). The mirror's page is served, and the phone draws none, only while it is at least as new; an older
  one is passed over, and the phone draws and serves its own, as for a song the computer never made a page of.
- A tie keeps today's behaviour: the computer's page.

### The design each side draws in, and the question

- Each side keeps the design its pages were last drawn in, kv `pages:design` (an integer). A library with no page
  yet (a fresh install, a new phone) takes the current `PAGES_VERSION` silently: there is nothing to ask about.
- When the code's `PAGES_VERSION` is higher than `pages:design` and the library has pages, a question is pending:
  - nothing redraws existing pages by itself: the phone's start-up redraw (PhoneRender.stale's job) and the
    computer's nightly render leave them as they are, so a declined redraw also holds back silent fixes until the
    redraw happens. A song that is new, or whose own data changes (a lookup, a sync's take), gets its page in the
    new design: that page is being made anyway;
  - the library page shows a small message at its foot, the pages' existing message box: "This version draws
    sheets in a new design. Redraw your 312 sheets? It's all done on this phone, no data used. You can also do it
    later in Settings.", with **Redraw** and **Not now** (the owner's additions of 2026-12-04: say it is all local,
    which it is: a redraw sends no request; and say Settings has it. On the computer: "on this computer", and the
    Settings sentence names `caracole render --redraw` instead, or is left out). On the phone the app says it
    (`window.caracoleMessage.say`); on the computer, caracole serve's library page. The offline `index.html` has no
    server to answer and shows nothing;
  - **Redraw** sets `pages:design` to `PAGES_VERSION` and queues the redraw of every page as a job (the phone's
    render job, the computer's `caracole render`), its progress shown as a sync shows its own (the owner's
    ask of 2026-12-04, "a progress bar at the top, like when syncing"): on the phone, the foreground notification
    with its bar ("Redrawing sheets · 120 of 312", Working.Shown's progress counted per song), and whatever the page
    itself shows at its top while a sync runs, the same for a redraw; on the computer, the served page's job line;
  - **Not now** notes it (kv `pages:design-declined`, the version declined) and the message is not shown again for
    that version. Settings (phone) still offers the redraw.
- When `pages:design` equals `PAGES_VERSION`, everything is as today: a changed build redraws silently.

### Redraw by hand

- Phone: Settings' Your library card, beside Backups: a line saying the sheets' state ("Sheets in this version's
  design", or "Sheets in an older design"), and **Redraw sheets**, which does what Redraw does, whatever the state.
- Computer: `caracole render --redraw` does the same from a terminal (docs/usage.md).

## Out of scope

- A version of caracole itself on the computer (it stays 0.1.0).
- PDFs: they are not the viewer's design.
- Releasing: a separate step, on the owner's word.
