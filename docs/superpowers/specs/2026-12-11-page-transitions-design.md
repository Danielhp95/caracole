# Moving between pages: design

2026-12-11. The owner: "I want to have some basic animation indicators for some movements across pages, like going out
from a music sheet, as it takes a little bit of time and it feels stuck." Where: "The phone app, mostly opening and
leaving a sheet." Of the two things offered (acknowledge the press at once; make the arrival quicker), "Do 1 and 2. Do
a check for how to speed things up for a faster feel across all transitions in the codebase."

The evidence is the study of the same day, `.superpowers/research/2026-12-11-transitions.md` (cited below as §N), its
probes in `.superpowers/sdd/transitions/scratch/`.

## Why

Leaving a sheet on the phone takes 10.8–11.4 s (median, emulator, 2,000 songs; §2), and for all of it the sheet stays
frozen with nothing to say a press was heard. About 90 % of that is the phone's server building index.html again
(9.6–10 s; §3); the computer takes 1.6 s for the same page, three quarters of it estimating every song's key again
(§3). The ‹ is a forward link: it rebuilds the page and lands at the list's top, where Back keeps the reader's place
(§1, item 2). The WebView refuses to keep the library alive under the sheet because every answer says `no-store`
(§4 P3). Opening a sheet (0.2–0.9 s) is a hiccup, not a hang (§3).

## Goals

1. Every press that loads another page says at once that it was heard: on the page (a tint on what was pressed), and
   in the app a thin accent bar at the top until the new page shows.
2. Leaving a sheet, by ‹ or by Back, brings the library back at the reader's place, at once when the WebView kept it
   and quickly when it didn't.
3. The library page costs its servers little to serve, on the phone and the computer, and the app's first page
   gains as much as a return does.
4. A library page that must be drawn from scratch shows its bar and first screen before the rest.

## Non-goals and anti-goals

