# Drop the review: a song's "Needs review" settled with no match

2026-12-10. A small change. The owner: "an extra option for 'drop this, don't accept anything', upon choosing this,
then the 'needs review' tag is dropped entirely"; and of this design: "I aprove the design of drop the review as
described".

## Why

A song in review offers its candidates and "None of these". None of these rejects the candidates shown (`[reject]`),
and the next match may put the song back in review with the rest, or with new ones once the catalogue is read
again. The one way to stop it for good is to ignore the song, which takes its lyrics and every other site with it.

## Goals

- A third answer to a review, **"Drop the review"** (its hint: "No match. Stop asking."): nothing is accepted,
  nothing is rejected one by one, and the song never needs review again, whatever candidates turn up later.
- The song stays an ordinary wanted song Ultimate Guitar doesn't have: still looked for on its artist's UG page, on
  LaCuerda and the other sites, with its lyrics. Not ignored.

## Non-goals and anti-goals

- "None of these", a pick, a pin and ignore are as they are.
- Not a second kind of ignore: nothing else about the song changes.
- Never a review that comes back by itself after it was dropped.

## Approaches

- **A list of songs with no review, in overrides.toml (picked).** `[no_review]`, written as `[ignore]` is: it
  survives a lost database, it is in the file the owner can read and edit, and deleting the line undoes it.
- **"None of these" rejecting every candidate, shown or not.** The review comes back when the catalogue changes.
- **Ignoring the song.** It loses its lyrics and every other site.

## The design

- **overrides.toml** gains `[no_review]`, the shape of `[ignore]` (the songs' names as written, matched by the
  song's key), read into `Overrides`, written by one `add_*` function of overrides.py (tomlkit, comments kept),
  among a song's entries wherever those are listed, moved or removed with the song (`SONG_TABLES` and what reads it:
  a removal, a re-keying, the phone's `phone_overrides`, a sync's unit).
- **The matcher** (match.py): for a song in `[no_review]`, a result that would be a review is not found, with no
  candidates kept; the song's `review` flag is never set. Everything else is as for any song:
  - an accept (an exact match that appears later) is still accepted (caracole's call 1);
  - a `[match]` or a `[pin]` of the song wins, as it does over anything (call 2);
  - being not found, the song is looked for on its artist's UG page and the other sites as any song not found.
- **`caracole review`**: at a song's prompt a key `d`, "drop the review", beside `n`, `p` and `i`; and
  `caracole review --song "A - T" --drop`. Each writes `[no_review]`, clears the song's review and says so in one
  line. `--drop` with `--pick` or `--none` is refused.
- **The served pages**: the picker on a song's card and the review page (`GET /review?song=`) gain a last row
  under "None of these": **Drop the review**, "No match. Stop asking." `POST /review` takes it as its answer and
  queues `caracole review --song … --drop`, as it queues the other answers; it fetches nothing ("Fetch at once"
  doesn't apply, as for None of these).
- **A review with no candidates** (today its card only says to run `caracole review`): the card gets a "Drop the
  review" button that posts the same answer (call 3).
- **Afterwards** the card is a song not found's: "Look in the catalogue" is there, and a song picked there is a
  `[match]`, which wins. The Needs review filter and its count no longer hold the song.
- **The file-opened library page** (no server) says the command, as it does for the other answers.
- **Undo**: delete the song's line under `[no_review]`; the next match reviews it again if it would.

## The phone, the tests, the documents

- The phone follows to the byte: `Overrides.kt` and `OverridesStore`/`OverrideWriters` read and write
  `[no_review]`, the matcher's port drops the review, `ReviewRunner` takes the answer, the library page's assets
  are the computer's; the corpus is regenerated in the same commits and the Kotlin tests pass.
- **An older app**: overrides.toml refuses a table it doesn't know, on both sides, so a phone on 1.0.4 can't read
  a library whose overrides hold `[no_review]`. Accepted by the owner: the phone needs the next release before it
  syncs with a computer that used the option. The release's What's new says the option.
- Only index.html's cards and the review page change: `PAGES_VERSION` stays.
- docs/usage.md (the review, overrides.toml's tables), AGENTS.md files of the touched folders, in the same commits.

## Left to the builder

- Where in `match.py` the drop is applied so that the stored candidates, the to-do page and the counts all agree.
- The row's and the button's markup, in the picker's own form.
- What the run's summary and `caracole review`'s closing line count it as ("dropped N").

## Calls caracole made, approved by the owner with the design

1. An exact match that appears later is still accepted.
2. A match or a pin made by hand afterwards wins over the drop.
3. A review with no candidates gets the button too.
