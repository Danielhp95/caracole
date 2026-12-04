import os
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from caracole.db import kv_get_json, kv_set, kv_set_json
from caracole.health import record_block
from caracole.library import keep_file
from caracole.normalize import slug_key
from caracole.overrides import LaCuerdaPick, Overrides, load_overrides
from caracole.songs import get_song, list_songs, update_song
from caracole.todo import build_todo, md, search_links, songs_to_buy, write_todo
from caracole.versions import set_coverage, upsert_version

from conftest import add_song

IN_UTC = True  # conftest._in_utc: a time said as a person reads it (stamps.said), in the corpus's zone

NOW = datetime(2026, 10, 18, 3, 41, tzinfo=UTC)


def index(conn, rows):
    conn.executemany(
        "INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen) VALUES (?, ?, ?, ?, '1', 'x')",
        rows,
    )


def version(conn, song, tab_id, *, slot="sheet", kind="chords", rating=4.6, votes=35, ver=2):
    return upsert_version(conn, provider="ug", tab_id=str(tab_id), song_id=song.id, slot=slot, kind=kind,
                          rating=rating, votes=votes, version=ver, label=None,
                          url=f"https://tabs.ultimate-guitar.com/tab/{tab_id}", raw={}, now="x")


def todo(conn, cfg, overrides=None):
    return build_todo(conn, cfg, overrides or Overrides(), NOW)


def test_summary_counts(conn, cfg):
    add_song(conn, "A", "One")
    s2 = add_song(conn, "B", "Two")
    s3 = add_song(conn, "C", "Three")
    update_song(conn, s2.id, status="found")
    update_song(conn, s3.id, status="ignored")
    text = todo(conn, cfg)
    assert text.startswith("# caracole to-do")
    assert "3 songs: 1 found, 1 wanted, 1 ignored" in text
    assert "2026-10-18 03:41 UTC" in text


def test_review_item_has_links_and_paste_line(conn, cfg):
    index(conn, [(1081460, "soda-stereo", "persiana-americana", "chords"),
                 (1081462, "soda-stereo", "persiana-americana", "tabs")])
    s = add_song(conn, "Soda", "Persiana Americana - Remasterizado 2007")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "soda-stereo", "song_key": "persiana-americana", "score": 82.0, "step": "fuzzy_artist"},
    ])
    text = todo(conn, cfg)
    assert "## Review (1)" in text
    assert "Soda - Persiana Americana" in text
    assert "82" in text
    assert "https://tabs.ultimate-guitar.com/tab/1081460" in text
    assert "https://tabs.ultimate-guitar.com/tab/1081462" in text
    assert '"Soda - Persiana Americana" = "soda-stereo/persiana-americana"  # under [match]' in text
    assert '"Soda" = "soda-stereo"  # under [alias]' in text


def test_a_reviews_heading_is_set_off_from_its_first_candidate(conn, cfg):
    index(conn, [(1, "radiohead", "creep", "chords")])
    s = add_song(conn, "Radio Head", "Crep")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "radiohead", "song_key": "creep", "score": 89.0, "step": "fuzzy_title"}])
    text = todo(conn, cfg)
    assert "probably covers" not in text
    assert "\n### Radio Head - Crep\n\n- 89 · `radiohead/creep` (fuzzy_title)" in text
    covers_only(conn, "Maná", "Rayando el Sol", "ana-gabriel")  # with a note: one blank line each side
    assert re.search(r"\n### Maná - Rayando el Sol\n\nOnly other artists' [^\n]*\n\n- 100 · ", todo(conn, cfg))


def test_review_links_use_the_slugged_url(conn, cfg):
    conn.execute(
        "INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
        "VALUES (1081462, 'soda-stereo', 'persiana-americana', 'tabs', '1', 'x', "
        "'soda-stereo/persiana-americana-tabs-1081462')"
    )
    s = add_song(conn, "Soda", "Persiana Americana")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "soda-stereo", "song_key": "persiana-americana", "score": 82.0, "step": "fuzzy_artist"},
    ])
    assert "https://tabs.ultimate-guitar.com/tab/soda-stereo/persiana-americana-tabs-1081462" in todo(conn, cfg)


def test_title_only_candidate_gets_no_alias_line(conn, cfg):
    index(conn, [(5, "jeff-buckley", "hallelujah", "chords")])
    s = add_song(conn, "Someone", "Hallelujah")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "jeff-buckley", "song_key": "hallelujah", "score": 100.0, "step": "title_only"},
    ])
    text = todo(conn, cfg)
    assert '"Someone - Hallelujah" = "jeff-buckley/hallelujah"  # under [match]' in text
    assert "# under [alias]" not in text


EPIC_TAB = (4742072, "misc-musicals", "epic-the-musical-not-sorry-for-loving-you", "chords")


def epic_review(conn, *more):
    """The matcher's review of "epic - I'm not sorry for loving you": a catch-all artist's song first."""
    index(conn, [EPIC_TAB, (11, "bill-fox", "im-not-over-loving-you", "chords")])
    s = add_song(conn, "epic", "I'm not sorry for loving you")
    update_song(conn, s.id, review=True, match_decision="review", match_step="catch_all", match_score=94.1,
                match_artist_key="misc-musicals", match_song_key=EPIC_TAB[2], match_candidates=[
                    {"artist_key": "misc-musicals", "song_key": EPIC_TAB[2], "score": 94.1, "step": "catch_all"},
                    {"artist_key": "bill-fox", "song_key": "im-not-over-loving-you", "score": 81.6,
                     "step": "title_only"}, *more])
    return s


def test_a_catch_all_candidate_gets_no_alias_line(conn, cfg):
    epic_review(conn)
    text = todo(conn, cfg)
    item = review_item(text, "epic - I'm not sorry for loving you")
    assert "- 94 · `misc-musicals/epic-the-musical-not-sorry-for-loving-you` (catch_all)" in item
    assert ('"epic - I\'m not sorry for loving you" = "misc-musicals/epic-the-musical-not-sorry-for-loving-you"'
            "  # under [match]") in item
    assert "# under [alias]" not in item


def test_a_review_of_names_not_quite_ugs_says_what_they_are(conn, cfg):
    epic_review(conn)
    text = todo(conn, cfg)
    item = review_item(text, "epic - I'm not sorry for loving you")
    assert item.lstrip().startswith("Only songs UG files under a catch-all artist")
    assert "and other artists' songs with this title (probably covers)" in item
    # The catch-all candidate is likelier the song than a page of epic's on UG: no artist to find yet.
    assert "## Artists to find" not in text
    assert ("If none is the song you want, dismiss them all (below): UG may list epic only by bare ids, "
            "and the to-do page then lists them under Artists to find.") in item
    intro = review_intro(text)
    assert "`catch_all`" in intro and "never accepted" in intro
    assert "`typo_artist`" not in intro and "`word_title`" not in intro  # no candidate came from those


def test_an_artists_other_songs_still_ask_for_its_page(conn, cfg):
    epic_review(conn)
    s = add_song(conn, "epic", "Some Song Nobody Charted")
    update_song(conn, s.id, match_decision="not_found")
    section = todo(conn, cfg).split("## Artists to find on Ultimate Guitar (1)", 1)[1]
    assert "**epic** (1 song)" in section


def test_a_misspelt_artists_review_asks_for_no_artist_page(conn, cfg):
    # "Coldplya" is a misspelling, not an artist UG lists by bare ids.
    index(conn, [(1, "coldplay", "yellow", "chords")])
    s = add_song(conn, "Coldplya", "Yellow")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "coldplay", "song_key": "yellow", "score": 100.0, "step": "typo_artist"},
        {"artist_key": "cover-band", "song_key": "yellow", "score": 100.0, "step": "title_only"}])
    text = todo(conn, cfg)
    assert "## Artists to find" not in text
    assert ("If none is the song you want and Coldplya is spelt right, dismiss them all (below): UG may list "
            "Coldplya only by bare ids") in review_item(text, "Coldplya - Yellow")


def test_a_performers_catch_all_candidate_is_called_one(conn, cfg):
    # misc-originals files "performer-title": no show's name there.
    index(conn, [(1, "misc-originals", "ray-porter-red-sarah", "chords")])
    s = add_song(conn, "Ray Porter", "Red Sarah")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "misc-originals", "song_key": "ray-porter-red-sarah", "score": 100.0, "step": "catch_all"}])
    text = todo(conn, cfg)
    item = review_item(text, "Ray Porter - Red Sarah")
    assert item.lstrip().startswith(
        "Only songs UG files under `misc-originals` with the performer's name at the start of the title")
    assert "show's name" not in item
    assert "`misc-originals`" in review_intro(text)


def review_intro(text):
    return text.split("\n## Review (", 1)[1].split("\n### ", 1)[0]


def test_the_review_intro_explains_no_step_none_of_its_candidates_came_from(conn, cfg):
    index(conn, [(1, "radiohead", "creep", "chords")])
    s = add_song(conn, "Radio Head", "Crep")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "radiohead", "song_key": "creep", "score": 89.0, "step": "fuzzy_title"}])
    intro = review_intro(todo(conn, cfg))
    assert "never accepted" not in intro and "catch_all" not in intro


def test_a_review_with_a_near_name_among_its_own_artists_titles_gets_no_note(conn, cfg):
    # A fuzzy title of the artist's own is a candidate the index is fairly sure of: no note, no artist page.
    index(conn, [(1, "los-lobos", "cancion-del-mariachi-morena-de-mi-corazon", "chords"),
                 (2, "los-lobos", "cancion-del-mariachy", "chords")])
    s = add_song(conn, "Los Lobos", "Canción del Mariachi")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "los-lobos", "song_key": "cancion-del-mariachy", "score": 97.6, "step": "fuzzy_title"},
        {"artist_key": "los-lobos", "song_key": "cancion-del-mariachi-morena-de-mi-corazon", "score": 83.3,
         "step": "word_title"}])
    text = todo(conn, cfg)
    item = review_item(text, "Los Lobos - Canción del Mariachi")
    assert item.lstrip().startswith("- 98 · `los-lobos/cancion-del-mariachy` (fuzzy_title)")
    assert "`word_title`" in review_intro(text)


def test_a_misspelt_artists_candidate_gets_its_alias_line(conn, cfg):
    index(conn, [(1, "coldplay", "yellow", "chords")])
    s = add_song(conn, "Coldplya", "Yellow")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "coldplay", "song_key": "yellow", "score": 100.0, "step": "typo_artist"}])
    item = review_item(todo(conn, cfg), "Coldplya - Yellow")
    assert '"Coldplya" = "coldplay"  # under [alias]' in item
    assert item.lstrip().startswith("Only songs of artists whose names are a letter or two off this one's")


def covers_only(conn, artist, title, *covers):
    """A song reviewed on its title alone: its only candidates are other artists' songs (covers)."""
    s = add_song(conn, artist, title)
    song_key = slug_key(title)
    index(conn, [(500 + i, a, song_key, "chords") for i, a in enumerate(covers)])
    update_song(conn, s.id, review=True, match_decision="review", match_step="title_only", match_score=100.0,
                match_artist_key=covers[0], match_song_key=song_key, match_candidates=[
                    {"artist_key": a, "song_key": song_key, "score": 100.0, "step": "title_only"} for a in covers])
    return s


def review_item(text, display):
    return text.split(f"### {display}\n", 1)[1].split("\n### ", 1)[0].split("\n## ", 1)[0]


