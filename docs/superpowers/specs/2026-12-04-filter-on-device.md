# Filter: On device

The owner, 2026-12-04, on 1.0.0: "On the "filter" menu, on the "status". Also allow for "On device". To essentially
filter only for things that are downloaded". It answers a note of theirs from earlier (improvements.md, item 2): "if
I tap / search for "Jorge Rivera-Herrans" because I want to check at what songs I have from him, then I get just a
few of my downloaded songs and then mostly searches under his name, which is not ideal if I just want to search for
songs in my library."

## Today

The Filter panel's Status is one of All, Found, Wanted, Review (body.html `data-show`, library.js `SHOWS`). Found is
a song's status (caracole found its sheet); it says nothing of this device, and typing in the search box goes to the
sites' results whatever Status is.

## The option

- A fifth choice in Status, **On device**, after Found, with its count as the others have.
- A song is on device when it holds at least one thing this device can open now with no network: a sheet (a human
  one or auto chords), a tab, a Guitar Pro file, a harmonica tab, a score. What the card's tiles open is the
  measure: a song whose tiles would open nothing here is not on device. On the phone that means a file the phone
  holds (its own, or the copy of the computer's pages it keeps) and would serve now; where the page's data cannot
  tell that today, the side that knows says it in the song's data, the same on both sides (the corpus). An ignored
  or removed song is not on device.
- **While it is on, a search stays in your library**: typing narrows the songs on device and never opens the sites'
  results by itself. The way to the sites that the list's end already offers ("Search the sites for …", "More by …
  on the sites") stays; taking it sets Status back to All, since the sites' songs are not on the device, and the
  live region says so.
- It is kept as the other Status choices are (the address, a reload, the count on the Filter button, "Show all").
- Found stays what it is.

## Constraints

- One page script for the computer's page, the offline file and the phone's page: the phone agrees with the
  computer to the byte (the corpus regenerated; the Kotlin side follows any data added).
- The pages' rules (no innerHTML, CSP hashes, nothing from the network), 44 px targets, the panel's five choices
  fitting a 360 px phone on one line or wrapping cleanly.
