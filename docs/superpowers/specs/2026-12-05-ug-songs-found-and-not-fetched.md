# Ultimate Guitar: a song the search finds is a song the fetch can reach

The owner, 2026-12-05, on the phone (app 1.0.1): "I searched for dady freyr, which had songs in ultimate guitar. But
when I requested to fetch them, they were not downloaded and sheets were not made. They do exist as I independently
verified they were on ultimate guitar." And, of what follows from it: "Check if this issue is affecting other parts
of the code and harden not only them, but our exposure to them in the future."

The investigation, which this spec is built on and whose numbering of places it uses:
`.superpowers/sdd/investigations/dadi-freyr.md` in the main checkout (its failing tests on the branch
`investigate/dadi-freyr`, a055c0d87). Read it whole first.

This spec is Ultimate Guitar's part: places 1, 2, 3, 4, 5 and 8. The other sites' part, and the checks that keep the
class from coming back, are a second spec, built after this one.

## What went wrong, in short

- The phone held the address of Daði Freyr's page on Ultimate Guitar twice (in his tabs' rows, `ug_artist_tabs.page`,
  and in UG's artist directory), and its fetch looked for it only in three places where it wasn't. It asked UG
  nothing (the Journal: "1 ask (LRCLIB 1)") and then said "UG has no chords for it" and "Not on the sites".
- The computer's fetch reads the directory; the phone's port never followed (place 1, 2).
- On both sides: a song picked from a search row is read less fully than one found by name on its artist's page (a
  text tab the row counts is never fetched: place 4; ukulele chords likely the same: place 5); an artist's page read
  from a pasted link leaves no address the fetch reads (place 8); and a lookup that could ask UG nothing still marks
  the song checked, which every later reader takes for UG's answer (place 3).

## The rules after this change, the same on both sides

1. **Where an artist's page is.** The fetch looks, in this order: the owner's `[artist_url]`; the address this device
   learned from a tab page (kv `ug:artist_url:`); the page the song's own listed tabs name (`ug_artist_tabs.page`,
   through `artist_tabs.artist_page` / `ListedTabs.artistPage`, used by the search alone until now); the artist
   directory (`directory.artist_page_for`, ported to the phone as it is, its choice among namesakes included). So
   whatever a search lists from an artist's page can be asked for at that page, with or without a directory row, on
   the phone as on the computer.
2. **A song whose tabs are an artist page's.** A matched or picked song whose keys UG's sitemap index does not hold
   and `ug_artist_tabs` does is read as an artist-page song is today when found by name: the lists of the kinds its
   rows count (chords, tabs; ukulele chords if place 5 proves real, shown by a test first), the sheet and the tab kept
   from them. No list is asked for a kind its rows do not count, and a lookup stays within its budget of requests to
   UG (`lookup_requests`, 6): say in the report how many requests the fullest case sends.
3. **Typed by name** (no pick): `artist_is_known` / `artistIsKnown` agree, the directory and the listed tabs' page
   counted on both sides.
4. **Nothing asked is no check.** When no address is known after rule 1, the pass sends nothing, marks no check
   (`ug:artist_page_checked:` unset, `ug_checked_at` not moved by that pass), and the lookup's stages and the
   Journal say so in words of their own: that Ultimate Guitar wasn't asked because its page for this artist isn't
   known, with the way on (paste one of the artist's tab links from Ultimate Guitar), never "UG has no chords for
   it", "UG has no sheet to keep" or "Not on the sites". The words are the builder's to choose, short and plain, the
   same on both sides; the corpus holds them.
   - Place 6 (three slugged tabs read, none naming the artist's page) did ask UG: its mark stays, but its words must
     say what happened (the artist's page could not be found), not that UG lacks the song.
   - Place 7 (a song UG's sitemap index does not list at all, its artist unknown too) stays as it is: the index is
     UG's own listing, read from UG, and "Not in UG's catalogue under this name" is honest.
5. **The owner's two songs.** They are in the phone's library with a `[match]` and a check marked by the faulty pass.
   A new Fetch of each must ask UG at once and keep its sheet; nothing of the old mark may stand in the way (a test:
   that state, then a lookup).

## What must not change

- Politeness: the same clients, paces, budgets, cache and blocks; one more list request only where rule 2 asks for
  it; no request to any address robots.txt closes; nothing by itself (no pass is added).
- A slugged tab, a pinned tab and kept versions (places 10 to 12, sound).
- The computer already fetches these songs by the directory: its answers for today's corpus records stay, but where
  a record states place 3's mark, which changes by rule 4.

## Proof

- The investigation's tests lose their expected-failure marks and pass: `ArtistRouteTest`'s two, the replay's two
  records, tests/test_get_directory_artist.py's xfail.
- New records in the corpus, each replayed by the phone to the byte: `artist_page_for`'s answers as data (its
  namesake rules); a page named by the listed tabs alone (no directory row); a picked song with a text tab alone and
  one with chords and a tab; an artist read from a pasted link, then one of its songs fetched; no address at all
  (rule 4: no request, no mark, the words); the owner's state (rule 5); and at least one whole lookup that starts
  from a UG search row's pick (`{artist, title, ug}`), which no record does today.
- android/AGENTS.md's section on the phone's lookups (it names three sources), the KDocs, src/caracole/AGENTS.md and
  docs/usage.md where they describe the artist page's route.