def test_title_only_review_of_an_artist_ug_lists_by_bare_ids_asks_for_its_artist_page(conn, cfg):
    # UG lists Maná only by bare ids: the index has covers of the title, and nothing of Maná's.
    from caracole.ug.fetch import songs_to_fetch

    s = covers_only(conn, "Maná", "Rayando el Sol", "ana-gabriel", "pablo-alboran")
    text = todo(conn, cfg)
    assert "## Artists to find on Ultimate Guitar (1)" in text
    assert "**Maná** (1 song)" in text
    item = review_item(text, "Maná - Rayando el Sol")
    assert "other artists' songs with this title (probably covers)" in item
    assert "[artist_url]" in item and "Artists to find" in item
    # Once the page is pasted, the next fetch looks for the song there.
    o = Overrides(artist_url={"mana": "https://www.ultimate-guitar.com/artist/mana_1234"})
    assert [x.id for x in songs_to_fetch(conn, o, NOW)] == [s.id]
    text = todo(conn, cfg, o)
    assert "## Artists to find" not in text
    assert "caracole looks for it on Maná's UG page in the next run" in review_item(text, "Maná - Rayando el Sol")


def test_title_only_review_of_an_indexed_artist_says_its_page_is_checked_first(conn, cfg):
    index(conn, [(1, "soda-stereo", "persiana-americana", "chords")])
    s = covers_only(conn, "Soda Stereo", "De Música Ligera", "os-paralamas-do-sucesso", "ana-mena", "pereza")
    text = todo(conn, cfg)
    assert "## Artists to find" not in text
    item = review_item(text, "Soda Stereo - De Música Ligera")
    assert "other artists' songs with this title (probably covers)" in item
    assert "caracole looks for it on Soda Stereo's UG page in the next run" in item
    # The page was read and doesn't list it: say so, and that it is read again.
    kv_set(conn, f"ug:artist_page_checked:{s.id}", "2026-10-18T03:35:00Z")
    item = review_item(todo(conn, cfg), "Soda Stereo - De Música Ligera")
    assert "caracole didn't find it on Soda Stereo's UG page either" in item and "after 30 days" in item
    assert "if none is, dismiss them all (below)" in item and "leave it" not in item


def test_title_only_review_of_a_song_with_a_sheet_says_nothing_is_lost_by_leaving_it(conn, cfg):
    # The live smoke: De Música Ligera had a 100% LaCuerda sheet and still offered three covers to pick.
    index(conn, [(1, "soda-stereo", "persiana-americana", "chords")])
    s = covers_only(conn, "Soda Stereo", "De Música Ligera", "os-paralamas-do-sucesso", "pereza")
    update_song(conn, s.id, status="found")
    item = review_item(todo(conn, cfg), "Soda Stereo - De Música Ligera")
    assert "probably covers" in item and "has a sheet already" in item


def test_a_review_with_a_candidate_by_the_songs_own_artist_gets_no_covers_note(conn, cfg):
    index(conn, [(1, "radiohead", "creep", "chords")])
    s = add_song(conn, "Radio Head", "Crep")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "radiohead", "song_key": "creep", "score": 89.0, "step": "fuzzy_title"},
        {"artist_key": "stone-temple-pilots", "song_key": "creep", "score": 80.0, "step": "title_only"},
    ])
    assert "probably covers" not in todo(conn, cfg)


def test_partial_sheet_listed_with_percent(conn, cfg):
    s = add_song(conn)
    v = version(conn, s, 85053)
    set_coverage(conn, v, 0.45)
    keep_file(conn, cfg.library_dir, song=s, version_id=v, name="sheet.txt", data=b"x", rank=1)
    text = todo(conn, cfg)
    assert "## Partial sheets (1)" in text
    assert "Soda Stereo - De Música Ligera" in text and "45%" in text
    assert "https://tabs.ultimate-guitar.com/tab/85053" in text


def first_section(text):
    return text.split("\n## ", 1)[1].split("\n## ", 1)[0]


def test_setup_problems_say_the_index_isnt_built_before_anything_else(conn, cfg):
    s = add_song(conn, "Radiohead", "Creep")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "radiohead", "song_key": "creep", "score": 89.0, "step": "fuzzy_title"}])
    setup = first_section(todo(conn, cfg))
    assert setup.startswith("Setup problems")
    assert "The Ultimate Guitar catalogue isn't built" in setup
    assert "`caracole index build`" in setup and "`sudo caracole-admin index build`" in setup


def test_setup_problems_count_the_wanted_lines_caracole_couldnt_read(conn, cfg):
    from caracole.ug.index import mark_built

    index(conn, [(1, "radiohead", "creep", "chords")])
    mark_built(conn, NOW)
    assert "## Setup problems" not in todo(conn, cfg)
    kv_set_json(conn, "source:wanted", {"at": "2026-10-18T03:30:00Z", "lines": 12, "new": 0,
                                        "errors": [[3, "expected \"Artist - Title\""], [7, "bad duration"]]})
    setup = first_section(todo(conn, cfg))
    assert setup.startswith("Setup problems")
    assert "wanted.txt has 2 lines caracole couldn't read" in setup and "Sources" in setup


def test_a_wanted_file_caracole_cant_read_says_so_rather_than_count_a_bad_line(conn, cfg):
    # The sync stores an error about the whole file, such as a link refused unread, as line 0.
    from caracole.sources import sync_sources
    from caracole.ug.index import mark_built

    index(conn, [(1, "radiohead", "creep", "chords")])
    mark_built(conn, NOW)
    private = cfg.state_dir / "private.json"
    private.parent.mkdir(parents=True, exist_ok=True)
    private.write_text("{}", encoding="utf-8")
    cfg.wanted_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.wanted_file.symlink_to(private)
    sync_sources(conn, cfg, NOW)
    text = todo(conn, cfg)
    why = (f"wanted.txt: not read: {cfg.wanted_file} is a symbolic link, which caracole doesn't follow; put the "
           "file itself there")
    setup = first_section(text)
    assert setup.startswith("Setup problems (1)")
    assert ("- **wanted.txt can't be read**, so caracole doesn't see the songs you add to it (those it read "
            f"before are still looked for): `{why}`.") in setup
    assert "couldn't read" not in setup and "line" not in setup
    sources = section_of(text, "Sources")
    assert f"- wanted.txt: error at 2026-10-18T03:41:00Z: {md(why)}" in sources
    assert "line 0" not in sources and "0 songs" not in sources


def test_partial_sheets_say_how_to_choose_another_version(conn, cfg):
    s = add_song(conn)
    v = version(conn, s, 85053)
    set_coverage(conn, v, 0.45)
    keep_file(conn, cfg.library_dir, song=s, version_id=v, name="sheet.txt", data=b"x", rank=1)
    section = section_of(todo(conn, cfg), "Partial sheets")
    assert "pin its page under `[pin]`" in section
    assert '`"Artist - Title" = ["https://tabs.ultimate-guitar.com/tab/…"]`' in section


def test_buy_list_links(conn, cfg):
    s = add_song(conn, "宋冬野", "斑马，斑马", album="安和桥北", duration_ms=253000)
    update_song(conn, s.id, match_decision="not_found")
    text = todo(conn, cfg)
    assert "## Buy list (1)" in text
    assert "宋冬野 - 斑马，斑马" in text
    links = search_links("宋冬野", "斑马，斑马")
    for name in ("bandcamp", "qobuz", "itunes", "chordify", "songsterr", "youtube"):
        assert links[name] in text
    assert quote("宋冬野 斑马，斑马 吉他教学") in links["youtube"]
    assert "guitar+lesson" in search_links("Radiohead", "Creep")["youtube"] or "guitar%20lesson" in search_links("Radiohead", "Creep")["youtube"]


def test_buy_list_excludes_found_and_songs_with_audio(conn, cfg):
    s1 = add_song(conn, "A", "Has Audio")
    update_song(conn, s1.id, audio_path="/music/a.flac", match_decision="not_found")
    s2 = add_song(conn, "B", "Found")
    update_song(conn, s2.id, status="found", match_decision="accept")
    assert "## Buy list" not in todo(conn, cfg)


def test_buy_list_waits_while_the_index_is_incomplete(conn, cfg):
    # A build stopped part-way: UG may have sheets for a song marked not found against it.
    from caracole.ug.index import mark_built

    index(conn, [(1001, "oasis", "wonderwall", "chords")])
    s = add_song(conn, "Radiohead", "Creep")
    update_song(conn, s.id, match_decision="not_found")
    text = todo(conn, cfg)
    assert "## Buy list" not in text
    assert "The Ultimate Guitar catalogue is incomplete" in text.split("\n## Review", 1)[0]
    mark_built(conn, NOW)
    text = todo(conn, cfg)
    assert "## Buy list (1)" in text and "index is incomplete" not in text


def test_buy_list_waits_for_a_due_artist_page_check(conn, cfg):
    # You just pasted the artist page: the next fetch looks for the song there before anything is bought.
    s = add_song(conn, "宋冬野", "斑马斑马")
    update_song(conn, s.id, match_decision="not_found")
    o = Overrides(artist_url={"宋冬野": "https://www.ultimate-guitar.com/artist/song_dongye_1234567"})
    text = todo(conn, cfg, o)
    assert "## Buy list" not in text
    assert "1 song waiting for the nightly fetch" in text
    # Once the page has been read for the song (and didn't list it), buying is the next step.
    kv_set(conn, f"ug:artist_page_checked:{s.id}", "2026-10-18T03:35:00Z")
    assert "## Buy list (1)" in todo(conn, cfg, o)


def test_buy_list_waits_for_lacuerda_to_be_asked(conn, cfg):
    s = add_song(conn, "Joaquín Sabina", "Y Nos Dieron las Diez")
    update_song(conn, s.id, match_decision="not_found")
    text = todo(conn, cfg)
    assert "## Buy list" not in text and "1 song waiting for the nightly fetch" in text
    update_song(conn, s.id, lacuerda_checked_at="2026-10-18T03:36:00Z")  # LaCuerda had none
    text = todo(conn, cfg)
    assert "## Buy list (1)" in text and "No human sheet found yet" in text
    assert "No human sheet exists" not in text


def test_buy_list_waits_for_the_sheet_you_picked_on_lacuerda(conn, cfg):
    # Your pick on LaCuerda is asked for whatever the song's language: until LaCuerda answers, nothing is bought.
    s = add_song(conn, "Radiohead", "Creep")
    update_song(conn, s.id, match_decision="not_found")
    assert "## Buy list (1)" in todo(conn, cfg)  # no pick, and not a song for LaCuerda: nothing to wait for
    picked = Overrides(lacuerda={"radiohead/creep": LaCuerdaPick("radiohead", "creep")})
    text = todo(conn, cfg, picked)
    assert "## Buy list" not in text and "1 song waiting for the nightly fetch" in text
    update_song(conn, s.id, lacuerda_checked_at="2026-10-18T03:36:00Z")  # LaCuerda had no such sheet
    assert "## Buy list (1)" in todo(conn, cfg, picked)


def test_buy_list_waits_for_pending_fetches(conn, cfg):
    s = add_song(conn, "Radiohead", "Creep")
    update_song(conn, s.id, match_decision="accept")
    text = todo(conn, cfg)
    assert "## Buy list" not in text
    assert "1 song waiting for the nightly fetch" in text


