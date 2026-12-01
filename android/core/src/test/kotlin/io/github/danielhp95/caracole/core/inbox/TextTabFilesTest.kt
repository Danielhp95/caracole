package io.github.danielhp95.caracole.core.inbox

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.testing.TestDb
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

/** inbox.text_tab_files on the phone: the text tabs a song keeps, as test_web_guitar.py has them. */
class TextTabFilesTest {
    @get:Rule val tmp = TemporaryFolder()

    private fun song(db: Db, title: String): Long {
        db.execute("INSERT INTO songs (key, artist, title, artists, added_at, created_at, updated_at) " +
                       "VALUES (?, 'Eagles', ?, '[\"Eagles\"]', '2026-11-01T00:00:00Z', '2026-11-01T00:00:00Z', " +
                       "'2026-11-01T00:00:00Z')", "eagles/$title", title)
        return db.lastRowid()
    }

    private fun keep(db: Db, songId: Long, name: String, kind: String) {
        db.execute("INSERT INTO versions (provider, tab_id, song_id, slot, kind, rating, votes, version, url, raw, " +
                       "fetched_at) VALUES ('inbox', ?, ?, 'guitar', ?, 0, 0, 1, '', '{}', '2026-11-01T00:00:00Z')",
                   "$songId/$name", songId, kind)
        val version = db.lastRowid()
        db.execute("INSERT INTO files (version_id, song_id, name, path, sha256, kept_rank, created_at) " +
                       "VALUES (?, ?, ?, ?, 'x', 1, '2026-11-01T00:00:00Z')", version, songId, name, "Eagles/$songId/$name")
    }

    @Test
    fun aSongsTextTabsAreUgsTabAndGametabsTabsByTheirVersionsKindTabFirstThenNumber() =
        TestDb.fresh(tmp.root).use { database ->
            database.writeBlocking { db ->
                val one = song(db, "one")
                val other = song(db, "other")
                keep(db, one, "gametab-10.txt", "gametab")
                keep(db, one, "gametab-2.txt", "gametab")
                keep(db, one, "tab.txt", "tabs")
                keep(db, other, "tab.txt", "chords") // another kind's
                keep(db, other, "gametab-x.txt", "gametab") // no number
                keep(db, other, "Tab.txt", "tabs") // another name
                val files = TextTabFiles.of(db)
                assertEquals(listOf("tab.txt", "gametab-2.txt", "gametab-10.txt"), files.map { it.name })
                assertEquals(listOf("Guitar tab", "Game music tab 2", "Game music tab 10"), files.map { it.label })
                assertEquals(listOf("gametab-2.txt"),
                             TextTabFiles.of(db, path = "Eagles/$one/gametab-2.txt").map { it.name })
                assertEquals(emptyList<TextTabFile>(), TextTabFiles.of(db, songId = other))
            }
        }
}
