package io.github.danielhp95.caracole.viewer.progressions

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.viewer.testing.replays.VersionReplay
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** viewer.progressions answers as progressions.py does: every record of vectors/viewer/progressions.jsonl
 * (VersionReplay); here its kv record on a database: written only when it changed, a record that is no JSON an
 * error, and one a device or an older caracole left odd read as none. */
class ProgressionsTest {
    @get:Rule val folder = TemporaryFolder()

    @Test fun everyRecordIsProgressionsPys() {
        val misses = Misses("progressions")
        VersionReplay.progressions(misses)
        misses.assertNone()
        assertTrue(misses.checked > 150, "only ${misses.checked} answers checked")
    }

    private fun <T> db(block: (Db) -> T): T = TestDb.fresh(folder.newFolder()).use { it.writeBlocking(block) }

    @Test fun aRecordIsWrittenOnlyWhenItChangedAndASheetThatPlaysNothingLeavesNone() = db { db ->
        val key = "${Progressions.KV}5"
        assertFalse(Progressions.anyRecorded(db))
        Progressions.record(db, 5, Progressions.sheetProgressions(CHO, null))
        val text = db.kvGet(key)!!
        assertEquals(PyJson.dumps(Progressions.sheetProgressions(CHO, null)!!), text)
        assertTrue(Progressions.anyRecorded(db))
        // the same record, written otherwise (as json.loads reads it, it is the same): left as it is
        val spaced = text.replace(", ", ",  ")
        db.kvSet(key, spaced)
        Progressions.record(db, 5, Progressions.sheetProgressions(CHO, null))
        assertEquals(spaced, db.kvGet(key))
        Progressions.record(db, 5, Progressions.sheetProgressions(CHO, "Am"))
        assertEquals(PyJson.dumps(Progressions.sheetProgressions(CHO, "Am")!!), db.kvGet(key))
        Progressions.record(db, 5, Progressions.sheetProgressions("{title: X}\nwords alone\n", null))
        assertNull(db.kvGet(key))
        // a record there that is no JSON is kv_get_json's error
        db.kvSet(key, "not json")
        assertFailsWith<PyJson.DecodeError> { Progressions.record(db, 5, Progressions.sheetProgressions(CHO, null)) }
        Progressions.forget(db, 5)
        assertNull(db.kvGet(key))
    }

    @Test fun aRecordADeviceOrAnOlderCaracoleLeftOddIsReadAsNone() = db { db ->
        for (odd in listOf("[]", "\"x\"", "{\"sections\": \"x\"}", "{\"sections\": [1, {\"key\": 2}, {\"numerals\": [\"I\"]}]}")) {
            db.kvSet("${Progressions.KV}1", odd)
            assertEquals(emptyMap(), Progressions.library(db), odd)
        }
    }

    private companion object {
        const val CHO = "{title: Synthetic Song}\n{artist: Placeholder Band}\n{key: C}\n{comment: Verse}\n" +
            "[Am]Words to [F]sing, [C]only for the [G]test\n[Am]more [F]words, [C]still a [G]test\n" +
            "{comment: Chorus}\n[C]la la [G]la, [Am]la la [F]la\n{comment: Outro}\n[C]end\n"
    }
}
