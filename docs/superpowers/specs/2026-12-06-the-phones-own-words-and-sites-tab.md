# The phone's own words, and its own Sites tab

The owner, 2026-12-06, having found the phone had no iReal Pro: "check for similar bugs in other sites on phones".

The check: `.superpowers/sdd/investigations/phone-site-gaps.md` in the main checkout (its numbering of gaps is used
here; its test `NoCataloguesWordsGapTest` is on the branch `investigate/phone-site-gaps`, 54cbad438). Its answer: no
other site is missing as iReal Pro was. What the phone lacks is words of its own, and one screen:

- the phone says the computer's words byte for byte, as the corpus holds it to, and where those name the nightly
  run, `caracole index build`, a `--index` command, overrides.toml, caracole.toml or `caracole review`, a person
  on the phone is sent to something a phone hasn't got, or is told a site has nothing when the phone never asked it
  (a phone with no catalogues: gap 1, proven);
- the Sites tab shows the computer's numbers, or zeros on a phone with no computer, never the phone's own
  catalogues, requests and cooldowns (gap 3).

Two lanes.

## Lane W: what the phone says where the computer's words aren't true on it

**The rule.** The ports stay Python's to the byte: no corpus record changes, every replay stays green. Where the
phone shows a person a sentence that is false or a dead end on a phone, it shows its own in its place, chosen by
what is true of this phone:

- whether it holds a site's catalogue at all (none: nothing was asked, and the words say so and the way on:
  Settings › Download the site catalogues, or a sync with your computer; `ShareRoutes.NO_INDEX` already says it so);
- whether it is paired with a computer (`YouTubeAuto.paired`: a sync within 14 days), whose nightly run then does
  what "tonight" promises; alone, nothing happens by itself and the way on is Fetch;
- that it has no terminal, no overrides.toml to edit, no caracole.toml and no lookup page: its ways are the card's
  own buttons, the search box (a pasted Ultimate Guitar link), Settings, and a sync.

**One place.** The phone's own sentences live in one file, each beside the port's constant it stands in for (the
constant itself, never a retyped copy, so that a change of Python's words is seen), with the fact that chooses it.
A reader of that file sees every place the phone speaks otherwise than the computer. The replays run the ports with
Python's words; the app runs them with the phone's. How (a vocabulary handed to the stages, a last step where the
routes build what the page shows, or both) is the builder's to choose and to say.

**What it covers** (the investigation's table, "Wrong or missing words", row by row):

1. A lookup on a phone with no catalogue of a site: the match stage's "(UG's catalogue is empty: run caracole index
   build once)", and gtptabs.com's, harptabs.com's and gametabs.net's stages' "doesn't list…" for a table that is
   empty. `NoCataloguesWordsGapTest`'s four tests turn into tests of the new words. The Journal's line for such a
   lookup says the catalogues are missing and how to get them, never a miss.
2. The search's marks and hint on an empty or partial catalogue ("Run caracole index build once", "tonight's run
   reads its sitemaps", "caracole harptabs --index reads the rest").
4. "Why isn't it found?" for an artist Ultimate Guitar names by number alone: on the phone, paste a link to their
   page or to one of their tabs into the search box.
5. The words that promise the nightly run ("Added · fetched tonight", "your LaCuerda pick comes tonight", "tried
   again tonight", "tonight's run does the rest", the versions' and the review's lines): paired, that the computer
   does it after a sync; alone, what the person can do (Fetch, Fetch again later, after a cooldown's end).
6. The review prompts ("the lookup page", "caracole review", "settle it in overrides.toml"): the card's Pick.
7. "off in caracole.toml": off in the computer's settings, which the phone took at its last sync
   (`ShareAsk.kt` says it so already).
8. `harptabs --artist` with no catalogue.
9. The card's reason for no Transcribe ("The computer hears them from its own audio of this song"): true to a phone
   alone and to a song whose audio only the phone has.

And iReal Pro's stage, once its lane has merged (its words for a phone with no index of the forum).

Words: short and plain, the app's vocabulary, each no longer than what it replaces where the page is narrow. The
builder lists every pair (the computer's, the phone's, the fact) in the report for the owner to read.

Also: docs/android_port.md's line that the YouTube search route is "not on the phone yet" (it is), and the `GET
/lookup` stub's words (it is out for good: say so).

## Lane S: the Sites tab, the phone's own

Today the phone hands the page the computer's mirrored `sites` data, or none (`MirrorPageData.kt`). After: the tab
is the phone's own, drawn by the same script from the same shape of data (sites.py's document), made from the
phone's own records:

- each site's catalogue as the phone holds it (its rows, how fresh: the newest listing it holds, and where it came
  from: a sync, the catalogues' download), and what the phone's library keeps from the site;
- its status on the phone: fine, cooling down until when, keeps blocking caracole (the same three strikes), off
  (the computer's setting, taken at a sync), from the phone's own health records, never the computer's;
- the requests the phone sent it: where the computer's line says the last run's, the phone's says its lookups'
  (today, the last hour), and "No run yet" is never said of a phone, which has no run;
- iReal Pro's line with the others, once its lanes have merged.

sites.py's rules are Python's: what the phone computes the same way is ported and held by corpus records (the phone's
answer for a world equal to Python's for the same world), and what is the phone's own (lookups in a run's place,
where a catalogue came from) is stated as the phone's, in Lane W's file if they are sentences. If the page's script
needs a member it hasn't (a phone's lookups in a run's place), it gains it for both sides, the computer's data
simply without it.

## Rules for both

- No request to any site is added, and no politeness record changes meaning.
- Corpus records untouched but where Lane S adds its own; tests/test_corpus_coverage.py, tests/test_corpus_witness.py
  and tests/test_corpus_budget.py stay green.
- No JDK or ICU text API in `:core`, `:server`, `:viewer`.
- docs/phone.md says what the phone says and shows of its own; android/AGENTS.md where the words live.

## Not built

- A nightly run on the phone, or anything that makes "tonight" true on a phone alone: the words change, not what
  the phone does by itself.
- The consequence the check names and no document states: a phone alone never looks again at a song by itself
  (its versions after 30 days, a missed song's lyrics). Said to the owner as open.