def test_one_songs_buy_verdict_is_the_one_the_whole_library_gives_it(conn):
    # A card of caracole serve's asks songs_to_buy about its one song: the answer is the to-do page's.
    o = Overrides(artist_url={"宋冬野": "https://www.ultimate-guitar.com/artist/song_dongye_1234567"})
    fetched = add_song(conn, "Radiohead", "Creep")  # fetched, nothing more to do: for buying
    update_song(conn, fetched.id, match_decision="accept", ug_checked_at="2026-10-18T03:35:00Z", ug_dirty=False)
    dirty = add_song(conn, "Blur", "Song 2")  # fetched, and new tabs since: waiting
    update_song(conn, dirty.id, match_decision="accept", ug_checked_at="2026-10-18T03:35:00Z", ug_dirty=True)
    unfetched = add_song(conn, "Oasis", "Wonderwall")  # accepted, never fetched: waiting
    update_song(conn, unfetched.id, match_decision="accept")
    page_due = add_song(conn, "宋冬野", "斑马斑马")  # its artist page pasted and not read for it yet: waiting
    update_song(conn, page_due.id, match_decision="not_found")
    missing = add_song(conn, "Pulp", "Common People")  # UG has none: for buying
    update_song(conn, missing.id, match_decision="not_found")
    spanish = add_song(conn, "Joaquín Sabina", "Y Nos Dieron las Diez")  # LaCuerda still to be asked: waiting
    update_song(conn, spanish.id, match_decision="not_found")
    review = add_song(conn, "Soda", "Persiana Americana")  # neither
    update_song(conn, review.id, review=True, match_decision="review")
    found = add_song(conn, "Pixies", "Where Is My Mind")  # neither
    update_song(conn, found.id, status="found", match_decision="accept")
    for_buying, waits = {fetched.id, missing.id}, {dirty.id, unfetched.id, page_due.id, spanish.id}
    songs = list_songs(conn)
    buy, waiting = songs_to_buy(conn, songs, o, NOW)
    assert {s.id for s in buy} == for_buying and waiting == len(waits)
    for s in songs:
        buy, waiting = songs_to_buy(conn, [s], o, NOW)
        assert ([b.id for b in buy], waiting) == ([s.id] if s.id in for_buying else [], int(s.id in waits)), s.display


def test_one_songs_buy_verdict_lists_no_other_song(conn, monkeypatch):
    # Nor does it list (or re-key) the whole library to give it, in caracole serve's process.
    import caracole.songs

    s = add_song(conn, "Radiohead", "Creep")
    update_song(conn, s.id, match_decision="accept", ug_checked_at="2026-10-18T03:35:00Z", ug_dirty=False)
    song = get_song(conn, s.id)

    def listed(conn):
        raise AssertionError("the whole library was listed")

    monkeypatch.setattr(caracole.songs, "ensure_current_keys", listed)
    buy, waiting = songs_to_buy(conn, [song], Overrides(), NOW)
    assert [b.id for b in buy] == [song.id] and waiting == 0


def test_guitar_parts_not_found(conn, cfg):
    s = add_song(conn, "Radiohead", "Creep")
    update_song(conn, s.id, match_decision="accept", ug_checked_at="2026-10-18T03:35:00Z")
    text = todo(conn, cfg)
    assert "## Guitar parts not found (1)" in text
    assert search_links("Radiohead", "Creep")["songsterr"] in text


def gtptabs_file(conn, cfg, song, tab_id, name, *, at="2026-10-17T03:30:00Z", page="tabs/2/blur/song-2.html"):
    """A file the gtptabs step downloaded for the song, on ``at``."""
    vid = upsert_version(conn, provider="gtptabs", tab_id=str(tab_id), song_id=song.id, slot="guitar",
                         kind="power" if name.endswith(".ptb") else "guitar-pro", rating=4, votes=0, version=1,
                         label=None, url=f"https://gtptabs.com/{page}",
                         raw={"download": f"https://gtptabs.com/tabs/download/{tab_id}.html"}, now=at)
    keep_file(conn, cfg.library_dir, song=song, version_id=vid, name=name, data=b"gp" + name.encode(), rank=1)
    return vid


def test_a_song_with_a_file_from_gtptabs_has_its_guitar_part(conn, cfg):
    s = add_song(conn, "Radiohead", "Creep")
    update_song(conn, s.id, match_decision="accept", ug_checked_at="2026-10-18T03:35:00Z")
    gtptabs_file(conn, cfg, s, 77, "guitar-1.gp5", page="tabs/18/radiohead/creep.html")
    assert "## Guitar parts not found" not in todo(conn, cfg)


def test_files_downloaded_from_gtptabs_this_week_are_listed_with_their_page(conn, cfg):
    s = add_song(conn, "Blur", "Song 2")
    gtptabs_file(conn, cfg, s, 12, "guitar-1.gpx")
    section = section_of(todo(conn, cfg), "New Guitar Pro files from gtptabs.com")
    assert section.startswith(" (1)\n")
    assert ("- **Blur - Song 2**: [guitar-1.gpx](Blur/Song%202/guitar-1.gpx) · "
            "[its page](https://gtptabs.com/tabs/2/blur/song-2.html)") in section
    week_later = build_todo(conn, cfg, Overrides(), datetime(2026, 10, 25, 3, 41, tzinfo=UTC))
    assert "New Guitar Pro files from gtptabs.com" not in week_later


def test_a_new_file_from_gtptabs_says_how_to_file_another_version_yourself(conn, cfg):
    s = add_song(conn, "Blur", "Song 2")
    gtptabs_file(conn, cfg, s, 12, "guitar-1.gpx")
    text = todo(conn, cfg)
    intro = section_of(text, "New Guitar Pro files from gtptabs.com")
    assert "drop the one you want into `_inbox/`, named as the song is, `Artist - Title.gp5`" in intro
    assert "Ultimate Guitar" not in intro


def test_provider_health_has_gtptabs_and_says_when_it_is_off(conn, cfg):
    import dataclasses

    from caracole.config import ProviderPolicy

    assert "| gtptabs | OK | never |  |  |" in todo(conn, cfg)
    off = dataclasses.replace(cfg, providers={**cfg.providers, "gtptabs": ProviderPolicy(20, (2.5, 5.0), False)})
    assert "| gtptabs | off ([providers.gtptabs] enabled = false) | never |  |  |" in todo(conn, off)


def test_provider_health_lists_none_of_the_services_only_the_phone_asks(conn, cfg):
    from caracole.config import SHARE_PROVIDERS

    health = todo(conn, cfg).split("## Provider health", 1)[1]
    assert "| ug | OK |" in health
    assert not any(f"| {name} |" in health for name in SHARE_PROVIDERS)


def test_inbox_unmatched_files_listed(conn, cfg):
    inbox = cfg.library_dir / "_inbox"
    inbox.mkdir(parents=True)
    (inbox / "mystery.gp5").write_bytes(b"x")
    (inbox / ".hidden").write_bytes(b"x")
    text = todo(conn, cfg)
    assert "## Inbox: files caracole couldn't place (1)" in text
    assert "mystery.gp5" in text and ".hidden" not in text


def test_inbox_advice_is_a_name_the_inbox_files_not_a_move_by_hand(conn, cfg):
    # A file moved into a song's folder by hand gets no record: index.html never lists it, and gtptabs.com
    # still downloads a Guitar Pro file for its song.
    inbox = cfg.library_dir / "_inbox"
    inbox.mkdir(parents=True)
    (inbox / "Radiohead - Creep live bootleg.gp5").write_bytes(b"x")
    (inbox / "notes.pdf").write_bytes(b"x")
    (inbox / "notes.txt").write_bytes(b"x")
    section = section_of(todo(conn, cfg), "Inbox: files caracole couldn't place")
    assert "move it into the song's folder" not in section
    assert ('`Radiohead - Creep live bootleg.gp5`: a Guitar Pro file? Rename it "Artist - Title.gp5", the song as '
            "caracole names it") in section
    assert "Guitar Pro pages to click" not in section and "(ver N)" not in section
    assert '`notes.pdf`: a score? Rename it "Artist - Title.pdf", the song as caracole names it' in section
    assert "`notes.txt`: not a Guitar Pro, Power Tab or score file" in section


def test_an_inbox_file_named_in_another_encoding_is_listed_and_the_pages_are_written(conn, cfg):
    # An old zip unzipped on the host names its files in Latin-1 or CP437: os.scandir hands the bytes UTF-8
    # can't read over as surrogates, which UTF-8 can't write either. Every page must still be written.
    from caracole.todo import write_pages

    add_song(conn, "Radiohead", "Creep")
    inbox = cfg.library_dir / "_inbox"
    inbox.mkdir(parents=True)
    with open(os.fsencode(inbox) + b"/Jos\xe9 - Canci\xf3n.gp5", "wb") as f:
        f.write(b"x")
    todo_md, page = write_pages(conn, cfg, Overrides(), NOW)
    section = section_of(todo_md.read_text(encoding="utf-8"), "Inbox: files caracole couldn't place")
    assert ("- `Jos\\xe9 - Canci\\xf3n.gp5` (its name isn't UTF-8: each \\xNN is a byte of it): a Guitar Pro "
            'file? Rename it "Artist - Title.gp5"') in section
    assert "Creep" in page.read_text(encoding="utf-8")


def test_inbox_lists_a_link_as_refused_never_as_a_file_to_rename(conn, cfg):
    # Anyone who can write to the library can put a link in the inbox; caracole files only regular files.
    private = cfg.state_dir / "private.json"
    private.parent.mkdir(parents=True, exist_ok=True)
    private.write_text("{}", encoding="utf-8")
    inbox = cfg.library_dir / "_inbox"
    inbox.mkdir(parents=True)
    (inbox / "Soda Stereo - Signos.gp5").symlink_to(private)
    (inbox / "gone.gp5").symlink_to(cfg.state_dir / "nothing")
    (inbox / "a folder").mkdir()
    section = section_of(todo(conn, cfg), "Inbox: files caracole couldn't place")
    refused = ": a symbolic link; caracole files only regular files. Put the file itself there."
    assert section.startswith(" (2)\n")
    assert f"- `Soda Stereo - Signos.gp5`{refused}" in section and f"- `gone.gp5`{refused}" in section
    assert "Rename it" not in section and "a folder" not in section


def test_a_linked_inbox_lists_nothing_of_what_it_points_at(conn, cfg):
    # A link in place of _inbox/ would list the folder it points at: caracole's state directory, its database
    # and all, say.
    assert (cfg.state_dir / "caracole.sqlite").is_file()
    cfg.library_dir.mkdir(parents=True)
    (cfg.library_dir / "_inbox").symlink_to(cfg.state_dir)
    text = todo(conn, cfg)
    assert "caracole.sqlite" not in text
    section = section_of(text, "Inbox: files caracole couldn't place")
    assert "- `_inbox` is a symbolic link, so this page doesn't list what it points at. Make `_inbox` a folder " \
           "of its own." in section


def test_missing_lyrics(conn, cfg):
    s = add_song(conn, "宋冬野", "斑马斑马")
    update_song(conn, s.id, lyrics_status="missing")
    assert "## Missing lyrics (1)" in todo(conn, cfg)


