# Where "14 wanted" lives: design

2026-12-10. The owner's picks on the canvas "caracole: where "14 wanted" lives": B on the phone and on a laptop, and
the count on the Journal's first line too, without "tonight's run looks for them"; then, approving the design, reviews
on that line as well.

## Why

The library page's count of wanted songs (`#summary`, a pill "14 wanted", "3 ignored") takes a row of its own on a
phone, on every tab, and on a laptop sits after Sync looking like a button that does nothing. The owner rarely needs
it: it should cost no room at the top, and do something when pressed.

## What changes

- **The pill leaves the header**, on both screens and every tab: `#summary` and its grid area go. The phone gets the
  row back.
- **A line at the list's foot**, above "Updated by caracole …", on the Library tab:
  "**145** songs · 14 wanted · 11 need review · 3 ignored".
  - "14 wanted" and "11 need review" are links: each sets the Filter's Status to Wanted or Review, as choosing it in
    the Filter panel does (the chip above the list, the address), and brings the top of the list into view.
  - A count of zero is left out; "3 ignored" is plain text (no filter shows them); a library with no song has no
    line.
  - The numbers are the Filter panel's own, and follow what changes on the page (a song added, removed, found).
- **The Journal's first line**, above Export for debugging: "14 wanted · 11 need review", the foot's two links: each
  opens the Library tab with that Status. A count of zero is left out; no line when both are zero.
- The Filter panel keeps its Status row as it is.

## Goals, and what stays out

- Nothing at the top of the page for the count; the count one press from the list it names.
- Out: the "Wanted" and "Needs review" tags on a song's own line (they still drop under the song on a phone); the
  Filter panel; what a wanted song is.

## Approaches considered

- A, Filter alone: cheapest, but the number is seen only by opening the panel.
- **B, the list's foot (picked)**, with the Journal's line beside it (the owner's addition): seen without opening
  anything, where nobody trips over it.
- C, the Journal alone: the count would live on a tab about requests, away from the list.
- D, the laptop's empty card pane: gone as soon as a song is open, and no place on the phone.

## How it is built

- library_assets alone (body.html, library.js `summarize`, requests.js, the stylesheets), which the phone's app
  serves byte for byte: one change, both sides. Elements by `createElement` and `textContent`; real links (`<a>`),
  44 px tall to a finger.
- The corpus regenerated in the same commit; `:server:test` passes. `PAGES_VERSION` stays: the library page is no
  sheet page.
- Tests first: the browser tests that read `#summary .stat` (test_library_page.py, test_web_page.py) read the foot
  line instead; new ones for each link's filter, the zero cases, the Journal's line and a count that follows a change.
- library_assets/AGENTS.md and docs/usage.md in step.

## Calls made here, for the owner to correct

1. "3 ignored" stays, as plain text in the foot line.
2. The Journal's line names reviews too (the owner's word, 2026-12-10: "add reviews too"); with two counts, each
   count is its own link, as at the foot, in place of "Show them".
3. A link at the foot scrolls back to the top of the list it filtered.
