# The phone says when one side is behind; a job that has said nothing shows its title alone

The owner's picks of 2026-12-04, after the mockups of row 4 of the design canvas "caracole design pass: card and
piano" (private artifact https://claude.ai/artifact/YLgBv9czBjccfwXp3E7CCq): "Combine A and C. Make the text
shorter (i.e. summarize). For instance, just say "Update the app" instead of "Update the app in F-Droid"", and, for
a running job's first text, "The title alone."

It builds on the spec of the same day, `2026-12-04-one-version-shown.md`: one version on both sides, the computer's
told to the phone in its state at a sync.

## 1. Behind

### When one side is behind

- The phone compares its own version with the computer's, as it last learned it at a sync: each read as its leading
  dotted numbers ("0.9.9", "1.0.0"; a debug build's suffix left out), compared number by number. A computer whose
  state names no version is an older caracole: behind. A version that can't be read as numbers compares with
  nothing: nothing is said.
- Equal: nothing is said anywhere. No computer set, or never synced: nothing.

### A. Said once, after a sync

- The sync that finds the two different says so in its own message at the library page's foot, as a sentence after
  its outcome (never a second message that would replace the first): one of
  - the computer behind: "Desk's caracole is older (0.9.0). Update it."
  - the phone behind: "This app is older than Desk's caracole (1.0.0). Update the app."
  ("Desk" the computer's name; the version in brackets the other side's; an older caracole that names none:
  "Desk's caracole is older. Update it.")
- The message's action is **Details**, which opens Settings at the computer's card.
- Once for each pair of versions, whoever started the sync (the Sync sheet, a pull down, Sync on Wi-Fi): the pair
  said is kept (a kv record of the phone's own, kept by a restore), and said again only when either version
  changes. A sync that fails says nothing of it.

### C. In Settings, and a dot on Sync

- Settings' computer card, under the address: the computer's name and version ("Desk · caracole 0.9.0"), and, while
  the two differ, an accent dot before it and one short line under it:
  - the computer behind: "Older than this phone's (1.0.0). Update it."
  - the phone behind: "Newer than this app (0.9.9). Update the app."
  Equal: the name and version alone, no dot, no line.
- The library page's Sync tab carries a small accent dot while the two differ (named for a screen reader: "The
  computer's caracole is older" / "This app is older than the computer's caracole"), and the Sync sheet it opens
  says the same sentence as A at its top, so the dot leads to its reason (the owner's yes of 2026-12-04, asked
  whether the sheet should say it too: "it should say "behind" indeed"; the mockup had the reason in Settings alone).
  The page loads with the last sync's word of it; each comparison the sheet makes tells both anew, the computer as it is
  then (2026-12-28: one updated since the last sync was still called older).
- Nothing else on the library page: no band under the tab row (option B, not chosen).

### What is not built

- The phone never asks any site whether a newer app exists: F-Droid tells the owner that.
- The computer's page says nothing about the phone.

## 2. A job that has said nothing: its title alone

- The notification of a running job whose stage has said nothing yet shows its title ("Downloading the site
  catalogues", "Adding <song>", "Redrawing sheets") and no text: `Working.STARTING` ("Starting…") goes. With others
  waiting, the text is the count alone ("2 waiting"). As soon as the job says a line, that line shows as today.
- Nothing else changes: the Journal's own line for such a job is as it is.

## Constraints

- The words are the page's and the app's (short, no "…" on a button, "Not now" never "Later"); 44 px targets.
- The phone agrees with the computer to the byte where a page's script or data changes: the corpus regenerated.
- The pages' rules: nothing from the network, CSP hashes, no innerHTML.