def test_find_artist_on_ug(conn, cfg):
    s = add_song(conn, "Joaquín Sabina", "19 Días y 500 Noches")
    update_song(conn, s.id, match_decision="not_found")
    text = todo(conn, cfg)
    assert "## Artists to find on Ultimate Guitar (1)" in text
    assert '[artist_url]\n"Joaquín Sabina" = "https://www.ultimate-guitar.com/artist/…"' in text
    assert "<name>" not in text  # an artist page's address, as your browser shows it, may have no name
    assert "search.php" in text  # a link for you to click; caracole itself never requests search.php
    # Known artist page (override): no longer asked for.
    o = Overrides(artist_url={"joaquin-sabina": "https://www.ultimate-guitar.com/artist/joaquin_sabina_1"})
    assert "## Artists to find" not in todo(conn, cfg, o)


def test_artists_to_find_take_the_artist_page_or_any_of_their_tab_pages(conn, cfg):
    s = add_song(conn, "宋冬野", "斑马斑马")
    update_song(conn, s.id, match_decision="not_found")
    section = section_of(todo(conn, cfg), "Artists to find")
    assert "open the artist's page, or any of their tab pages, and copy its address" in section
    assert "`https://www.ultimate-guitar.com/artist/…`" in section and "tab page" in section
    # A tab page you pasted counts until the next run has read it.
    tab = Overrides(artist_url={"宋冬野": "https://tabs.ultimate-guitar.com/tab/4180894"})
    assert "## Artists to find" not in todo(conn, cfg, tab)


def test_a_pasted_tab_page_that_leads_to_no_artist_page_is_asked_for_again(conn, cfg):
    # The fetch read the page, which named no artist page: the song wasn't looked for, and the page says so.
    s = add_song(conn, "宋冬野", "斑马斑马")
    update_song(conn, s.id, match_decision="not_found")
    other = add_song(conn, "Joaquín Sabina", "19 Días y 500 Noches")
    update_song(conn, other.id, match_decision="not_found")
    pasted = "https://tabs.ultimate-guitar.com/tab/4180894"
    kv_set_json(conn, "ug:pasted_tab:4180894", {"artist_url": None, "problem": "it doesn't link to its artist's page",
                                               "at": "2026-10-18T03:35:00Z"})
    o = Overrides(artist_url={"宋冬野": pasted})
    section = section_of(todo(conn, cfg, o), "Artists to find")
    assert "## Artists to find on Ultimate Guitar (2)" in todo(conn, cfg, o)
    item = next(line for line in section.splitlines() if line.startswith("- **宋冬野**"))
    assert f"[{pasted}]({pasted}): it doesn't link to its artist's page" in item
    assert "in its place" in item
    # One line per artist: 宋冬野's is in overrides.toml already, so only Joaquín Sabina gets a new one.
    blocks = "".join(toml_blocks(section))
    assert '"Joaquín Sabina"' in blocks and "宋冬野" not in blocks and "[artist_url]" not in blocks


def test_a_pasted_tab_page_that_cant_be_read_is_named_until_it_is(conn, cfg):
    # UG's copy of the page wouldn't parse, even fetched again: caracole asks for it again later, and
    # meanwhile the page says so, as another page in its place would do.
    s = add_song(conn, "宋冬野", "斑马斑马")
    update_song(conn, s.id, match_decision="not_found")
    pasted = "https://tabs.ultimate-guitar.com/tab/4180894"
    kv_set_json(conn, "ug:unreadable:4180894", {"until": "2026-10-26T03:30:00Z", "strikes": 1, "error": "no js-store"})
    o = Overrides(artist_url={"宋冬野": pasted})
    section = section_of(todo(conn, cfg, o), "Artists to find")
    item = next(line for line in section.splitlines() if line.startswith("- **宋冬野**"))
    assert (f"[{pasted}]({pasted}): UG's copy of it can't be read; caracole asks for it again after "
            "2026-10-26") in item
    assert "宋冬野" not in "".join(toml_blocks(section))  # its line is in overrides.toml already
    kv_set_json(conn, "ug:pasted_tab:4180894", {"artist_url": "https://www.ultimate-guitar.com/artist/634073",
                                               "problem": None, "at": "2026-10-26T03:35:00Z"})
    assert "## Artists to find" not in todo(conn, cfg, o)  # read since


def toml_blocks(text):
    return re.findall(r"```toml\n(.*?)```", text, re.S)


def section_of(text, title):
    return text.split(f"## {title}", 1)[1].split("\n## ", 1)[0]


def test_the_artist_lines_pasted_as_shown_keep_overrides_readable(conn, cfg):
    # Two artists to find: pasting every block of the section, one after the other, must still load.
    for artist, title in (("Joaquín Sabina", "19 Días y 500 Noches"), ("宋冬野", "斑马斑马")):
        s = add_song(conn, artist, title)
        update_song(conn, s.id, match_decision="not_found")
    section = section_of(todo(conn, cfg), "Artists to find")
    pasted = "".join(toml_blocks(section)).replace("…", "634073")
    cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.overrides_file.write_text(pasted, encoding="utf-8")
    assert set(load_overrides(cfg.overrides_file).artist_url) == {"joaquin-sabina", "宋冬野"}


def test_artist_lines_for_a_file_with_the_table_already_leave_its_header_out(conn, cfg):
    cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.overrides_file.write_text('[artist_url]\n"Maná" = "https://www.ultimate-guitar.com/artist/mana_1"\n',
                                  encoding="utf-8")
    s = add_song(conn, "宋冬野", "斑马斑马")
    update_song(conn, s.id, match_decision="not_found")
    section = section_of(todo(conn, cfg, load_overrides(cfg.overrides_file)), "Artists to find")
    lines = "".join(toml_blocks(section)).replace("…", "song_dongye_2")
    assert "[artist_url]" not in lines and "under the `[artist_url]` table" in section
    text = cfg.overrides_file.read_text(encoding="utf-8").replace("[artist_url]\n", "[artist_url]\n" + lines, 1)
    cfg.overrides_file.write_text(text, encoding="utf-8")
    assert set(load_overrides(cfg.overrides_file).artist_url) == {"mana", "宋冬野"}


def test_artist_lines_for_a_file_with_the_table_and_no_entry_leave_its_header_out(conn, cfg):
    # The table's only line commented out, or the header kept from the docs' sample: the file has the table, with no
    # entry in it. A second [artist_url] header pasted after it would make overrides.toml unreadable.
    cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.overrides_file.write_text('[artist_url]\n# "Maná" = "https://www.ultimate-guitar.com/artist/1"\n',
                                  encoding="utf-8")
    s = add_song(conn, "Maná", "Rayando el Sol")
    update_song(conn, s.id, match_decision="not_found")
    section = section_of(todo(conn, cfg, load_overrides(cfg.overrides_file)), "Artists to find")
    lines = "".join(toml_blocks(section)).replace("…", "634073")
    assert "[artist_url]" not in lines and "under the `[artist_url]` table" in section
    text = cfg.overrides_file.read_text(encoding="utf-8").replace("[artist_url]\n", "[artist_url]\n" + lines, 1)
    cfg.overrides_file.write_text(text, encoding="utf-8")
    assert set(load_overrides(cfg.overrides_file).artist_url) == {"mana"}


def test_review_lines_paste_under_the_tables_caracole_review_wrote(conn, cfg):
    from caracole.overrides import add_alias, add_match

    # `caracole review` settled another song: overrides.toml has [match] and [alias] already.
    add_match(cfg.overrides_file, "Soda - Persiana Americana", "soda-stereo/persiana-americana")
    add_alias(cfg.overrides_file, "Soda", "soda-stereo")
    index(conn, [(1, "radiohead", "creep", "chords")])
    s = add_song(conn, "Radio Head", "Crep")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "radiohead", "song_key": "creep", "score": 89.0, "step": "fuzzy_title"}])
    blocks = toml_blocks(review_item(todo(conn, cfg, load_overrides(cfg.overrides_file)), "Radio Head - Crep"))
    for block in blocks:
        assert not [line for line in block.splitlines() if line.startswith("[")], f"a header would repeat:\n{block}"
    block, dismiss = blocks  # the candidate's lines, then the [reject] line for none of them
    assert dismiss.endswith("  # under [reject]\n")
    # Each line goes under the table its comment names, as the section says.
    text = cfg.overrides_file.read_text(encoding="utf-8")
    for line in block.splitlines():
        table = re.search(r"# under (\[\w+\])$", line).group(1)
        text = text.replace(f"{table}\n", f"{table}\n{line}\n", 1)
    cfg.overrides_file.write_text(text, encoding="utf-8")
    o = load_overrides(cfg.overrides_file)
    assert o.match["radio-head/crep"] == ("radiohead", "creep") and o.alias["radio-head"] == ("radiohead",)
    assert o.match["soda/persiana-americana"] == ("soda-stereo", "persiana-americana")


def paste_as_commented(text, block):
    """overrides.toml's text with each line of a paste block put where its comment says: under the
    table it names, or in place of the line the file has for the same key (tomlkit writes it bare)."""
    for line in block.splitlines():
        table = re.search(r"under (\[\w+\])$", line).group(1)
        if "# in place of" in line:
            key = line.split(" = ", 1)[0]
            bare = key.strip('"')
            [old] = [k for k in text.splitlines() if k.startswith((f"{key} = ", f"{bare} = "))]
            text = text.replace(old, line, 1)
        else:
            text = text.replace(f"{table}\n", f"{table}\n{line}\n", 1)
    return text


def review_blocks_with_an_alias(conn, cfg, alias, step):
    """The paste blocks of a review of Soda - Persiana Americana, whose candidate is under UG's
    soda-stereo, with overrides.toml holding [match] for another song and ``alias`` for Soda."""
    from caracole.overrides import add_alias, add_match

    add_match(cfg.overrides_file, "Soda - Signos", "soda-stereo/signos")
    for slug in alias:
        add_alias(cfg.overrides_file, "Soda", slug)
    index(conn, [(1081460, "soda-stereo", "persiana-americana", "chords")])
    s = add_song(conn, "Soda", "Persiana Americana")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "soda-stereo", "song_key": "persiana-americana", "score": 82.0, "step": step}])
    text = todo(conn, cfg, load_overrides(cfg.overrides_file))
    return toml_blocks(review_item(text, "Soda - Persiana Americana"))


def test_an_alias_line_for_an_artist_with_aliases_replaces_its_line_and_keeps_them(conn, cfg):
    # Soda has an alias already: a second "Soda" key under [alias] would make overrides.toml unreadable
    # ("Cannot overwrite a value"), so the page gives Soda's whole line, its other UG name included.
    block, _ = review_blocks_with_an_alias(conn, cfg, ["soda-stereo-ar"], "fuzzy_artist")
    assert '"Soda" = ["soda-stereo-ar", "soda-stereo"]  # in place of the artist\'s line under [alias]' in block
    text = paste_as_commented(cfg.overrides_file.read_text(encoding="utf-8"), block)
    cfg.overrides_file.write_text(text, encoding="utf-8")
    o = load_overrides(cfg.overrides_file)
    assert o.alias["soda"] == ("soda-stereo-ar", "soda-stereo")
    assert o.match["soda/persiana-americana"] == ("soda-stereo", "persiana-americana")


def test_no_alias_line_for_an_artist_whose_aliases_name_the_candidates_artist(conn, cfg):
    # Matched under its alias, on a fuzzy title: the alias is there already, so only [match] is new.
    block, _ = review_blocks_with_an_alias(conn, cfg, ["soda-stereo-ar", "soda-stereo"], "fuzzy_title")
    assert block == '"Soda - Persiana Americana" = "soda-stereo/persiana-americana"  # under [match]\n'
    text = paste_as_commented(cfg.overrides_file.read_text(encoding="utf-8"), block)
    cfg.overrides_file.write_text(text, encoding="utf-8")
    o = load_overrides(cfg.overrides_file)
    assert o.alias["soda"] == ("soda-stereo-ar", "soda-stereo")
    assert o.match["soda/persiana-americana"] == ("soda-stereo", "persiana-americana")