- Not built (each the study's verdict):
  - a second WebView for sheets over a live library (§4 P8): 600–1,000 lines and a dozen device tests for a native
    slide and immunity from eviction, which bfcache gives most of;
  - cross-document View Transitions (§4 P7): they never run into or out of a sandboxed page, which every sheet is;
  - Speculation Rules (§4 P6): they save 80–100 ms of a 430 ms sheet;
  - shipping less data up front (§4 P1c): a large change of library.js, card.js, the file page and the corpus, for
    client time this design shortens otherwise.
- No animation for its own sake: no slide, no fade between pages; the bar is the one moving thing, and it stays
  still where animations are off.
- The pages never wait on the app: everything on them works the same in a desktop browser and in the WebView.
- No change to what any page shows once loaded: the kept page is the page built afresh, byte for byte.
- No blue flash on a tap (the owner's ask of 2026-11-23): `-webkit-tap-highlight-color` stays transparent.

## Constraints

- The pages' rules (root AGENTS.md): no network, `createElement` alone, inline scripts by hash. A sheet's ‹ changing
  how it works is a reader-visible change: `PAGES_VERSION` 10 → 11, the corpus regenerated (§4 P2).
- The phone agrees with the computer to the byte: library_assets and viewer/ assets are copied byte for byte; the
  library page's data and its server member are pinned by tests/conformance/vectors/web/library_page.json; the
  corpus is regenerated, never edited.
- caracole serve writes no table of caracole.sqlite and no file but those the root AGENTS.md names; the kept page and
  the key memo are in memory on the computer.
- The device only through `android/scripts/device-test.sh`; a new androidTest class is in device-set.py's `SET` or
  `LEFT_OUT` (tests/test_device_set.py).
- A new Android dependency is declared, pinned and credited where the app's others are (below, D4).

## Approaches considered

| | What | Study's numbers | Verdict |
|---|---|---|---|
| P1a | the key memoized by what it reads | computer 1.6 s → about 0.45 s (estimated, §4) | built (D2) |
| P1b | the built page's data kept between requests | a return with nothing changed: tens of ms of server (estimated) | built (D2) |
| P2 | ‹ goes back in history when the library is behind | the reader's place kept (measured: scrollY 67,764 → 67,764) | built (D3) |
| P3 | the WebView's back/forward cache | Chromium: Back 265 ms against 3,034 ms (4×); WebView: not measured with it on | built behind a spike (D4) |
| P4 | the press acknowledged natively | the waits are 0.15–13 s (§5) | built (D1) |
| P5 | the library's first screen first | of 1.1–1.4 s of client time, first screen after an estimated 0.3–0.6 s | built (D5) |
| P6–P8, P1c | above | | not built |

## Decisions

- **D1. The press is acknowledged at once** (§5, "Recommended design in ten lines", as written, with the calls
  below).
  - Pages, both sides: a link that loads another document is tinted the moment it is pressed (`:active`) and stays
    tinted until the page goes (a class `pressed`, set on its click, taken off on `pageshow` and after 3 s, for a
    link the app answers natively).
    *Changed in fix round 1 of Task P2:* the tint is laid over the link's own background (a `background-image`), at
    `--press`, 16 % of the accent in the light theme and 24 % in the dark (12 % was a floor: on a dark tile it hardly
    showed), so that a pressed tile stands 40 or more apart in RGB from the others in either theme; a filled primary
    button takes its hover's shade (`--accent-hover`) instead, its label readable; the ‹ takes the tiles' radius.
  - App: a 3 dp bar in the accent colour (`@color/accent`) at the top of the page area, an indeterminate sliding
    segment (OpeningScreen's shine), static with animations off, `importantForAccessibility="no"`. It starts at a
    link's `shouldOverrideUrlLoading` that loads a page, at Back when the entry behind is another document, at
    `showLibrary`, `showSheet`, `showPage`, `leaveShare`, and at a main-frame `onPageStarted` it did not see begin (a
    script's history step, a form's POST); it shows 100 ms after its start, fading in over 100 ms; it ends at the
    first of `onPageCommitVisible`, `onPageFinished`, a main-frame error, the renderer gone, or 30 s. Never for
    same-document history (layers, searches, tabs), `/app/` links, downloads or prints.
- **D2. The library page is cheap to serve, on the phone and the computer** (§4 P1a, P1b).
  - First, a measure of where the phone's build goes, on the JVM, the phone as the app assembles it synced with a
    2,000-song computer (big_library's), in a `*Bench` of the gated `bench` task, its numbers in android/README.md's
    Performance notes. The phone's key memo is built only where the key estimate is 40 % of the build or more;
    otherwise the lane stops there and reports what the numbers name.
  - **The key memo.** A sheet's key is kept by what it is a function of: the version's `tonality_name`, the two
    version ids, and sheet.json's file identity (inode, size, modification time in ns), read with no link followed;
    an auto sheet's by its text file's identity. Bounded (8,192 entries), in memory, the same answer as a fresh
    estimate by construction.
  - **The kept page.** The page's data but its `server` member is kept as JSON text, member by member, and the page
    assembled around it per request with the request's `server` member spliced in where it goes (before
    `songbooks`): byte for byte the page built afresh. It is dropped when its fingerprint changes:

    | A write | Its signal |
    |---|---|
    | a command writes the database (a queued job, the nightly run, a terminal's caracole; on the phone, any job) | caracole.sqlite's and its `-wal`'s identity, size and mtime; on the phone also `Database.writeCount` |
    | a request of serve's own queue ends | the queue's change count |
    | a file appears in, leaves or replaces one in a song's folder (render, Syncthing, the inbox) | each song folder's mtime |
    | overrides.toml or songbooks.toml edited | their identity, size and mtime |
    | a songbook's folder written | each `_songbooks/<folder>`'s mtime |
    | an icon fetched | the icons folder's mtime (computer) |
    | a sync brings the computer's pages (phone) | the mirror's manifest digest and its layers' |
    | time passes (the buy list's ages, the Sites tab's days) | the kept page is used for 5 minutes at most |

    A file edited in place inside a folder whose mtime doesn't move is missed for those 5 minutes at most.
  - **Across a process start** (the phone; the app's first page took 11.6 s of server time): the key memo alone is
    written to `stateDir/cache/page/keys.json`, under the app's version, read as the phone starts, written after a
    build that added to it. It is safe because each entry is a pure function of the file identity and version text
    that name it under this app's code, and any update of the app drops the file. The kept page is never persisted:
    its fingerprint holds a count that starts again with the process. The computer persists nothing (caracole serve
    writes no new file; its process is long-lived).
  - **Headers.** The library page alone is sent `Cache-Control: private, no-cache` with a strong `ETag` (its body's
    SHA-256), and answered 304 to a matching `If-None-Match`; every other answer keeps `no-store`. A page served this
    way says its own `server.page` (a token of its fingerprint and the queue's change count), and `/jobs.json?page=1`
    says the current one, so a page the browser shows again from its HTTP cache (a Back after bfcache let it go) can
    tell it is behind.
    (Added in S6's fix round 1.) The token moves with the fingerprint and the queue's change count alone: not as the
    kept page is built again after 300 s, nor as what lies outside the fingerprint changes (`guitar`, `youtube`, the
    badge). `GET /jobs.json?page=1` (the page's script's, its form token in its header) answers `{"active": N, "jobs":
    [...], "page": "<16 hex>"}`, e.g. `{"active":0,"jobs":[],"page":"3f9c1a0b7d2e4c58"}`, and stats every song folder
    each time: a page asks it once as it is shown again, never in a poll.
- **D3. A sheet's ‹ goes back in history when the library is the page behind** (§4 P2), on the sheet, a kept version,
  a harmonica tab with no sheet, a songbook and the Guitar Pro page: when `document.referrer`, without its fragment,
  is the page ‹ names (or `/` for `/index.html`, and the other way round) and `history.length > 1`, a press goes back
  past the page's open layers (`history.go(-(depth + 1))`) instead of following the link; otherwise the link. The
  harmonica tab's ‹ to its sheet stays a link: it carries the reader's choices in its address. `PAGES_VERSION` 11.
- **D4. The WebView's back/forward cache** (§4 P3). First a spike on the emulator, go or no-go: with the setting on,
  is the library page restored (`pageshow` `persisted`) after a sheet, a harmonica tab and the Guitar Pro page, with
  `no-store` and with `private, no-cache`? No-go stops the setting's task there; D2, D3 and D5 stand.
  - On a go: `androidx.webkit:webkit`, declared in android/app/build.gradle.kts's `dependencies` beside core-ktx,
    pinned to one exact version the spike names, its use commented there; credited as the app's other AndroidX
    libraries are (none is listed by a notice: NoticesTest holds yt-dlp's notices alone, ApkScanTest's needles are
    ONNX Runtime's telemetry, and neither changes); the setting set behind `WebViewFeature.isFeatureSupported`.
  - What refreshes on a restored or cache-shown library page (library.js, harmless without bfcache): on `pageshow`
    `persisted`, its jobs and requests asked at once; on a `back_forward` load not restored, `/jobs.json?page=1`
    asked and the page reloaded where its `server.page` is behind; a restored page whose server no longer knows its
    form token (caracole serve restarted meanwhile) reloads once. MainActivity's pending message is said on a
    restore as on a load.
- **D5. The library paints its bar and first screen first** (§4 P5, shape a), as the fallback for a first open, a
  reload or a page bfcache let go: the list's runs exist with their estimates from the first draw, the lines of the
  first screen drawn before the page shows, the rest after it, in a later task; what library.css's gate prevents (an
  empty list, the request form open under the bar, the wrong tab shown) stays prevented. Measured with
  `python -m tests.helpers.big_library measure` before and after.

### Planner's calls (for the controller to rule on)

1. The page's tint is `:active` and a `pressed` class kept until the page goes, not the tap highlight, which stays
   transparent (the owner's ask of 2026-11-23); links alone, not buttons.
2. The bar shows 100 ms after its start (the study's "about 120 ms"), so that a press is answered within 150 ms of
   its release.
3. The bar also starts at an `onPageStarted` it didn't see begin: a script's `history.back()` (D3's ‹) reaches no
   `shouldOverrideUrlLoading`.
4. The bar ends at `onPageFinished` too: a bfcache restore may send no `onPageCommitVisible`.
5. The memo's key is the sheet file's identity, not its bytes' digest, so that a memo hit reads no file; and it lives
   in its own helper on each side (keys.py `_memo`, viewer's `KeyMemo`).
6. The kept page is kept as member texts and spliced, rather than the dict kept and dumped again (5 MB of JSON a
   request), and lives 5 minutes at most.
7. The phone's fingerprint stats every song folder too, though its jobs also write the database: one rule on both
   sides, its cost measured by the bench.
8. The header change is the library page's alone, and is made whatever the spike says (a non-bfcache Back served from
   the WebView's HTTP cache, a 304 over the LAN on the computer); D4's back_forward check is what makes it safe. Should
   the controller rule to keep `no-store` where the spike shows it restores, D2's header task and D4's back_forward
   half drop together.
9. The kept page and the memo are measured on the phone from a `Phone.forgetPages()` hook (in-memory caches dropped,
   the persisted memo kept), not a killed process: device-test.sh clears the app's data after each class.
10. D3 covers the Guitar Pro page's ‹ too (it is one of the three pages the acceptance leaves).
11. The JVM measure syncs the phone from big_library's computer (`e2e_library serve`), whose `build` writes the
    `scenario.json` serving needs.
12. A restored page whose server answers its poll 403 (another form token) reloads once rather than saying the
    server can't answer.
13. D5 stages only a fresh open (`navigate`, no song in the address): a reload or a Back draws the whole list before
    it shows, so the browser puts the reader back at their place.
14. The kept page is used for 5 minutes at most whatever its fingerprint says, for what depends on the time and for
    an edit no fingerprint sees.

## Acceptance

On emulator-5554 (x86_64, WebView 133) with the 2,000-song library (`python -m tests.helpers.big_library build DIR`),
by `TransitionsTest` (android/app/src/androidTest, left out of the device set with its reason), against the study's
baseline (§2). Each is the median of 5 runs.

| | Target |
|---|---|
| A press of a link or Back that loads another page | the bar drawn within 150 ms of the press's release, or of the Back key; for ‹ going back by history, within 150 ms of `onPageStarted` |
| Leaving a sheet, a harmonica tab or the Guitar Pro page by ‹ or Back, the library restored | the library shown in under 0.5 s, at the reader's place (scrollY as it was) |
| The same, the library not restored, nothing changed since it was last served | the library shown (first contentful paint) in under 2.5 s, at the reader's place |
| The app's first page, its caches dropped (`Phone.forgetPages()`), the persisted memo kept | its server time (`responseStart − requestStart`) at most 5,823 ms, half of the study's 11,646 ms |
| The first page after a change of the library | no target: its time reported |

The first-paint target for D5 alone, in Chromium (`big_library measure`, 4× CPU): `fcp_ms` at least 30 % lower and
at least 300 ms lower than before, `drawn_ms` no higher than before plus 5 %; otherwise the task says so and stops.

## Left to the builder

The JSON of the bench's report; the bar's exact segment width and speed (OpeningScreen's shine's); how library.js
fills its runs after the first screen (one task or several); the spike's matrix beyond the six cases named.
