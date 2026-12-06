# A structured export of the Journal, and of one request, for debugging

The owner, 2026-12-05, while a failed fetch on the phone was being investigated from screenshots and pasted text: "In
order to facilitate debugging this issue. Allow a journal wide and individual song structured export for debugging".

Why: that investigation needed the request's stages and words, how many requests it sent to which site, what the
phone's indexes held for the song and artist, and which records its fetch read. The owner could show only what the
Journal prints. A file that holds all of it turns "it didn't fetch" into something a reader can settle without the
device.

## What is exported

Two files, the same shape on the phone and on the computer, JSON (UTF-8, keys in a fixed order, a `format` number
first), each made on request and kept nowhere:

- **The whole Journal**, `caracole-journal-<date>.json`:
  - `made`: when; `side`: "phone" or "computer"; caracole's version and, on the phone, the app's whole versionName;
    the schema and key versions; the sheets' design (the code's and the one accepted);
  - `sites`: for each provider, whether it is on, its cooldown if any, the requests it was sent in the last hour and
    day as the politeness counts them, and how fresh its index is (its newest listing's date, its rows' count);
  - `library`: how many songs by status, and nothing more of them;
  - `requests`: every request the Journal holds, newest first, each as below.
- **One request**, `caracole-request-<id>-<date>.json`: the head above, then:
  - `request`: its id, kind, what was asked (the fields it was queued with: artist, title, the picks such as `ug`,
    `lacuerda`, `tab`), when it was asked, started and ended, its state, its outcome's word, reason and next step as
    the Journal shows them, each stage with its state and words, and its whole Output;
  - `asks`: every request it sent to a site, in order: the provider, the method and address, the status answered or
    the error's kind, whether it came from the cache, and how long it took; and its count by site (the line "1 ask
    (LRCLIB 1)" as data). An address is a site's public page; no header, cookie or token is ever written;
  - `song` (a request that names a song the library has): its keys, status, match (decision, step, what it matched),
    each site's marks (when each was last checked and what that left: `ug_checked_at`, the per-song records of
    `songs._PER_SONG_KV`), its lyrics' state, its versions and files by name, and its entries in overrides.toml;
  - `known`: what this device's indexes hold for that song's and its artist's keys, the rows a fetch could read and
    those only a search reads, each named by its table: Ultimate Guitar's sitemap index, its artist's listed tabs
    (with the page they name), its artist directory, the learned artist page; LaCuerda's, gtptabs.com's,
    harptabs.com's and gametabs.net's candidates (and iReal Pro's on the computer); capped at 200 rows a table, the
    cap said when it cuts.
  In the whole Journal's file each request carries `request` and `asks`; `song` and `known` only in a single
  request's file (they are what makes it large).

## Where it is asked for

- **The Journal tab**: one quiet action at the tab's head, "Export for debugging", for the whole Journal.
- **A request's tile**, in its Output once opened: "Export this request".
- On the computer the browser saves the file (a download). On the phone it goes to Android's share sheet, as the
  library's Export does, so it can be sent to whoever is debugging.
- Beside each, one muted line saying what the file holds: "Your songs' names, the sites' addresses asked and this
  device's records of them. No password or token."

## Rules

- Read-only: making a file changes nothing (no request to any site, no write to the database, no lock taken on the
  computer: one read transaction, as `caracole search`).
- Nothing secret: the form token, a cookie, the computer's own address as the phone knows it and any header are
  left out; a test greps the file for the token and for `Authorization`.
- The page's rules: nothing from the network but caracole serve's own routes, no innerHTML, the routes behind the
  same checks as the Journal's own (the form token in the header for a read, as `/requests.json`).
- The same structure on both sides: Python states it (a builder in src/caracole/web/), the corpus holds a record of
  each file for a fixed world, the phone's Kotlin builds the same bytes for the same world.
- Sizes: a request's file a few hundred kilobytes at most; the whole Journal's capped at the 100 requests the
  Journal keeps.

## Not built

- An export from a song's card (a request's file already holds its song; say in the report if a card's own export
  would be cheap once this is in).
- Sending the file anywhere: caracole writes it; the owner shares it.
