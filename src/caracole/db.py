"""The SQLite file: schema, migrations and a small key-value table.

Tables (plan §5, plus ``kv``):

- ``songs``: what you want to learn, and where each song stands.
- ``ug_index``: the local Ultimate Guitar index, built from sitemaps.
- ``gtptabs_index``: the pages gtptabs.com's sitemaps list, its artists and songs (schema 2).
- ``removed``: the songs ``caracole remove`` took out, which no source brings back
  until you ask for them again (schema 4).
- ``ug_keys`` and ``ug_keys_fts``: every key of ``ug_index``, with a trigram index for
  substring search (schema 5, ug/key_search.py).
- ``lacuerda_index``: LaCuerda's artists, from its listings, and the songs of the artist
  pages caracole has read (schema 6, lacuerda_index.py).
- ``ug_artist_tabs``: the tabs UG's artist pages listed when caracole read them, bare ids
  with their names, for searches (schema 7, ug/artist_tabs.py).
- ``ug_artists``, ``ug_artists_fts`` and ``ug_artist_words``: every artist key of ``ug_index``,
  indexed by its words, and those words with how many artists hold each, for searches by a
  word of an artist's name and by a close spelling of one (schema 8, search.py).
- ``harptabs_index``: the tab and artist pages harptabs.com's sitemap lists (schema 10,
  harptabs_fetch.py).
- ``harptabs_artists`` and ``harptabs_artist_tabs``: the artist pages of harptabs.com caracole read, and the
  tabs each listed, for searches (schema 11, harptabs_index.py).
- ``ug_index_fts`` and ``ug_key_words``: every row of ``ug_index`` by the words of its keys, and every
  word of its keys once, for the close spellings of a title (schema 12, search.py).
- ``gametabs_index``: the game and tab pages gametabs.net's sitemaps list; ``gametabs_games`` and
  ``gametabs_game_tabs``: the game pages caracole read, and the tabs each listed, with their composers and
  instruments (schema 13, gametabs_fetch.py, gametabs_index.py).
- ``ug_directory``: every artist UG's letter listings name, with their page's address, their tabs, and when caracole
  last saw them there and read their page; their keys join ``ug_artists``, so a word of their names is one of the
  artist vocabulary's (schema 16, ug/directory.py).
- ``ireal_index``: the threads iReal Pro's forum's sitemaps list; ``ireal_threads`` and ``ireal_charts``: the thread
  pages caracole read, and the charts each held, with their titles and composers (schema 17, ireal_fetch.py,
  ireal_index.py).
- Schema 18 dropped ``musescore_index`` (schema 3) and MuseScore's kv records: the owner dropped MuseScore on
  2026-12-10.
- ``versions``: every sheet or tab version seen for a song, and the version of each Guitar Pro
  file or score it keeps (gtptabs.com's, your inbox's).
- ``files``: files kept in the library, with their SHA-256.
- ``events``: one row per network request.
- ``kv``: small state such as provider cooldowns, sitemap validators and learned
  artist page URLs.

An upgrade of a database caracole made before says so as it begins, and so does a
connection that waits for another caracole's: on the progress log (``caracole.progress``,
which the journal and -v show, -q not: logs.py ``JOURNAL_INFO``).
"""

from __future__ import annotations

import fcntl
import json
import logging
import os
import secrets
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
_said = logging.getLogger("caracole.progress")  # an upgrade's lines, where long work says what it does

SCHEMA_VERSION = 18

