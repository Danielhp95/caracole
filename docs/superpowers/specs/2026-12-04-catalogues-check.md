# The phone looks, once a week, for newer site catalogues

The owner's question and choice of 2026-12-04: "The site catalogues that are being hosted on github are updated over
time. Is this being monitored by user apps at all?" It was not: the app asks GitHub about the catalogues only at a
tap, and the one hint that they age is Settings' line ("Of 24 Nov · 3 weeks old"). Offered a nudge from age alone,
a light check, or an automatic download, the owner chose: "Build option 2, the light check".

Who it is for: a phone with no computer, which a public 1.0 adds. A phone that syncs gets its computer's indexes at
each sync.

## The check

- **What is asked**: the release's listing, `api.github.com/repos/Danielhp95/caracole/releases/tags/indexes`, the
  download's first request, with caracole's own user agent: one request. Never the file, never its asset's address:
  the download still waits for a tap (the owner's rule stands for everything but this one request; the root
  AGENTS.md, "The site catalogues, published for a phone with no computer", says so).
- **When**: by itself, at most once in 7 days (a record of the phone's own, the time of the last look, whatever it
  found; a restore keeps it), on an unmetered network alone, and not while the battery is low; as a background work
  of the app's, as its daily backup and YouTube's pass are. Only on a phone whose catalogues were downloaded by a
  tap at least once (kv `catalogues:imported`): one that never took them is the Getting started card's to offer.
- **Not when**: the switch is off (below); kv `catalogues:not-before` holds a time still ahead (GitHub's limit, as
  the download keeps it: nothing asked before it); a catalogues download waits or runs.
- **What it finds**: this app's schema's newest file, by its name's stamp (core.catalogues' own choice, the
  download's). It is newer when its stamp is later than how fresh the phone's site indexes are already
  (`SiteCatalogues.fresh`: the catalogues imported last, or a computer's indexes a sync merged, the newer of the
  two). Then the phone notes it (its name, its date, its size); otherwise it forgets any note it had.
- **What goes wrong**: an error, a refusal, a listing it can't read: silent, nothing noted, nothing alerted, the
  next look a week on. A 403 or 429 with no requests left: the time GitHub gives kept in `catalogues:not-before`, as
  the download does. No file of this schema, only a newer schema's: nothing said here.
- A download that ends, by a tap, forgets the note.

## Saying it

- **Settings**, the site catalogues' row: under "Of 24 Nov · 3 weeks old", while a newer file is noted, one line:
  "Newer ones are out (1 Dec · 52 MB)", the Download button as it is.
- **The library page**: once for each newer file, the page's message at the foot, "Newer site catalogues are out
  (1 Dec · 52 MB)", its action **Download**, which starts the same flow as Settings' button (a metered network's
  question and all). Said the next time the library page is in front, not as a notification.
  *Since 2026-12-28* a card over the search box offers it instead, beside the sheets' new design when both wait, and
  stays until it is downloaded or put away with Not now, which is what "once" means now (the owner's pick 5D:
  2026-12-28-buttons-to-be-seen.md).
- **The switch**: in Settings, under the catalogues' row, "Look for newer ones weekly", on by default (kv
  `phone:catalogues-check`, the phone's own, kept by a restore). Off: no look, and any note forgotten.

## Constraints

- No test reaches the network: the listing's fixtures are the download's (tests/fixtures/github/), every Kotlin
  test under `caracole.network=loopback`.
- The words are the app's (the site catalogues, never "index"); 44 px targets; no notification for it.
- docs/phone.md and android/README.md say it in a sentence each; android/AGENTS.md where the catalogues' download
  is described.