def soda_reviews(conn, cfg, candidates):
    """Songs of Soda's in review, each title with its one candidate (artist key, song key), overrides.toml
    holding [match] and [alias] for another song (``caracole review`` settled it); each item's first paste
    block, in the page's order, and the page."""
    from caracole.overrides import add_alias, add_match

    add_match(cfg.overrides_file, "Other - Song", "other/song")
    add_alias(cfg.overrides_file, "Other", "other-band")
    for n, (title, (akey, skey)) in enumerate(candidates.items(), 1):
        index(conn, [(n, akey, skey, "chords")])
        s = add_song(conn, "Soda", title)
        update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
            {"artist_key": akey, "song_key": skey, "score": 82.0, "step": "fuzzy_artist"}])
    text = todo(conn, cfg, load_overrides(cfg.overrides_file))
    titles = sorted(candidates, key=lambda t: text.index(f"### Soda - {t}\n"))
    return [(t, toml_blocks(review_item(text, f"Soda - {t}"))[0]) for t in titles], text


def test_songs_of_one_artist_in_review_give_its_alias_line_once(conn, cfg):
    # Every song of Soda's goes to review under UG's soda-stereo. The same [alias] key pasted for each song
    # would make overrides.toml unreadable ("Cannot overwrite a value"), and stop the nightly run.
    blocks, text = soda_reviews(conn, cfg, {"Persiana Americana": ("soda-stereo", "persiana-americana"),
                                            "Signos": ("soda-stereo", "signos")})
    (first, block), (second, other) = blocks
    assert '"Soda" = "soda-stereo"  # under [alias]' in block and "[alias]" not in other
    assert (f"Soda's `[alias]` line for `soda-stereo` is the one under **Soda - {first}** above: it goes in "
            "once, for every song of theirs.") in review_item(text, f"Soda - {second}")
    file = cfg.overrides_file.read_text(encoding="utf-8")
    for _, each in blocks:  # every right candidate's lines, pasted as the page says
        file = paste_as_commented(file, each)
    cfg.overrides_file.write_text(file, encoding="utf-8")
    o = load_overrides(cfg.overrides_file)
    assert o.alias["soda"] == ("soda-stereo",)
    assert o.match["soda/persiana-americana"] == ("soda-stereo", "persiana-americana")
    assert o.match["soda/signos"] == ("soda-stereo", "signos")


def test_an_artists_other_ug_name_in_another_review_goes_in_its_one_alias_line(conn, cfg):
    # One song of Soda's is under UG's soda-stereo, another under soda-stereo-ar: still one [alias] line for Soda.
    blocks, text = soda_reviews(conn, cfg, {"Persiana Americana": ("soda-stereo", "persiana-americana"),
                                            "Signos": ("soda-stereo-ar", "signos")})
    (first, block), (second, other) = blocks
    named = dict([("Persiana Americana", "soda-stereo"), ("Signos", "soda-stereo-ar")])
    assert f'"Soda" = "{named[first]}"  # under [alias]' in block and "[alias]" not in other
    item = review_item(text, f"Soda - {second}")
    both = f'`"Soda" = ["{named[first]}", "{named[second]}"]`'
    assert (f"Soda takes one line under `[alias]`, and the one under **Soda - {first}** above gives them "
            f"`{named[first]}`: to add `{named[second]}` too, put this in its place: {both}. Without it, this "
            f'candidate\'s is `"Soda" = "{named[second]}"  # under [alias]`.') in item
    file = cfg.overrides_file.read_text(encoding="utf-8")
    for _, each in blocks:
        file = paste_as_commented(file, each)
    file = file.replace(f'"Soda" = "{named[first]}"', both.strip("`"))  # as the item says
    cfg.overrides_file.write_text(file, encoding="utf-8")
    o = load_overrides(cfg.overrides_file)
    assert o.alias["soda"] == (named[first], named[second])
    assert set(o.match) == {"other/song", "soda/persiana-americana", "soda/signos"}


def test_a_later_songs_alias_line_says_what_to_do_with_each_alternative_above(conn, cfg):
    # Persiana Americana's candidates, alternatives, are under UG's soda-stereo and soda-stereo-ar, each with its
    # [alias] line; Signos' one is under soda-stereo-ar. Whichever of Persiana's is taken, Signos' item says how
    # Soda's one line comes to hold soda-stereo-ar too: never "the line above" for a line that may not go in.
    from caracole.overrides import add_alias, add_match

    add_match(cfg.overrides_file, "Other - Song", "other/song")
    add_alias(cfg.overrides_file, "Other", "other-band")
    index(conn, [(1, "soda-stereo", "persiana-americana", "chords"), (2, "soda-stereo-ar", "persiana-americana",
                  "chords"), (3, "soda-stereo-ar", "signos", "chords")])
    signos = add_song(conn, "Soda", "Signos")
    update_song(conn, signos.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "soda-stereo-ar", "song_key": "signos", "score": 82.0, "step": "fuzzy_artist"}])
    persiana = add_song(conn, "Soda", "Persiana Americana")
    update_song(conn, persiana.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "soda-stereo", "song_key": "persiana-americana", "score": 82.0, "step": "fuzzy_artist"},
        {"artist_key": "soda-stereo-ar", "song_key": "persiana-americana", "score": 80.0, "step": "fuzzy_artist"}])
    text = todo(conn, cfg, load_overrides(cfg.overrides_file))
    assert text.index("### Soda - Persiana Americana\n") < text.index("### Soda - Signos\n")
    stereo, stereo_ar = toml_blocks(review_item(text, "Soda - Persiana Americana"))[:2]
    item = review_item(text, "Soda - Signos")
    [block] = toml_blocks(item)[:1]
    assert "[alias]" not in block
    both = '"Soda" = ["soda-stereo", "soda-stereo-ar"]'
    assert ("Soda takes one line under `[alias]`, and **Soda - Persiana Americana** above gives one for each of its "
            f"candidates' UG names, of which one at most goes in: in place of `soda-stereo`'s, put `{both}`; "
            "`soda-stereo-ar`'s serves this song too (it goes in once). Without any, this candidate's is "
            '`"Soda" = "soda-stereo-ar"  # under [alias]`.') in item
    start = cfg.overrides_file.read_text(encoding="utf-8")
    for taken, alias in ((stereo, ("soda-stereo", "soda-stereo-ar")), (stereo_ar, ("soda-stereo-ar",))):
        file = paste_as_commented(paste_as_commented(start, taken), block)
        if "soda-stereo/" in taken:  # in place of soda-stereo's line, as the item says
            file = file.replace('"Soda" = "soda-stereo"  # under [alias]', both)
        cfg.overrides_file.write_text(file, encoding="utf-8")
        o = load_overrides(cfg.overrides_file)
        assert o.alias["soda"] == alias
        assert o.match["soda/signos"] == ("soda-stereo-ar", "signos")


def test_a_later_songs_alias_line_is_its_own_should_the_one_above_not_go_in(conn, cfg):
    # Persiana Americana's one candidate, under soda-stereo, isn't the song: its [alias] line never goes in, and
    # Signos', under soda-stereo too, says which line Soda gets then.
    blocks, text = soda_reviews(conn, cfg, {"Persiana Americana": ("soda-stereo", "persiana-americana"),
                                            "Signos": ("soda-stereo", "signos")})
    _, (second, other) = blocks
    assert ('it goes in once, for every song of theirs. Without it, this candidate\'s is '
            '`"Soda" = "soda-stereo"  # under [alias]`.') in review_item(text, f"Soda - {second}")
    file = cfg.overrides_file.read_text(encoding="utf-8")
    file = paste_as_commented(file, other + '"Soda" = "soda-stereo"  # under [alias]\n')  # as the item says
    cfg.overrides_file.write_text(file, encoding="utf-8")
    o = load_overrides(cfg.overrides_file)
    assert o.alias["soda"] == ("soda-stereo",) and o.match[f"soda/{slug_key(second)}"] == ("soda-stereo",
                                                                                         slug_key(second))


def test_two_candidates_above_under_one_ug_name_give_the_artist_one_line(conn, cfg):
    # Persiana Americana's two candidates are both under soda-stereo: whichever goes in, Soda's line is the same one.
    index(conn, [(1, "soda-stereo", "persiana-americana", "chords"), (2, "soda-stereo", "persiana", "chords"),
                 (3, "soda-stereo", "signos", "chords")])
    signos = add_song(conn, "Soda", "Signos")
    update_song(conn, signos.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "soda-stereo", "song_key": "signos", "score": 82.0, "step": "fuzzy_artist"}])
    persiana = add_song(conn, "Soda", "Persiana Americana")
    update_song(conn, persiana.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "soda-stereo", "song_key": "persiana-americana", "score": 82.0, "step": "fuzzy_artist"},
        {"artist_key": "soda-stereo", "song_key": "persiana", "score": 80.0, "step": "fuzzy_artist"}])
    text = todo(conn, cfg)
    assert text.index("### Soda - Persiana Americana\n") < text.index("### Soda - Signos\n")
    assert ("Soda's `[alias]` line for `soda-stereo` is the one under **Soda - Persiana Americana** above: it goes "
            "in once, for every song of theirs.") in review_item(text, "Soda - Signos")


def test_a_review_says_how_to_dismiss_every_candidate(conn, cfg):
    index(conn, [(1081460, "soda-stereo", "persiana-americana", "chords")])
    s = add_song(conn, "Soda", "Persiana Americana")
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=[
        {"artist_key": "soda-stereo", "song_key": "persiana-americana", "score": 82.0, "step": "fuzzy_artist"},
        {"artist_key": "soda-stereo", "song_key": "persiana", "score": 76.0, "step": "fuzzy_artist"},
    ])
    text = todo(conn, cfg)
    assert "(`[match]`, `[alias]`, `[reject]`)" in section_of(text, "Review")
    item = review_item(text, "Soda - Persiana Americana")
    assert "None of these? Answer `n` in `caracole review`, or add this line under `[reject]`" in item
    *_, block = toml_blocks(item)
    assert block == ('"Soda - Persiana Americana" = ["soda-stereo/persiana-americana", "soda-stereo/persiana"]'
                     "  # under [reject]\n")
    # Pasted under the table its comment names, it drops both, and the file still loads.
    cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.overrides_file.write_text("[reject]\n" + block, encoding="utf-8")
    assert load_overrides(cfg.overrides_file).reject[s.key] == frozenset({
        ("soda-stereo", "persiana-americana"), ("soda-stereo", "persiana")})