_SCHEMA_V1 = """
CREATE TABLE IF NOT EXISTS songs (
  id INTEGER PRIMARY KEY,
  key TEXT NOT NULL UNIQUE,
  artist TEXT NOT NULL,
  title TEXT NOT NULL,
  artists TEXT NOT NULL,
  album TEXT,
  duration_ms INTEGER,
  isrc TEXT,
  source_ids TEXT NOT NULL DEFAULT '{}',
  added_at TEXT NOT NULL,
  variant TEXT,
  status TEXT NOT NULL DEFAULT 'wanted' CHECK (status IN ('wanted', 'found', 'ignored')),
  review INTEGER NOT NULL DEFAULT 0,
  match_decision TEXT,
  match_step TEXT,
  match_score REAL,
  match_artist_key TEXT,
  match_song_key TEXT,
  match_candidates TEXT NOT NULL DEFAULT '[]',
  matched_at TEXT,
  ug_dirty INTEGER NOT NULL DEFAULT 1,
  ug_checked_at TEXT,
  lyrics_status TEXT NOT NULL DEFAULT 'pending'
    CHECK (lyrics_status IN ('pending', 'found', 'missing', 'instrumental')),
  lyrics_json TEXT,
  lyrics_at TEXT,
  lacuerda_checked_at TEXT,
  audio_path TEXT,
  audio_mtime REAL,
  autochords_mtime REAL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS songs_added ON songs(added_at);

CREATE TABLE IF NOT EXISTS ug_index (
  tab_id INTEGER PRIMARY KEY,
  artist_key TEXT NOT NULL,
  song_key TEXT NOT NULL,
  type TEXT NOT NULL,
  sitemap TEXT NOT NULL,
  first_seen TEXT NOT NULL,
  path TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ug_index_artist ON ug_index(artist_key, song_key);
CREATE INDEX IF NOT EXISTS ug_index_song ON ug_index(song_key);

CREATE TABLE IF NOT EXISTS versions (
  id INTEGER PRIMARY KEY,
  provider TEXT NOT NULL,
  tab_id TEXT NOT NULL,
  song_id INTEGER NOT NULL REFERENCES songs(id) ON DELETE CASCADE,
  slot TEXT NOT NULL CHECK (slot IN ('sheet', 'guitar')),
  kind TEXT NOT NULL,
  rating REAL NOT NULL DEFAULT 0,
  votes INTEGER NOT NULL DEFAULT 0,
  version INTEGER NOT NULL DEFAULT 1,
  label TEXT,
  coverage REAL,
  url TEXT NOT NULL,
  raw TEXT NOT NULL DEFAULT '{}',
  fetched_at TEXT NOT NULL,
  pick_rank INTEGER,
  gone INTEGER NOT NULL DEFAULT 0,
  UNIQUE (provider, tab_id, song_id)
);
CREATE INDEX IF NOT EXISTS versions_song ON versions(song_id, slot);

CREATE TABLE IF NOT EXISTS files (
  id INTEGER PRIMARY KEY,
  version_id INTEGER NOT NULL REFERENCES versions(id) ON DELETE CASCADE,
  song_id INTEGER NOT NULL REFERENCES songs(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  path TEXT NOT NULL UNIQUE,
  sha256 TEXT NOT NULL,
  kept_rank INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (song_id, name)
);

CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY,
  run TEXT NOT NULL,
  at TEXT NOT NULL,
  provider TEXT NOT NULL,
  url TEXT,
  status INTEGER,
  decision TEXT NOT NULL,
  message TEXT
);
CREATE INDEX IF NOT EXISTS events_run ON events(run);

CREATE TABLE IF NOT EXISTS kv (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""

# gtptabs.com's sitemaps, read by gtptabs_fetch.py: one row per artist or song page, keyed
# by its path ("tabs/2/blur/song-2-2.html"). An artist page has no title: '' in both title
# columns. base_key is title_key without a trailing version number ("song-2" for "song-2-2").
_SCHEMA_V2 = """
CREATE TABLE IF NOT EXISTS gtptabs_index (
  path TEXT PRIMARY KEY,
  artist_path TEXT NOT NULL,
  artist_key TEXT NOT NULL,
  title_key TEXT NOT NULL,
  base_key TEXT NOT NULL,
  sitemap TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS gtptabs_index_artist ON gtptabs_index(artist_key);
CREATE INDEX IF NOT EXISTS gtptabs_index_sitemap ON gtptabs_index(sitemap);
"""

# MuseScore's song sitemaps (dropped at schema 18): one row per song page, keyed by
# MuseScore's id, the number ending its path ("song/wonderwall-1524"). The sitemaps name
# the title alone, so title_key is all there is to match on.
_SCHEMA_V3 = """
CREATE TABLE IF NOT EXISTS musescore_index (
  page_id INTEGER PRIMARY KEY,
  path TEXT NOT NULL,
  title_key TEXT NOT NULL,
  sitemap TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS musescore_index_title ON musescore_index(title_key);
CREATE INDEX IF NOT EXISTS musescore_index_sitemap ON musescore_index(sitemap);
"""

# The songs `caracole remove` took out (removal.py): one row per song, under the identity key
# it had, with its display artist and title (to re-key it, as songs are re-keyed) and the
# source ids it had then, as songs.source_ids holds them. songs.upsert_song brings none of them
# back but for a wanted.txt line.
_SCHEMA_V4 = """
CREATE TABLE IF NOT EXISTS removed (
  key TEXT PRIMARY KEY,
  artist TEXT NOT NULL,
  title TEXT NOT NULL,
  source_ids TEXT NOT NULL DEFAULT '{}',
  removed_at TEXT NOT NULL
);
"""

# Search as you type (caracole serve's lookup, caracole search): a trigram index over the
# distinct keys of ug_index, artist and song keys alike, so that a LIKE '%…%' pattern of three
# letters or more reads the index instead of 1.6 million rows twice (ug/key_search.py). The
# keys follow every row inserted or re-keyed; a key no row has any longer stays, matching
# nothing (schema 9 took out those there were then). detail=none: LIKE needs no positions,
# and the index is a third the size. The triggers test for the key first: an upsert's
# conflict handling would override OR IGNORE.
_SCHEMA_V5 = """
CREATE TABLE IF NOT EXISTS ug_keys (
  id INTEGER PRIMARY KEY,
  key TEXT NOT NULL UNIQUE
);
CREATE VIRTUAL TABLE IF NOT EXISTS ug_keys_fts USING fts5(
  key, content='ug_keys', content_rowid='id', tokenize='trigram', detail='none'
);
CREATE TRIGGER IF NOT EXISTS ug_keys_indexed AFTER INSERT ON ug_keys BEGIN
  INSERT INTO ug_keys_fts(rowid, key) VALUES (new.id, new.key);
END;
CREATE TRIGGER IF NOT EXISTS ug_index_keys_added AFTER INSERT ON ug_index BEGIN
  INSERT INTO ug_keys(key) SELECT new.artist_key WHERE NOT EXISTS (SELECT 1 FROM ug_keys WHERE key = new.artist_key);
  INSERT INTO ug_keys(key) SELECT new.song_key WHERE NOT EXISTS (SELECT 1 FROM ug_keys WHERE key = new.song_key);
END;
CREATE TRIGGER IF NOT EXISTS ug_index_keys_changed AFTER UPDATE OF artist_key, song_key ON ug_index
WHEN new.artist_key IS NOT old.artist_key OR new.song_key IS NOT old.song_key BEGIN
  INSERT INTO ug_keys(key) SELECT new.artist_key WHERE NOT EXISTS (SELECT 1 FROM ug_keys WHERE key = new.artist_key);
  INSERT INTO ug_keys(key) SELECT new.song_key WHERE NOT EXISTS (SELECT 1 FROM ug_keys WHERE key = new.song_key);
END;
INSERT OR IGNORE INTO ug_keys(key) SELECT artist_key FROM ug_index UNION SELECT song_key FROM ug_index;
CREATE INDEX IF NOT EXISTS events_provider_at ON events(provider, at);
"""

# LaCuerda's artist index, read by lacuerda_index.py. A row per artist of its listings, keyed
# by the path of their page ("estopa/"), and per song of an artist page caracole read
# ("estopa/como_camaron"); an artist's row has no title: '' in both title columns. The names
# are LaCuerda's, the keys their identity keys (Chinese in pinyin), made again from the names
# when caracole's keys change. songs: the songs an artist's listing counts; versions: a
# song's lcd letters, one per version; acordes: its best Letra y Acordes version, 0 for none;
# popular: its place in its artist page's order of popularity, 0 first. page: the listing
# page ("tabs/e/index0.html") or the artist page ("estopa/") the row was read from.
_SCHEMA_V6 = """
CREATE TABLE IF NOT EXISTS lacuerda_index (
  path TEXT PRIMARY KEY,
  artist_slug TEXT NOT NULL,
  artist TEXT NOT NULL,
  artist_key TEXT NOT NULL,
  title TEXT NOT NULL DEFAULT '',
  title_key TEXT NOT NULL DEFAULT '',
  songs INTEGER NOT NULL DEFAULT 0,
  versions TEXT NOT NULL DEFAULT '',
  acordes INTEGER NOT NULL DEFAULT 0,
  popular INTEGER,
  page TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS lacuerda_index_artist ON lacuerda_index(artist_key);
CREATE INDEX IF NOT EXISTS lacuerda_index_slug ON lacuerda_index(artist_slug);
CREATE INDEX IF NOT EXISTS lacuerda_index_page ON lacuerda_index(page);
"""

# The tabs UG's artist pages listed when caracole last read them (ug/artist_tabs.py), for searches: the
# sitemaps list bare-id tabs without names. A row per tab of each artist page, under the page's address
# (page: "https://www.ultimate-guitar.com/artist/634073"), with the names UG writes ("Song Dongye (宋冬野)",
# "斑马 斑马 Banma Banma Zebra Zebra"), caracole's kind (type, as ug_index has it), its part or "acoustic"
# (label), its rating, votes and page (url). artist_key and song_key file it under ug_index's keys where
# ug_index lists a tab of the page or of the song, else under the names' slug keys; artist_forms and
# title_forms are the names' forms (normalize.name_forms, Chinese in pinyin too), space-separated, for the
# scores, and forms every one of them hyphenated and written together, for the prefilter's LIKE; forms
# are for comparing, never a song's key. All five are made again from the names when caracole's keys change. read_at: when UG gave the list (a cached
# copy's own time).
_SCHEMA_V7 = """
CREATE TABLE IF NOT EXISTS ug_artist_tabs (
  page TEXT NOT NULL,
  tab_id INTEGER NOT NULL,
  type TEXT NOT NULL,
  artist TEXT NOT NULL,
  title TEXT NOT NULL,
  label TEXT,
  rating REAL NOT NULL DEFAULT 0,
  votes INTEGER NOT NULL DEFAULT 0,
  url TEXT NOT NULL,
  artist_key TEXT NOT NULL,
  song_key TEXT NOT NULL,
  artist_forms TEXT NOT NULL,
  title_forms TEXT NOT NULL,
  forms TEXT NOT NULL,
  read_at TEXT NOT NULL,
  PRIMARY KEY (page, tab_id)
);
CREATE INDEX IF NOT EXISTS ug_artist_tabs_song ON ug_artist_tabs(artist_key, song_key);
CREATE INDEX IF NOT EXISTS ug_artist_tabs_tab ON ug_artist_tabs(tab_id);
"""

# The triggers that keep ug_artists to the artist keys of ug_index: a key comes with its first row, inserted or
# re-keyed, and goes with its last, deleted or re-keyed, out of the word index too. Schema 9 makes them again: the
# first caracole with schema 8 made neither delete trigger, nor the re-key's delete.
_ARTIST_TRIGGERS = """
CREATE TRIGGER IF NOT EXISTS ug_artists_indexed AFTER INSERT ON ug_artists BEGIN
  INSERT INTO ug_artists_fts(rowid, artist_key) VALUES (new.id, new.artist_key);
END;
CREATE TRIGGER IF NOT EXISTS ug_artists_unindexed AFTER DELETE ON ug_artists BEGIN
  INSERT INTO ug_artists_fts(ug_artists_fts, rowid, artist_key) VALUES ('delete', old.id, old.artist_key);
END;
CREATE TRIGGER IF NOT EXISTS ug_index_artist_gone AFTER DELETE ON ug_index
WHEN NOT EXISTS (SELECT 1 FROM ug_index WHERE artist_key = old.artist_key) BEGIN
  DELETE FROM ug_artists WHERE artist_key = old.artist_key;
END;
CREATE TRIGGER IF NOT EXISTS ug_index_artist_added AFTER INSERT ON ug_index BEGIN
  INSERT INTO ug_artists(artist_key) SELECT new.artist_key
  WHERE NOT EXISTS (SELECT 1 FROM ug_artists WHERE artist_key = new.artist_key);
END;
CREATE TRIGGER IF NOT EXISTS ug_index_artist_changed AFTER UPDATE OF artist_key ON ug_index
WHEN new.artist_key IS NOT old.artist_key BEGIN
  INSERT INTO ug_artists(artist_key) SELECT new.artist_key
  WHERE NOT EXISTS (SELECT 1 FROM ug_artists WHERE artist_key = new.artist_key);
  DELETE FROM ug_artists WHERE artist_key = old.artist_key
  AND NOT EXISTS (SELECT 1 FROM ug_index WHERE artist_key = old.artist_key);
END;
"""

# Search by artist (search.py): every artist key of ug_index once, indexed word by word (unicode61 splits a key at
# its hyphens), so that a word of an artist's name finds them ("skynyrd": lynyrd-skynyrd) without reading 1.6 million
# rows, and ug_artist_words, the index's vocabulary (each word with how many artists' keys hold it, ``doc``), which
# says how common a word is and holds the words a close spelling is looked for among. The keys follow every row
# inserted, re-keyed or deleted (``_ARTIST_TRIGGERS``): a key goes with the last row that has it (a tab closed, a
# sitemap parsed again under new keys), so no artist gone counts toward how common a word is.
_SCHEMA_V8 = """
CREATE TABLE IF NOT EXISTS ug_artists (
  id INTEGER PRIMARY KEY,
  artist_key TEXT NOT NULL UNIQUE
);
CREATE VIRTUAL TABLE IF NOT EXISTS ug_artists_fts USING fts5(
  artist_key, content='ug_artists', content_rowid='id', tokenize='unicode61', detail='none'
);
CREATE VIRTUAL TABLE IF NOT EXISTS ug_artist_words USING fts5vocab(ug_artists_fts, row);
""" + _ARTIST_TRIGGERS + """
INSERT OR IGNORE INTO ug_artists(artist_key) SELECT DISTINCT artist_key FROM ug_index ORDER BY artist_key;
"""

# caracole uses no Guitar Pro or Power Tab file of Ultimate Guitar's: its versions of them go, and so do the artist
# pages' tabs and the index's rows of those types, which a parse no longer stores (ug/sitemap.py KEEP_TYPES). A file
# an older caracole filed from _inbox/ under such a version (the song's pick on UG) is the song's inbox file now,
# under its version of the file's kind, as inbox.py files one. The artist triggers are made again first, so that an
# artist with no other row leaves ug_artists, and so is every artist an earlier delete left there; the substring
# index loses the keys no row has (a quarter of a million rows gone would leave a common word's budget of keys,
# ug/key_search.py KEYS_PER_PATTERN, spent on them; it has no delete trigger, so they go here). A song's record is
# its wanted.txt line's word (songs.upsert_song): the copy of each line's word an older caracole kept in kv, to
# arbitrate between sources, goes, and so does what Spotify left: its ids among a song's or a removed song's sources,
# and its rows in kv. Every info.json, which writes out a song's sources and picks, is then written again once
# (keys.refresh_info_keys).
_SCHEMA_V9 = """
DROP TRIGGER IF EXISTS ug_index_artist_changed;
""" + _ARTIST_TRIGGERS + """
INSERT OR IGNORE INTO versions (provider, tab_id, song_id, slot, kind, url, fetched_at)
SELECT DISTINCT 'inbox', kind, song_id, 'guitar', kind, '', strftime('%Y-%m-%dT%H:%M:%SZ', 'now') FROM (
  SELECT f.song_id, CASE WHEN f.name LIKE '%.ptb' THEN 'power' ELSE 'guitar-pro' END AS kind
  FROM files f JOIN versions v ON v.id = f.version_id
  WHERE v.provider = 'ug' AND v.kind IN ('guitar-pro', 'power')
);
UPDATE files SET version_id = (
  SELECT id FROM versions WHERE provider = 'inbox' AND song_id = files.song_id
  AND tab_id = CASE WHEN files.name LIKE '%.ptb' THEN 'power' ELSE 'guitar-pro' END
) WHERE version_id IN (SELECT id FROM versions WHERE provider = 'ug' AND kind IN ('guitar-pro', 'power'));
DELETE FROM versions WHERE provider = 'ug' AND kind IN ('guitar-pro', 'power');
DELETE FROM ug_artist_tabs WHERE type IN ('guitar-pro', 'power');
DELETE FROM ug_index WHERE type IN ('guitar-pro', 'power');
DELETE FROM ug_artists WHERE NOT EXISTS (SELECT 1 FROM ug_index WHERE artist_key = ug_artists.artist_key);
INSERT INTO ug_keys_fts(ug_keys_fts, rowid, key) SELECT 'delete', id, key FROM ug_keys
WHERE NOT EXISTS (SELECT 1 FROM ug_index WHERE artist_key = ug_keys.key)
AND NOT EXISTS (SELECT 1 FROM ug_index WHERE song_key = ug_keys.key);
DELETE FROM ug_keys WHERE NOT EXISTS (SELECT 1 FROM ug_index WHERE artist_key = ug_keys.key)
AND NOT EXISTS (SELECT 1 FROM ug_index WHERE song_key = ug_keys.key);
DELETE FROM kv WHERE substr(key, 1, 13) = 'songs:fields:';
UPDATE songs SET source_ids = json_remove(source_ids, '$.spotify')
WHERE CASE WHEN json_valid(source_ids) THEN json_type(source_ids, '$.spotify') END IS NOT NULL;
UPDATE removed SET source_ids = json_remove(source_ids, '$.spotify')
WHERE CASE WHEN json_valid(source_ids) THEN json_type(source_ids, '$.spotify') END IS NOT NULL;
DELETE FROM kv WHERE key IN ('source:spotify', 'spotify:top_tracks', 'spotify:retry_after_until');
DELETE FROM kv WHERE key = 'keys:info_version';
"""

# harptabs.com's one sitemap, read by harptabs_fetch.py: one row per tab or artist page, keyed by its path
# ("tab/25/piano-man", "artist/1178/billy-joel"). kind is 'tab' or 'artist', page_id the site's id, key the title's
# key of a tab (its slug is its title alone) or the name's of an artist.
_SCHEMA_V10 = """
CREATE TABLE IF NOT EXISTS harptabs_index (
  path TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  page_id INTEGER NOT NULL,
  key TEXT NOT NULL,
  sitemap TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS harptabs_index_key ON harptabs_index(kind, key);
CREATE INDEX IF NOT EXISTS harptabs_index_sitemap ON harptabs_index(sitemap);
"""

# harptabs.com's artist pages caracole read (harptabs_index.py): one row a page, by its path ("artist/1178/billy-joel"),
# with the site's id, its slug's key (harptabs_index's key of the artist), the name as the page heads it ("" for a page
# gone, 404), how many tabs it says the artist has, and when it was read; and the tabs it listed (its first 30, the
# most viewed first: place 0, 1, ...), each with its page, its title as the card writes it, the key of the song its
# title names (harptabs.song_key, made again from the title when caracole's keys change), the key (the song's or
# the harp's), the difficulty, the views and the rating it showed.
_SCHEMA_V11 = """
CREATE TABLE IF NOT EXISTS harptabs_artists (
  path TEXT PRIMARY KEY,
  page_id INTEGER NOT NULL,
  key TEXT NOT NULL,
  name TEXT NOT NULL,
  tabs INTEGER NOT NULL DEFAULT 0,
  read_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS harptabs_artists_key ON harptabs_artists(key);
CREATE TABLE IF NOT EXISTS harptabs_artist_tabs (
  artist TEXT NOT NULL,
  tab_id INTEGER NOT NULL,
  path TEXT NOT NULL,
  title TEXT NOT NULL,
  song_key TEXT NOT NULL,
  harp_key TEXT,
  difficulty TEXT,
  views INTEGER NOT NULL DEFAULT 0,
  rating REAL,
  place INTEGER NOT NULL,
  PRIMARY KEY (artist, tab_id)
);
CREATE INDEX IF NOT EXISTS harptabs_artist_tabs_song ON harptabs_artist_tabs(song_key);
CREATE INDEX IF NOT EXISTS harptabs_artist_tabs_tab ON harptabs_artist_tabs(tab_id);
"""

# A key's words as a JSON array, for json_each: a key is words joined by hyphens (ug/sitemap.py), so the hyphens
# become the array's commas; a key that would make no JSON array (a quote in it) gives no word.
_KEY_WORDS = """json_each(CASE WHEN json_valid('["' || replace({key}, '-', '","') || '"]')
  THEN '["' || replace({key}, '-', '","') || '"]' ELSE '[]' END)"""

# Close spellings of a title (search.py ``suggest_titles``): every row of ug_index by the words of its artist key and
# its song key together (ug_index_fts: unicode61 splits a key at its hyphens), so that a title's words, and an artist's
# beside them, find its rows without reading 1.4 million ("hotel" and "california"; "wonderwall" and "oasis"). Its
# content is ug_index's own (content='ug_index'): the index holds the words alone, detail=none and no column sizes,
# about 15 MB on the full index, and follows every row inserted, re-keyed or deleted. And ug_key_words, the words of
# every key ug_keys holds, once each, which a close spelling of a query's word is looked for among (by its first letter
# and its length: a B-tree's range, where the index's vocabulary would count every word's rows). It follows ug_keys,
# which only grows (schema 5): a word no row holds any longer stays and matches nothing, and the table is the words in
# the order they came, so that a reader keeping them (search.py ``_Vocabulary``) reads only those added since. Both are
# made here from the rows the index holds: about 10 s for 1.4 million rows.
_SCHEMA_V12 = """
CREATE VIRTUAL TABLE IF NOT EXISTS ug_index_fts USING fts5(
  artist_key, song_key, content='ug_index', content_rowid='tab_id', tokenize='unicode61', detail='none', columnsize=0
);
CREATE TRIGGER IF NOT EXISTS ug_index_fts_added AFTER INSERT ON ug_index BEGIN
  INSERT INTO ug_index_fts(rowid, artist_key, song_key) VALUES (new.tab_id, new.artist_key, new.song_key);
END;
CREATE TRIGGER IF NOT EXISTS ug_index_fts_gone AFTER DELETE ON ug_index BEGIN
  INSERT INTO ug_index_fts(ug_index_fts, rowid, artist_key, song_key)
  VALUES ('delete', old.tab_id, old.artist_key, old.song_key);
END;
CREATE TRIGGER IF NOT EXISTS ug_index_fts_changed AFTER UPDATE OF artist_key, song_key ON ug_index
WHEN new.artist_key IS NOT old.artist_key OR new.song_key IS NOT old.song_key BEGIN
  INSERT INTO ug_index_fts(ug_index_fts, rowid, artist_key, song_key)
  VALUES ('delete', old.tab_id, old.artist_key, old.song_key);
  INSERT INTO ug_index_fts(rowid, artist_key, song_key) VALUES (new.tab_id, new.artist_key, new.song_key);
END;
INSERT INTO ug_index_fts(ug_index_fts) VALUES ('rebuild');
CREATE TABLE IF NOT EXISTS ug_key_words (
  id INTEGER PRIMARY KEY,
  term TEXT NOT NULL UNIQUE
);
CREATE TRIGGER IF NOT EXISTS ug_keys_words AFTER INSERT ON ug_keys BEGIN
  INSERT OR IGNORE INTO ug_key_words(term) SELECT value FROM """ + _KEY_WORDS.format(key="new.key") + """
  WHERE value != '';
END;
INSERT OR IGNORE INTO ug_key_words(term) SELECT DISTINCT value FROM ug_keys, """ + _KEY_WORDS.format(key="ug_keys.key") + """
WHERE value != '' ORDER BY value;
"""

# gametabs.net, read by gametabs_fetch.py and gametabs_index.py. gametabs_index: its sitemaps, one row per game page
# ("tabs/actraiser", and "tabs/final-fantasy-vii?page=2" for a game's next pages, page its number) or tab page
# ("tabs/actraiser/fillmore"); game the game's slug, slug a tab's own ("" for a game page); key a tab's title's key,
# its slug less the number a repeated title takes ("main-theme-108" is "main-theme"), slug_key its whole slug's (a
# title that ends in a number), both the game's slug's key for a game page. gametabs_games: each game page read (its
# path, as gametabs_index has it), the game's name as it heads it ("" for a page gone), the tabs it says the game has,
# and when; gametabs_game_tabs: the tabs each listed, the track's title and its key, its instruments and composers (JSON
# arrays of the names the card writes), its views and fun rating, in the page's order.
_SCHEMA_V13 = """
CREATE TABLE IF NOT EXISTS gametabs_index (
  path TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  game TEXT NOT NULL,
  slug TEXT NOT NULL,
  page INTEGER NOT NULL,
  key TEXT NOT NULL,
  slug_key TEXT NOT NULL,
  sitemap TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS gametabs_index_key ON gametabs_index(kind, key);
CREATE INDEX IF NOT EXISTS gametabs_index_slug_key ON gametabs_index(kind, slug_key);
CREATE INDEX IF NOT EXISTS gametabs_index_game ON gametabs_index(game, kind);
CREATE INDEX IF NOT EXISTS gametabs_index_sitemap ON gametabs_index(sitemap);
CREATE TABLE IF NOT EXISTS gametabs_games (
  path TEXT PRIMARY KEY,
  game TEXT NOT NULL,
  name TEXT NOT NULL,
  tabs INTEGER NOT NULL DEFAULT 0,
  read_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS gametabs_games_game ON gametabs_games(game);
CREATE TABLE IF NOT EXISTS gametabs_game_tabs (
  page TEXT NOT NULL,
  path TEXT NOT NULL,
  game TEXT NOT NULL,
  title TEXT NOT NULL,
  title_key TEXT NOT NULL,
  instruments TEXT NOT NULL DEFAULT '[]',
  composers TEXT NOT NULL DEFAULT '[]',
  views INTEGER NOT NULL DEFAULT 0,
  rating REAL,
  place INTEGER NOT NULL,
  PRIMARY KEY (page, path)
);
CREATE INDEX IF NOT EXISTS gametabs_game_tabs_title ON gametabs_game_tabs(title_key);
CREATE INDEX IF NOT EXISTS gametabs_game_tabs_path ON gametabs_game_tabs(path);
CREATE INDEX IF NOT EXISTS gametabs_game_tabs_game ON gametabs_game_tabs(game);
"""

# Each script runs in one transaction with its PRAGMA user_version (see _migrate),
# so a script must not BEGIN or COMMIT itself.
# ug_keys_words again, with no conflict clause of its own: an upsert's DO UPDATE (ug/index.py ``upsert_rows``,
# index_transfer.py) aborts on a conflict in any trigger it fires, whatever policy the trigger states, so a tab renamed
# to a new key of a word the table holds failed the statement. The row's words are looked up instead, as ug_index's
# triggers look up ug_keys (schema 5). No row changes.
_SCHEMA_V14 = """
DROP TRIGGER ug_keys_words;
CREATE TRIGGER ug_keys_words AFTER INSERT ON ug_keys BEGIN
  INSERT INTO ug_key_words(term) SELECT DISTINCT value FROM """ + _KEY_WORDS.format(key="new.key") + """
  WHERE value != '' AND NOT EXISTS (SELECT 1 FROM ug_key_words WHERE term = value);
END;
"""

# Each database's id among the caracoles it syncs with (peer_sync.py): made once, here, so that caracole serve, which
# writes no database, answers with one from the start. A database copied whole shares it: ``caracole peer new-id``.
_SCHEMA_V15 = """
INSERT OR IGNORE INTO kv (key, value) VALUES ('sync:id', lower(hex(randomblob(8))));
"""

# UG's artist directory (ug/directory.py, docs/superpowers/specs/2026-11-17-ug-artist-directory-design.md): every
# artist UG's letter listings (/bands/<letter>.htm) name, by UG's id: the name as UG writes it, the slug of their page
# ('' for a bare /artist/{id}, an artist whose name has a letter outside ASCII), the listing that names them ('s',
# '0-9') and their place there when last seen (popularity: 0 the first), the tabs UG counts of every type, when one
# last changed (a stamp, '' for none), the key they are filed under (the index's where their slug is one of its keys,
# else their name's slug key, as ug/artist_tabs.py files a page's tabs), their names' forms hyphenated and written
# together (for the prefilter's LIKE, never a key), and when a listing last showed them (seen_at). read_at, read_tabs
# and read_updated: when caracole last read their page whole ('' for never) and the tabs and update its row had then,
# so that a page is read again only once those moved. Their keys join ug_artists, so that a word of their names is one
# of the artist vocabulary's (ug_artist_words): a key goes from ug_artists only with the last row of ug_index and of
# ug_directory that has it, which the index's two artist triggers now ask too. No trigger states a conflict clause
# (schema 14).
_SCHEMA_V16 = """
CREATE TABLE IF NOT EXISTS ug_directory (
  artist_id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  slug TEXT NOT NULL DEFAULT '',
  letter TEXT NOT NULL,
  place INTEGER NOT NULL DEFAULT 0,
  tabs INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL DEFAULT '',
  artist_key TEXT NOT NULL,
  forms TEXT NOT NULL,
  seen_at TEXT NOT NULL,
  read_at TEXT NOT NULL DEFAULT '',
  read_tabs INTEGER NOT NULL DEFAULT 0,
  read_updated TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ug_directory_key ON ug_directory(artist_key);
CREATE INDEX IF NOT EXISTS ug_directory_letter ON ug_directory(letter, seen_at);
CREATE INDEX IF NOT EXISTS ug_directory_bare ON ug_directory(slug, tabs);
DROP TRIGGER IF EXISTS ug_index_artist_gone;
DROP TRIGGER IF EXISTS ug_index_artist_changed;
CREATE TRIGGER ug_index_artist_gone AFTER DELETE ON ug_index
WHEN NOT EXISTS (SELECT 1 FROM ug_index WHERE artist_key = old.artist_key)
AND NOT EXISTS (SELECT 1 FROM ug_directory WHERE artist_key = old.artist_key) BEGIN
  DELETE FROM ug_artists WHERE artist_key = old.artist_key;
END;
CREATE TRIGGER ug_index_artist_changed AFTER UPDATE OF artist_key ON ug_index
WHEN new.artist_key IS NOT old.artist_key BEGIN
  INSERT INTO ug_artists(artist_key) SELECT new.artist_key
  WHERE NOT EXISTS (SELECT 1 FROM ug_artists WHERE artist_key = new.artist_key);
  DELETE FROM ug_artists WHERE artist_key = old.artist_key
  AND NOT EXISTS (SELECT 1 FROM ug_index WHERE artist_key = old.artist_key)
  AND NOT EXISTS (SELECT 1 FROM ug_directory WHERE artist_key = old.artist_key);
END;
CREATE TRIGGER ug_directory_artist_added AFTER INSERT ON ug_directory BEGIN
  INSERT INTO ug_artists(artist_key) SELECT new.artist_key
  WHERE NOT EXISTS (SELECT 1 FROM ug_artists WHERE artist_key = new.artist_key);
END;
CREATE TRIGGER ug_directory_artist_changed AFTER UPDATE OF artist_key ON ug_directory
WHEN new.artist_key IS NOT old.artist_key BEGIN
  INSERT INTO ug_artists(artist_key) SELECT new.artist_key
  WHERE NOT EXISTS (SELECT 1 FROM ug_artists WHERE artist_key = new.artist_key);
  DELETE FROM ug_artists WHERE artist_key = old.artist_key
  AND NOT EXISTS (SELECT 1 FROM ug_index WHERE artist_key = old.artist_key)
  AND NOT EXISTS (SELECT 1 FROM ug_directory WHERE artist_key = old.artist_key);
END;
CREATE TRIGGER ug_directory_artist_gone AFTER DELETE ON ug_directory
WHEN NOT EXISTS (SELECT 1 FROM ug_index WHERE artist_key = old.artist_key)
AND NOT EXISTS (SELECT 1 FROM ug_directory WHERE artist_key = old.artist_key) BEGIN
  DELETE FROM ug_artists WHERE artist_key = old.artist_key;
END;
"""

# iReal Pro's forum (ireal.py). ireal_index: each thread its sitemaps list, by its path ("threads/<slug>.<id>/"), its
# id, its slug and the slug's key (ireal.slug_key_of), which a title's key begins (site_index.py fills it). ireal_threads:
# each thread page caracole read, its title ('' for a page gone, 404), its forum's path, how many charts it held, and
# when. ireal_charts: each chart those pages hold, by its page, its post's id and its place in the post (from 1), its
# title as the chart writes it and that title's key (ireal.title_key), its composer (last name first) and that name's
# key (normalize.slug_key: a search's words, accents folded), style and key as the app writes them, and the playlist it
# came in ('' for a link of one tune).
_SCHEMA_V17 = """
CREATE TABLE IF NOT EXISTS ireal_index (
  path TEXT PRIMARY KEY,
  thread INTEGER NOT NULL,
  slug TEXT NOT NULL,
  key TEXT NOT NULL,
  sitemap TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ireal_index_key ON ireal_index(key);
CREATE TABLE IF NOT EXISTS ireal_threads (
  path TEXT PRIMARY KEY,
  thread INTEGER NOT NULL,
  title TEXT NOT NULL DEFAULT '',
  forum TEXT NOT NULL DEFAULT '',
  charts INTEGER NOT NULL DEFAULT 0,
  read_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ireal_charts (
  page TEXT NOT NULL,
  post INTEGER NOT NULL,
  place INTEGER NOT NULL,
  title TEXT NOT NULL,
  title_key TEXT NOT NULL,
  composer TEXT NOT NULL DEFAULT '',
  composer_key TEXT NOT NULL DEFAULT '',
  style TEXT NOT NULL DEFAULT '',
  key TEXT NOT NULL DEFAULT '',
  playlist TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (page, post, place)
);
CREATE INDEX IF NOT EXISTS ireal_charts_title ON ireal_charts(title_key);
"""

# MuseScore dropped, the owner's choice of 2026-12-10: its index and the kv records it kept (site_index.py's
# sitemaps and complete_at, its cooldown, its last request's time, its icon's ask). Its events stay, as history.
_SCHEMA_V18 = """
DROP INDEX IF EXISTS musescore_index_title;
DROP INDEX IF EXISTS musescore_index_sitemap;
DROP TABLE IF EXISTS musescore_index;
DELETE FROM kv WHERE key IN ('musescore:sitemaps', 'musescore:index:complete_at', 'provider:musescore',
                             'http:last_request:musescore', 'icon:asked:musescore');
"""

_MIGRATIONS = {1: _SCHEMA_V1, 2: _SCHEMA_V2, 3: _SCHEMA_V3, 4: _SCHEMA_V4, 5: _SCHEMA_V5, 6: _SCHEMA_V6,
               7: _SCHEMA_V7, 8: _SCHEMA_V8, 9: _SCHEMA_V9, 10: _SCHEMA_V10, 11: _SCHEMA_V11, 12: _SCHEMA_V12,
               13: _SCHEMA_V13, 14: _SCHEMA_V14, 15: _SCHEMA_V15,
               16: _SCHEMA_V16, 17: _SCHEMA_V17, 18: _SCHEMA_V18}


class DatabaseTooNew(sqlite3.DatabaseError):
    """The database was migrated by a newer caracole than this one."""


def connect(path: Path) -> sqlite3.Connection:
    """Open (creating if needed) the database, apply migrations, and return it.

    Rows are ``sqlite3.Row``; each statement commits on its own (autocommit mode),
    where ``with conn:`` opens no transaction: writes that apply whole or not at
    all go in a ``savepoint``.

    Each migration applies whole or not at all, after the database is copied to
    ``<name>.v<N>.bak`` (N: the version it's migrated from). One connection
    migrates at a time, of every thread and process (an flock on
    ``<name>.migrating``, the version read again under it): caracole serve opens
    one a request, and the nightly run may start with it, so the others wait for
    it, then find the database migrated. A database newer than this caracole,
    say after a NixOS rollback, raises DatabaseTooNew.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, isolation_level=None, timeout=30)  # SQLite's busy timeout: 30 s
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        # No fsync on each commit: a crash of the machine may lose the last commits, never the
        # database (WAL), and the owner chose the speed.
        conn.execute("PRAGMA synchronous = NORMAL")
        _migrate(conn, path)
    except BaseException:
        conn.close()
        raise
    return conn


def _version(conn: sqlite3.Connection, path: Path) -> int:
    """The database's schema version; DatabaseTooNew for one newer than this caracole."""
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    if current > SCHEMA_VERSION:
        backup = path.with_name(f"{path.name}.v{SCHEMA_VERSION}.bak")
        restore = ""
        if backup.exists():
            restore = f", or restore {backup.name}, the copy saved before it was migrated"
        raise DatabaseTooNew(
            f"{path} is at schema version {current}, but this caracole knows up to {SCHEMA_VERSION}: "
            f"a newer caracole migrated it. Run that caracole{restore}."
        )
    return current


def _migrate(conn: sqlite3.Connection, path: Path) -> None:
    if not any(v > _version(conn, path) for v in _MIGRATIONS):
        return
    # One migrator at a time: flock's lock belongs to the open file, so another thread's open waits too.
    lock = os.open(path.with_name(f"{path.name}.migrating"), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            _said.info("Waiting for another caracole to upgrade the database (%s)…", path)
            fcntl.flock(lock, fcntl.LOCK_EX)
        _migrate_locked(conn, path)
    finally:
        os.close(lock)  # and its lock with it


def _migrate_locked(conn: sqlite3.Connection, path: Path) -> None:
    current = _version(conn, path)  # again: the one before may have migrated it while this one waited
    pending = sorted(v for v in _MIGRATIONS if v > current)
    if current and pending:
        backup = path.with_name(f"{path.name}.v{current}.bak")
        _said.info("Upgrading the database from schema %s to %s (a copy first: %s)…", current, pending[-1],
                   backup.name)
        # Made whole under a name of its own, then put in the older copy's place (VACUUM INTO overwrites nothing).
        partial = path.with_name(f"{backup.name}.{secrets.token_hex(6)}.part")
        try:
            conn.execute("VACUUM INTO ?", (str(partial),))
            os.replace(partial, backup)
        finally:
            partial.unlink(missing_ok=True)
    for version in pending:
        # executescript adds no transaction of its own: without this one, each
        # statement would commit alone and a failure would leave half a migration.
        script = _MIGRATIONS[version]
        try:
            conn.executescript(
                f"BEGIN IMMEDIATE;\n{script}\nPRAGMA user_version = {version};\nCOMMIT;"
            )
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise


@contextmanager
def savepoint(conn: sqlite3.Connection, name: str) -> Iterator[None]:
    """The block's writes, all or none: a transaction of its own, or one nested in the caller's.

    Any exception, a Ctrl-C too, undoes the block and goes on up; a caller's
    savepoint around it can still undo it. ``name`` is a constant identifier.
    """
    conn.execute(f"SAVEPOINT {name}")
    try:
        yield
    except BaseException:
        conn.execute(f"ROLLBACK TO {name}")
        conn.execute(f"RELEASE {name}")
        raise
    conn.execute(f"RELEASE {name}")


def kv_get(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def kv_set(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO kv (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def kv_delete(conn: sqlite3.Connection, key: str) -> None:
    conn.execute("DELETE FROM kv WHERE key = ?", (key,))


def kv_get_json(conn: sqlite3.Connection, key: str, default: Any = None) -> Any:
    value = kv_get(conn, key)
    return json.loads(value) if value is not None else default


def kv_set_json(conn: sqlite3.Connection, key: str, value: Any) -> None:
    kv_set(conn, key, json.dumps(value, ensure_ascii=False))
