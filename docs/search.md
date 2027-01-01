# Search

The search box on the library page finds your songs as you type. Under them, one button (or Enter)
adds the songs the sites have: **More by …** when you searched an artist's name, else **Search the
sites for "…"**. A search none of your songs match goes to the sites straight away. In the sites'
results all your matching songs come first; Escape goes back to your songs, keeping the search,
and the box's **←** ends it.

The sites' results read the copy of each site's catalogue that caracole keeps on your computer
(and on the phone), so they work offline and contact no site, with the two exceptions below.
Offline, Fetch waits for a network.

![The library page after searching "traditional": four songs you have and three you can get](screenshots/library.png)

## What you can type

- Words from the title, the artist, or both. Case and accents don't matter.
- One word of an artist's name ("skynyrd"), or a title's initials ("wywh" for Wish You Were Here).
- Chinese titles by their pinyin ("banma").
- A key ("a minor", "F# major") or a chord progression ("vi IV I V", "andalusian"). These look
  through your own songs only.
- A misspelling gets a "Did you mean…?".

Opened as a file, the page searches only your songs. The sites' catalogues need `caracole serve`
or the Android app.

**Filter** narrows the list by status, by what a song has (chords, Guitar Pro, ukulele,
harmonica, score) and by key. Status **On device** keeps the songs you can open here with no
network: a sheet, a tab, a Guitar Pro file, a harmonica tab or a score. While it is on, typing
searches those songs only and never opens the sites' results by itself; **Search the sites for…**,
**More by…** or Enter still does, and sets Status back to All. **Sort** orders it by artist, by title or by date added. Both are
icons beside the box; hover one for its name. While the list hides some songs, the box says how
many show at its right (`1 / 140`). The address bar keeps your search and filters, so you can
bookmark them.

## Results

Your songs come first, grouped by artist. A song that several sites have is one line. Tap its
name to see what each site has, or press the download button to fetch it now. Nothing is sent to
a site until you press that button.

A song you already have opens its card: its files, where each came from, and its progressions.

![A song's card beside the list](screenshots/card.png)

If nothing matches, the query turns into a line with **Request**, which asks for the song by name.

The page's other tabs: **Songbooks**, **Sites** (what each site has and how it is doing),
**Journal** (what you asked for and how it went) and **Sync**.

## Paste a link

On a wide screen the empty box says so: "Search, or paste a link". Paste a YouTube link to make a sheet from that
video, or an Ultimate Guitar link to keep that exact version. caracole reads that one page once and shows what it found before you confirm.

## When a search does contact a site

- **LaCuerda** is asked for the artists and songs that caracole's copy of it doesn't have yet. The
  page does it by itself, with nothing to press: each search once in 30 days, within the 60 requests
  an hour that all your lookups share.
- **YouTube** is asked for its first three videos for a song, if you have
  [chords from audio](autochords.md) installed: at most 20 searches an hour.

The marks under the box show how many songs each site found, and whether a site is still being
read or has blocked caracole.

## From a terminal

`caracole search QUERY` does the same and sends no request. `--add N` adds hit N to your list.
See [caracole search](usage.md#caracole-search) for the other options, and
[Library/index.html](usage.md#libraryindexhtml) for everything on the page.