def test_a_song_rejected_before_gets_its_whole_reject_line_to_put_in_place(conn, cfg):
    # More covers turned up after you dismissed the first ones. A second line for the same song under
    # [reject] would make overrides.toml unreadable, so the page gives the song's whole line instead.
    from caracole.overrides import add_reject

    add_reject(cfg.overrides_file, "Maná - Rayando el Sol", ["ana-gabriel/rayando-el-sol"])
    s = covers_only(conn, "Maná", "Rayando el Sol", "pablo-alboran")
    item = review_item(todo(conn, cfg, load_overrides(cfg.overrides_file)), "Maná - Rayando el Sol")
    assert "or put this line in place of the song's line under `[reject]`" in item
    *_, block = toml_blocks(item)
    text = cfg.overrides_file.read_text(encoding="utf-8")
    [old] = [line for line in text.splitlines() if line.startswith('"Maná - Rayando el Sol"')]
    cfg.overrides_file.write_text(text.replace(old + "\n", block), encoding="utf-8")
    assert load_overrides(cfg.overrides_file).reject[s.key] == frozenset({
        ("ana-gabriel", "rayando-el-sol"), ("pablo-alboran", "rayando-el-sol")})


def test_an_unreadable_overrides_file_leads_the_page(conn, cfg):
    s = add_song(conn, "Radiohead", "Creep")
    update_song(conn, s.id, match_decision="accept")
    error = "/lib/overrides.toml: Cannot declare ('artist_url',) twice (at line 4, column 12)"
    text = build_todo(conn, cfg, Overrides(), NOW, overrides_error=error)
    first = text.split("\n## ", 1)[1]
    assert first.startswith("Setup problems")
    setup = first.split("\n## ", 1)[0]
    assert "overrides.toml can't be read" in setup and error in setup and "merge" in setup


def test_find_artist_skips_artists_in_index(conn, cfg):
    index(conn, [(1, "soda-stereo", "signos", "chords")])
    s = add_song(conn, "Soda Stereo", "De Música Ligera")
    update_song(conn, s.id, match_decision="not_found")
    assert "## Artists to find" not in todo(conn, cfg)


def test_provider_health_shows_cooldown(conn, cfg):
    record_block(conn, "ug", NOW, "HTTP 403 on https://tabs.ultimate-guitar.com/tab/1")
    text = todo(conn, cfg)
    assert "## Provider health" in text
    assert "cooling down until 2026-10-19 05:41 UTC" in text
    assert "HTTP 403" in text


def test_provider_health_says_a_site_that_keeps_blocking_can_be_turned_off(conn, cfg):
    for days in (40, 20, 0):
        record_block(conn, "musescore", NOW - timedelta(days=days), "challenge page")
    [row] = [line for line in todo(conn, cfg).splitlines() if line.startswith("| musescore |")]
    assert "cooling down until" in row and "3 times in a row" in row
    assert "enabled = false" in row


def test_sources_status(conn, cfg):
    text = todo(conn, cfg)
    assert "- wanted.txt: not created yet. `caracole add ARTIST TITLE` creates it." in section_of(text, "Sources")
    kv_set_json(conn, "source:wanted", {"at": "2026-10-18T03:30:00Z", "lines": 12, "new": 2,
                                        "errors": [[3, "expected \"Artist - Title\""]]})
    sources = section_of(todo(conn, cfg), "Sources")
    assert "wanted.txt: 12 songs" in sources and "line 3" in sources


def test_markdown_special_characters_are_escaped(conn, cfg):
    s = add_song(conn, "Artist_with_[brackets]*", "Title")
    update_song(conn, s.id, match_decision="not_found")
    text = todo(conn, cfg)
    assert r"Artist\_with\_\[brackets\]\*" in text


def test_write_todo(cfg):
    path = write_todo(cfg.library_dir, "# caracole to-do\n")
    assert path == cfg.library_dir / "_todo.md"
    assert path.read_text(encoding="utf-8") == "# caracole to-do\n"


def test_header_links_to_the_library_page(conn, cfg):
    head = todo(conn, cfg).split("\n## ", 1)[0]
    assert "[index.html](index.html)" in head


def test_render_status_line(conn, cfg):
    kv_set_json(conn, "render:status",
                {"at": "2026-10-18T03:40:00Z", "rendered": 12, "failed": [], "font_error": None})
    text = todo(conn, cfg)
    assert "## PDFs" in text
    assert "2026-10-18 03:40 UTC: 12 rendered, 0 failed" in text
    assert "Couldn't render" not in text and "Font" not in text


def test_render_failures_and_font_error_are_shown(conn, cfg):
    kv_set_json(conn, "render:status", {
        "at": "2026-10-18T03:40:00Z", "rendered": 3, "failed": ["Soda Stereo - Persiana Americana", "A_B - [C]"],
        "font_error": "set cjk_font or CARACOLE_CJK_FONT to render 宋冬野 - 斑马斑马",
    })
    text = todo(conn, cfg)
    assert "## PDFs" in text
    pdfs = text.split("## PDFs", 1)[1].split("\n## ", 1)[0]
    assert "3 rendered, 2 failed" in pdfs
    assert r"set cjk\_font or CARACOLE\_CJK\_FONT to render 宋冬野 - 斑马斑马" in pdfs
    assert "Soda Stereo - Persiana Americana" in pdfs and r"A\_B - \[C\]" in pdfs


def test_render_status_with_a_count_instead_of_names_still_renders(conn, cfg):
    kv_set_json(conn, "render:status", {"at": "2026-10-18T03:40:00Z", "rendered": 4, "failed": 2, "font_error": None})
    assert "4 rendered, 2 failed" in todo(conn, cfg)
    kv_set_json(conn, "render:status", {"at": "nonsense", "rendered": 4, "failed": "abc"})
    text = todo(conn, cfg)
    assert "4 rendered, 0 failed" in text and "  - a" not in text


def test_no_pdf_section_before_the_first_render_or_for_a_bad_record(conn, cfg):
    assert "## PDFs" not in todo(conn, cfg)
    kv_set_json(conn, "render:status", ["not", "a", "record"])
    assert "## PDFs" not in todo(conn, cfg)


AUTOCHORDS = "## Auto-chords couldn't read these purchases"


def test_autochords_failures_listed_with_their_file_and_error(conn, cfg):
    s = add_song(conn, "Radiohead", "Creep")
    update_song(conn, s.id, match_decision="not_found")
    kv_set_json(conn, "autochords:status", {"at": "2026-10-18T04:12:00Z", "generated": 1, "skipped": 3, "failed": [
        {"song": "宋冬野 - 斑马斑马", "error": "RuntimeError: Error opening '…': Format not recognised.",
         "audio": str(cfg.music_dir / "宋冬野" / "斑马斑马.m4a")},
        {"song": "A_B - [C]", "error": "ValueError: too short_to [read]", "audio": "/elsewhere/a `b`.wav"},
    ]})
    text = todo(conn, cfg)
    assert f"{AUTOCHORDS} (2)\n" in text
    assert text.index("## Buy list") < text.index(AUTOCHORDS) < text.index("## Provider health")
    section = text.split(f"{AUTOCHORDS} (2)\n", 1)[1].split("\n## ", 1)[0]
    assert "Re-download" in section and "convert it" in section and "replace the original" in section
    assert "tries a changed file again" in section and "2026-10-18 04:12 UTC" in section
    # Files in Music/ are shown from there, as you'd find them on the laptop.
    assert "- **宋冬野 - 斑马斑马**: `宋冬野/斑马斑马.m4a` · RuntimeError: Error opening '…': Format not recognised." in section
    assert r"- **A\_B - \[C\]**: /elsewhere/a \`b\`.wav · ValueError: too short\_to \[read\]" in section


def test_autochords_section_only_with_failures(conn, cfg):
    assert AUTOCHORDS not in todo(conn, cfg)
    for record in ({"at": "2026-10-18T04:12:00Z", "generated": 2, "skipped": 0, "failed": []},
                   ["not", "a", "record"], {"failed": "A - T"}, {"failed": [None, "x", {"song": "A - T"}]}):
        kv_set_json(conn, "autochords:status", record)
        assert AUTOCHORDS not in todo(conn, cfg), record


def test_autochords_section_copes_with_a_bad_timestamp(conn, cfg):
    kv_set_json(conn, "autochords:status", {"at": "nonsense", "failed": [
        {"song": "A - T", "error": "EOFError", "audio": "/music/x.wav"}, {"song": "B - U"}]})
    text = todo(conn, cfg)
    assert f"{AUTOCHORDS} (1)" in text and "- **A - T**: `/music/x.wav` · EOFError" in text
    assert "nonsense" not in text and "B - U" not in text


WORDS_UNHEARD = "Lyrics that couldn't be transcribed"


def test_the_todo_page_says_why_words_werent_heard(conn, cfg):
    # The nightly auto-chords unit with the GPU build sees no GPU: it hears no words, and says so here; the page's own
    # jobs still hear them. A run that heard, or was told to hear nothing, says nothing.
    assert WORDS_UNHEARD not in todo(conn, cfg)
    gpu = "the GPU build's separator needs the GPU, which this unit doesn't see (no /dev/nvidiactl)"
    kv_set_json(conn, "autochords:status", {"at": "2026-11-25T04:12:00Z", "generated": 1, "skipped": 0,
                                            "failed": [], "heard": 0, "silent": 0, "transcribe_problem": gpu})
    text = todo(conn, cfg)
    assert f"## {WORDS_UNHEARD}\n" in text  # one reason, no count: the section counts songs
    section = section_of(text, WORDS_UNHEARD)
    assert gpu in section
    assert "2026-11-25 04:12 UTC" in section and "Transcribe the lyrics" in section
    for record in ({"at": "2026-11-25T04:12:00Z", "failed": [], "heard": 2, "transcribe_problem": None},
                   {"at": "2026-11-25T04:12:00Z", "failed": [], "transcribe_problem": ["not", "words"]},
                   {"at": "2026-11-25T04:12:00Z", "failed": []}):
        kv_set_json(conn, "autochords:status", record)
        assert WORDS_UNHEARD not in todo(conn, cfg), record


def test_the_todo_page_lists_the_songs_whisper_cant_read(conn, cfg, tmp_path):
    # Their chords are made: they aren't under the files auto-chords can't read, but here, why their sheets have no
    # words, while that is all that keeps their words from being heard: until their audio changes, a site has their
    # lyrics, they are ignored or a human sheet comes.
    from test_autochords_transcript import youtube_song

    from caracole.autochords.transcript import note_whisper_cant_read

    s = youtube_song(conn, tmp_path, "Nick Cani", "Vikingos veganos")
    note_whisper_cant_read(conn, s, "2026-11-25T04:12:00Z", "RuntimeError: Failed to load audio: moov atom")
    text = todo(conn, cfg)
    assert f"## {WORDS_UNHEARD} (1)\n" in text and AUTOCHORDS not in text
    section = section_of(text, WORDS_UNHEARD)
    assert "- **Nick Cani - Vikingos veganos**: Whisper can't read its audio · RuntimeError: Failed to load audio: " \
           "moov atom" in section
    assert "--force" in section
    other = Path(s.audio_path).with_name("other.m4a")
    other.write_bytes(b"another video's audio")
    for change, back in (({"lyrics_status": "found"}, {"lyrics_status": "missing"}),
                         ({"status": "ignored"}, {"status": s.status}),
                         ({"audio_path": str(other), "audio_mtime": other.stat().st_mtime},
                          {"audio_path": s.audio_path, "audio_mtime": s.audio_mtime})):
        update_song(conn, s.id, **change)
        assert WORDS_UNHEARD not in todo(conn, cfg), change
        update_song(conn, s.id, **back)
    assert WORDS_UNHEARD in todo(conn, cfg)


