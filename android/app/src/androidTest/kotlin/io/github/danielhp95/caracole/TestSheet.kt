package io.github.danielhp95.caracole

import android.content.Context
import io.github.danielhp95.caracole.core.keys.SafeName
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Versions
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import org.junit.Assert.assertTrue
import java.io.File

/** The one sheet the tuner's tests open ([PATH]). */
internal object TestSheet {
    const val PATH = "caracole tests/Synthetic Strings/sheet.html"
    private const val ARTIST = "caracole tests"
    private const val TITLE = "Synthetic Strings"
    private const val NOW = "2026-12-31T10:00:00Z"

    /** A song's sheet in the phone's library, its page made by the phone's own render. */
    fun make(context: Context) {
        val phone = Caracole.phone(context)
        val first = phone.queue.snapshot().filter { it.state == "queued" || it.state == "running" }
        runBlocking { withTimeout(120_000) { for (job in first) phone.queue.await(job.id) } }
        val store = LibraryStore(phone.parts.store.libraryDir)
        phone.parts.database.writeBlocking { db ->
            val song = store.add(db, ARTIST, TITLE, now = NOW)
            val raw = buildJsonObject { put("id", 85002); put("tonality_name", "G") }
            val version = Versions.upsert(db, "ug", "85002", song.id, "sheet", "chords", 4.5, 10, 1, null,
                                          "https://tabs.ultimate-guitar.com/tab/x/y-chords-85002", raw, NOW)
            Kept.keepFile(db, store, song, version, "sheet.txt", "G D\nPalabras\n".toByteArray(), 1, NOW)
            val (artist, title) = SafeName.songFolder(ARTIST, TITLE)
            File(store.libraryDir, "$artist/$title/sheet.json").writeText(
                """{"content": "[tab][ch]G[/ch]           [ch]D[/ch]\r\nPalabras de prueba[/tab]\r\n", "meta": []}""")
            val made = phone.render.render(db, listOf(song.id), null)
            assertTrue("its page made: ${made.failed}", made.failed.isEmpty())
        }
    }
}