def test_a_file_moved_is_listed_as_it_was_and_the_page_writes_nothing(conn, cfg, tmp_path):
    # A record follows its audio by its bytes (the owner's "yes" of 2026-11-27): the to-do page answers so, and, a
    # page build being a read, re-points nothing (the nightly pass and the scan do).
    from test_autochords_transcript import youtube_song

    from caracole.autochords.transcript import WHISPER_CANT_READ, note_hearing_failed, note_whisper_cant_read
    from caracole.stamps import stamp

    s = youtube_song(conn, tmp_path, "Nick Cani", "Vikingos veganos")
    failing = youtube_song(conn, tmp_path, "Nick Cani", "Otra")
    note_whisper_cant_read(conn, s, "2026-11-25T04:12:00Z", "RuntimeError: Failed to load audio: moov atom")
    note_hearing_failed(conn, failing, stamp(NOW), "the GPU")
    before = section_of(todo(conn, cfg), WORDS_UNHEARD)
    for song in (s, failing):
        moved = Path(song.audio_path).with_name(f"moved-{song.id}.m4a")
        os.rename(song.audio_path, moved)
        os.utime(moved, ((song.audio_mtime or 0) + 30, (song.audio_mtime or 0) + 30))
        update_song(conn, song.id, audio_path=str(moved), audio_mtime=moved.stat().st_mtime)
    kv = conn.execute("SELECT key, value FROM kv ORDER BY key").fetchall()
    assert section_of(todo(conn, cfg), WORDS_UNHEARD) == before
    assert kv_get_json(conn, f"{WHISPER_CANT_READ}{s.id}")["audio"] != get_song(conn, s.id).audio_path
    assert conn.execute("SELECT key, value FROM kv ORDER BY key").fetchall() == kv


# --- MuseScore: links and the inbox -------------------------------------------------------------

MS = "https://musescore.com"
SCORES = "Scores on MuseScore"
CHALLENGED = "musescore: 403: https://musescore.com/sitemaps/song-index.xml: challenge page"


def musescore_index(conn, *paths):
    from caracole.musescore import parse_song_url

    conn.executemany("INSERT INTO musescore_index (page_id, path, title_key, sitemap) VALUES (?, ?, ?, '18')",
                     [parse_song_url(f"{MS}/{p}") for p in paths])


def test_scores_on_musescore_lists_each_songs_pages_as_possible_matches(conn, cfg):
    musescore_index(conn, "song/wonderwall-680101", "song/creep-680102", "song/creep-680877")
    add_song(conn, "Oasis", "Wonderwall")
    add_song(conn, "Radiohead", "Creep - Remastered")
    add_song(conn, "Soda Stereo", "Persiana Americana")  # no page with its title
    section = section_of(todo(conn, cfg), SCORES)
    assert section.startswith(" (3)\n")
    assert "MuseScore's song sitemaps give titles only" in section
    assert (f"- **Oasis - Wonderwall** (possible match): [wonderwall-680101]({MS}/song/wonderwall-680101) · "
            "save as `Oasis - Wonderwall.mscz`") in section
    assert (f"- **Radiohead - Creep** (possible matches): [creep-680102]({MS}/song/creep-680102) · "
            f"[creep-680877]({MS}/song/creep-680877) · save as `Radiohead - Creep.mscz`") in section
    assert "Persiana" not in section


def test_scores_on_musescore_come_right_after_the_new_files_from_gtptabs(conn, cfg):
    musescore_index(conn, "song/de_musica_ligera-680203")
    s = add_song(conn)
    gtptabs_file(conn, cfg, s, 31, "guitar-1.gp4", page="tabs/19/soda-stereo/de-musica-ligera.html")
    after = todo(conn, cfg).split("## New Guitar Pro files from gtptabs.com", 1)[1]
    assert after.split("\n## ", 1)[1].startswith(SCORES)


def test_a_song_with_a_score_filed_or_ignored_leaves_the_list(conn, cfg):
    musescore_index(conn, "song/wonderwall-680101", "song/creep-680102")
    filed = add_song(conn, "Oasis", "Wonderwall")
    vid = upsert_version(conn, provider="inbox", tab_id="score", song_id=filed.id, slot="guitar", kind="score",
                         rating=0, votes=0, version=1, label=None, url="", raw={}, now="x")
    keep_file(conn, cfg.library_dir, song=filed, version_id=vid, name="score-1.mscz", data=b"PK", rank=1)
    ignored = add_song(conn, "Radiohead", "Creep")
    assert SCORES not in todo(conn, cfg, Overrides(ignore=frozenset({ignored.key})))


def test_musescore_blocking_caracole_is_said_plainly_even_with_nothing_to_list(conn, cfg):
    add_song(conn, "Oasis", "Wonderwall")
    record_block(conn, "musescore", datetime(2026, 10, 18, 3, 35, tzinfo=UTC), CHALLENGED)
    section = section_of(todo(conn, cfg), SCORES)
    assert "**MuseScore is blocking caracole.**" in section
    assert "challenge page" in section and "2026-10-19 05:35 UTC" in section  # 24 h + 2 h after the block
    assert "caracole has read none of MuseScore's song sitemaps" in section
    assert "drop it into `_inbox/` named as the song is in caracole, such as `Oasis - Wonderwall.mscz`" in section


def test_musescore_blocking_caracole_keeps_the_pages_read_before(conn, cfg):
    musescore_index(conn, "song/wonderwall-680101")
    add_song(conn, "Oasis", "Wonderwall")
    record_block(conn, "musescore", datetime(2026, 10, 18, 3, 35, tzinfo=UTC), CHALLENGED)
    section = section_of(todo(conn, cfg), SCORES)
    assert "**MuseScore is blocking caracole.**" in section and "from the sitemaps read before" in section
    assert f"[wonderwall-680101]({MS}/song/wonderwall-680101)" in section


def test_a_run_musescore_answered_ends_the_blocking_notice(conn, cfg):
    from caracole.health import record_ok

    musescore_index(conn, "song/wonderwall-680101")
    add_song(conn, "Oasis", "Wonderwall")
    record_block(conn, "musescore", datetime(2026, 10, 15, 3, 35, tzinfo=UTC), CHALLENGED)
    record_ok(conn, "musescore", datetime(2026, 10, 17, 3, 35, tzinfo=UTC))
    assert "MuseScore is blocking caracole" not in todo(conn, cfg)


def test_musescore_turned_off_lists_nothing_and_says_so_in_provider_health(conn, cfg):
    import dataclasses

    from caracole.config import ProviderPolicy

    musescore_index(conn, "song/wonderwall-680101")
    add_song(conn, "Oasis", "Wonderwall")
    assert "| musescore | OK | never |  |  |" in todo(conn, cfg)
    off = dataclasses.replace(cfg, providers={**cfg.providers, "musescore": ProviderPolicy(10, (2.5, 5.0), False)})
    text = todo(conn, off)
    assert SCORES not in text
    assert "| musescore | off ([providers.musescore] enabled = false) | never |  |  |" in text


# --- the YouTube route ----------------------------------------------------------------------------

NO_SHEET = "No human sheet found yet"
NOTHING = "Nothing on YouTube for these"
CREEP_ID, OTHER_ID = "XFkzRNyygfk", "oNOFfl3Hx3s"


def buy_song(conn, artist="Radiohead", title="Creep"):
    s = add_song(conn, artist, title)
    update_song(conn, s.id, match_decision="not_found")
    return s


def youtube_record(conn, song, cfg=None, **fields):
    from caracole.songs import get_song

    record = {"video": {"id": CREEP_ID, "title": "Creep", "channel": "Radiohead - Topic", "duration": 238.0,
                        "url": f"https://www.youtube.com/watch?v={CREEP_ID}"}, "source": "search", **fields}
    if cfg is not None:  # downloaded: the song's audio is the file
        audio = cfg.cache_dir / "youtube" / f"{song.id}-{CREEP_ID}.m4a"
        audio.parent.mkdir(parents=True, exist_ok=True)
        audio.write_bytes(b"aac")
        record["audio"] = str(audio)
        update_song(conn, song.id, audio_path=str(audio), audio_mtime=audio.stat().st_mtime)
    kv_set_json(conn, f"youtube:{song.id}", record)
    return get_song(conn, song.id)


def test_without_auto_chords_the_buy_list_stays_and_says_why_youtube_isnt_used(conn, cfg, monkeypatch):
    import caracole.youtube_fetch as yf

    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    buy_song(conn)
    text = todo(conn, cfg)
    section = section_of(text, "Buy list (1)")
    assert "bandcamp.com" in section and "Chordify" in section
    assert ("caracole takes a song's audio from YouTube only when it can work out the chords from it, and here "
            "it can't: built without auto-chords (missing: torch)") in section
    assert NO_SHEET not in text.split("## Buy list", 1)[1].split("\n", 1)[0]
    assert "| youtube | off: built without auto-chords" in text


def test_youtube_turned_off_keeps_the_buy_list_as_it_was(conn, cfg, tmp_path, monkeypatch):
    import dataclasses

    from helpers.fake_ytdlp import route_on

    from caracole.config import ProviderPolicy

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    off = dataclasses.replace(on, providers={**on.providers, "youtube": ProviderPolicy(6, (3.75, 7.5), False)})
    buy_song(conn)
    text = todo(conn, off)
    assert "## Buy list (1)" in text and "YouTube only when" not in text
    assert "| youtube | off ([providers.youtube] enabled = false) |" in text


def test_with_the_route_on_each_song_without_a_human_sheet_says_where_it_stands(conn, cfg, tmp_path, monkeypatch):
    from helpers.fake_ytdlp import route_on

    from caracole.versions import upsert_version

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    queued = buy_song(conn, "Radiohead", "Airbag")
    picked = youtube_record(conn, buy_song(conn, "Radiohead", "Karma Police"), error="HTTP Error 502: Bad Gateway")
    downloaded = youtube_record(conn, buy_song(conn, "Radiohead", "Let Down"), on)
    chords = youtube_record(conn, buy_song(conn), on)
    v = upsert_version(conn, provider="auto", tab_id=str(chords.id), song_id=chords.id, slot="sheet", kind="auto",
                       rating=0, votes=0, version=1, label=None, url="u", raw={}, now="x")
    keep_file(conn, on.library_dir, song=chords, version_id=v, name="sheet (auto).txt", data=b"x", rank=1)
    update_song(conn, chords.id, status="found", autochords_mtime=chords.audio_mtime)
    text = todo(conn, on)
    assert "## Buy list" not in text and "bandcamp.com" not in text and "qobuz.com" not in text
    section = section_of(text, f"{NO_SHEET} (4)")
    assert "caracole takes the audio from YouTube and works out the chords" in section
    assert "a human sheet found later takes the auto sheet's place" in section
    video = f"[Creep (Radiohead - Topic)](https://www.youtube.com/watch?v={CREEP_ID})"
    lines = {line.split("**")[1]: line for line in section.splitlines() if line.startswith("- **")}
    assert "queued: caracole looks for it on YouTube in the next run" in lines[queued.display]
    assert f"queued, picked {video}" in lines[picked.display]
    assert "the last try failed (HTTP Error 502: Bad Gateway)" in lines[picked.display]
    assert f"audio downloaded from {video}: auto-chords works out the chords next" in lines[downloaded.display]
    assert f"chords done, from {video}: [auto sheet](Radiohead/Creep/sheet%20%28auto%29.txt)" in lines[chords.display]
    for line in lines.values():  # what to check first is still there
        assert "check first: [Chordify]" in line and "[Songsterr]" in line and "[YouTube]" in line
    assert '"Artist - Title" = "https://www.youtube.com/watch?v=…"' in section  # how to correct a video
    from caracole.report import todo_count

    assert todo_count(f"## {NO_SHEET} (4)\n") == 0  # caracole does all of it


def test_songs_youtube_has_nothing_for_need_you(conn, cfg, tmp_path, monkeypatch):
    from helpers.fake_ytdlp import route_on

    from caracole.overrides import Overrides

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    missing = youtube_record(conn, buy_song(conn), video=None, source=None, missing_at="2026-10-18T03:30:00Z")
    unusable = youtube_record(conn, buy_song(conn, "Radiohead", "Airbag"), video=None, source=None,
                              unusable=OTHER_ID, unusable_reason="Private video")
    declined = buy_song(conn, "Radiohead", "Let Down")
    o = Overrides(youtube={unusable.key: OTHER_ID, declined.key: None})
    text = todo(conn, on, o)
    section = section_of(text, f"{NOTHING} (3)")
    lines = {line.split("**")[1]: line for line in section.splitlines() if line.startswith("- **")}
    assert "YouTube's search found no video that fits (asked again from 17 Nov)" in lines[missing.display]
    assert (f"the video under `[youtube]`, [https://www.youtube.com/watch?v={OTHER_ID}]"
            f"(https://www.youtube.com/watch?v={OTHER_ID}), can't be downloaded: Private video") in lines[unusable.display]
    assert "you turned YouTube down for it" in lines[declined.display]
    assert "bandcamp.com" in lines[declined.display] and "bandcamp.com" not in lines[missing.display]
    # The lines to paste: one for a song with no entry, the one to put in place of an entry it has.
    assert '"Radiohead - Creep" = "https://www.youtube.com/watch?v=…"  # under [youtube]' in section
    assert ('"Radiohead - Airbag" = "https://www.youtube.com/watch?v=…"  # in place of the song\'s line under '
            '[youtube]') in section
    from caracole.report import todo_count

    assert todo_count(f"## {NOTHING} (3)\n") == 3


def test_a_pasted_video_that_cant_be_had_for_a_song_with_audio_from_youtube_needs_you(conn, cfg, tmp_path,
                                                                                      monkeypatch):
    from helpers.fake_ytdlp import route_on

    from caracole.overrides import Overrides

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    s = youtube_record(conn, buy_song(conn), on, unusable=OTHER_ID, unusable_reason="Private video")
    text = todo(conn, on, Overrides(youtube={s.key: OTHER_ID}))
    assert f"{NO_SHEET} (" not in text
    section = section_of(text, f"{NOTHING} (1)")
    (line,) = [line for line in section.splitlines() if line.startswith("- **")]
    assert (f"the video under `[youtube]`, [https://www.youtube.com/watch?v={OTHER_ID}]"
            f"(https://www.youtube.com/watch?v={OTHER_ID}), can't be downloaded: Private video") in line
    assert f"its audio is still that of [Creep (Radiohead - Topic)](https://www.youtube.com/watch?v={CREEP_ID})" in line
    assert ('"Radiohead - Creep" = "https://www.youtube.com/watch?v=…"  # in place of the song\'s line under '
            '[youtube]') in section


def test_while_youtube_blocks_caracole_its_songs_say_so(conn, cfg, tmp_path, monkeypatch):
    from helpers.fake_ytdlp import route_on

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    buy_song(conn)
    record_block(conn, "youtube", NOW, "youtube: Sign in to confirm you're not a bot")
    section = section_of(todo(conn, on), f"{NO_SHEET} (1)")
    assert "waiting: YouTube is blocking caracole, so it asks again after 2026-10-19 05:41 UTC" in section


def test_youtube_audio_auto_chords_cant_read_is_named_by_its_video(conn, cfg, tmp_path, monkeypatch):
    from helpers.fake_ytdlp import route_on

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    s = youtube_record(conn, buy_song(conn), on)
    kv_set_json(conn, "autochords:status", {"at": "2026-10-18T04:12:00Z", "generated": 0, "skipped": 0, "failed": [
        {"song": s.display, "error": "RuntimeError: Failed to decode", "audio": s.audio_path}]})
    section = section_of(todo(conn, on), f"{AUTOCHORDS[3:]} (1)")
    assert (f"- **Radiohead - Creep**: the audio of [Creep (Radiohead - Topic)](https://www.youtube.com/watch?v="
            f"{CREEP_ID}) · RuntimeError: Failed to decode") in section
    assert str(on.cache_dir) not in section
    assert "paste another video's address under `[youtube]`" in section


def test_the_inbox_section_says_how_a_score_is_named(conn, cfg):
    inbox = cfg.library_dir / "_inbox"
    inbox.mkdir(parents=True)
    (inbox / "score.mscz").write_bytes(b"PK")
    section = section_of(todo(conn, cfg), "Inbox: files caracole couldn't place")
    assert "a score (.mscz, .mxl, .musicxml, .pdf, .mid, .midi) as `Artist - Title.mscz`" in section


def test_the_inbox_section_says_how_a_guitar_pro_file_is_named_for_any_song(conn, cfg):
    inbox = cfg.library_dir / "_inbox"
    inbox.mkdir(parents=True)
    (inbox / "tab.gp5").write_bytes(b"GP")
    section = section_of(todo(conn, cfg), "Inbox: files caracole couldn't place")
    assert ("a Guitar Pro or Power Tab file (.gp3, .gp4, .gp5, .gpx, .gp, .ptb) as `Artist - Title.gp5`, for any "
            "song, as its guitar-N") in section
    assert "Guitar Pro pages to click" not in section


def _directory(conn, letters, artists=()):
    """UG's artist directory with these listings read whole (ug/directory.py), and these artists (id, name, slug)."""
    from caracole.ug import directory
    from caracole.ug.bands import LETTERS, ListedArtist, ListingPage

    for letter in letters:
        listed = tuple(ListedArtist(i, name, slug, directory.page_address(i, slug), 9, None)
                       for i, name, slug in artists if directory.letter_of(name) == letter)
        directory.store_page(conn, ListingPage(letter, 1, 1, len(listed), listed), seen_at="2026-10-18T03:00:00Z",
                             started="2026-10-18T03:00:00Z", now=NOW)
    assert set(letters) <= set(LETTERS)


def test_artists_to_find_lists_only_those_whose_listing_ugs_directory_hasnt_read_whole(conn, cfg):
    covers_only(conn, "Maná", "Rayando el Sol", "ana-gabriel", "pablo-alboran")
    pereza = add_song(conn, "Pereza", "Princesas")
    update_song(conn, pereza.id, match_decision="not_found")
    assert "**Pereza** (1 song)" in todo(conn, cfg)
    _directory(conn, ["p"])  # P read whole: UG lists no Pereza, nothing to find; M, Maná's, not read yet
    text = todo(conn, cfg)
    assert "## Artists to find on Ultimate Guitar (1)" in text and "**Maná** (1 song)" in text
    assert "**Pereza**" not in text


def test_once_every_listing_is_read_the_section_goes_and_a_review_says_ug_lists_no_such_artist(conn, cfg):
    from caracole.ug.bands import LETTERS

    covers_only(conn, "Maná", "Rayando el Sol", "ana-gabriel", "pablo-alboran")
    _directory(conn, LETTERS)
    text = todo(conn, cfg)
    assert "## Artists to find" not in text
    item = review_item(text, "Maná - Rayando el Sol")
    assert "UG's artist listings, read whole, name no Maná" in item and "find the artist's page" not in item


def test_an_artist_the_directory_names_is_looked_for_on_their_page(conn, cfg):
    from caracole.ug.fetch import songs_to_fetch

    s = covers_only(conn, "Maná", "Rayando el Sol", "ana-gabriel", "pablo-alboran")
    _directory(conn, ["m"], [(7004, "Maná", "")])
    assert [x.id for x in songs_to_fetch(conn, Overrides(), NOW)] == [s.id]
    text = todo(conn, cfg)
    assert "## Artists to find" not in text
    assert "caracole looks for it on Maná's UG page in the next run" in review_item(text, "Maná - Rayando el Sol")


def test_the_todo_page_lists_the_songs_whose_hearing_failed_at_night(conn, cfg, tmp_path):
    # The nightly run passes over them for 30 days, or until their file changes, so that the others are heard.
    from test_autochords_transcript import youtube_song

    from caracole.autochords.transcript import note_hearing_failed
    from caracole.stamps import stamp

    s = youtube_song(conn, tmp_path, "Nick Cani", "Vikingos veganos")
    note_hearing_failed(conn, s, stamp(NOW), "the separator can't run here (its vocals are 3.5 s shorter)")
    text = todo(conn, cfg)
    assert f"## {WORDS_UNHEARD} (1)\n" in text
    section = section_of(text, WORDS_UNHEARD)
    assert ("- **Nick Cani - Vikingos veganos**: its hearing failed · the separator can't run here (its vocals are "
            "3.5 s shorter)") in section
    assert "30 days or until their file changes" in section
    other = Path(s.audio_path).with_name("other.m4a")
    other.write_bytes(b"another video's audio")
    update_song(conn, s.id, audio_path=str(other), audio_mtime=other.stat().st_mtime)  # a new file: tried again
    assert WORDS_UNHEARD not in todo(conn, cfg)


def test_the_songs_the_last_auto_chords_run_remeasured_are_named(conn, cfg):
    from caracole.todo import REMEASURED_TITLE

    kv_set_json(conn, "autochords:status", {"at": "2026-11-26T04:12:00Z", "generated": 2, "skipped": 0, "failed": [],
                                            "remeasured": ["Ana - Luna", "A_B - Mar"]})
    text = todo(conn, cfg)
    section = text.split(f"## {REMEASURED_TITLE} (2)\n", 1)[1].split("\n## ", 1)[0]
    assert "counts their frames now" in section and "Nothing to do." in section
    assert "- **Ana - Luna**" in section and r"- **A\_B - Mar**" in section

    for record in ({"at": "2026-11-27T04:12:00Z", "generated": 0, "skipped": 2, "failed": []},  # the next run's
                   {"remeasured": "Ana - Luna"}, {"remeasured": [None, 3]}):
        kv_set_json(conn, "autochords:status", record)
        assert REMEASURED_TITLE not in todo(conn, cfg), record


def test_a_sheet_another_caracole_made_beside_youtubes_audio_is_said_made_there(conn, cfg, tmp_path, monkeypatch):
    # Its chords came from the other caracole's audio, never from this side's video: the page says where it was made.
    from helpers.fake_ytdlp import route_on

    from caracole.versions import upsert_version

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    there = youtube_record(conn, buy_song(conn), on)
    v = upsert_version(conn, provider="auto", tab_id="42", song_id=there.id, slot="sheet", kind="auto", rating=0,
                       votes=0, version=1, label=None, url="u", raw={"made_on": "phone", "made_by": "0f1e2d3c4b5a6978"},
                       now="x")
    keep_file(conn, on.library_dir, song=there, version_id=v, name="sheet (auto).txt", data=b"x", rank=1)
    update_song(conn, there.id, status="found")  # a take writes no autochords_mtime
    section = section_of(todo(conn, on), f"{NO_SHEET} (1)")
    line = next(line for line in section.splitlines() if line.startswith("- **"))
    assert ("chords done on your other caracole, from its audio: [auto sheet](Radiohead/Creep/sheet%20%28auto%29.txt)"
            in line)
    assert "chords done, from [" not in line
