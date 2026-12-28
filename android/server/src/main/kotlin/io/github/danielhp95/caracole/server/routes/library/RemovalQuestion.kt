package io.github.danielhp95.caracole.server.routes.library

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.Parts
import io.github.danielhp95.caracole.server.http.Response
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/**
 * What removing a song from the phone takes and leaves, as removal.brief and removal.describe say it on the computer:
 * the files the phone keeps for it and its entry go; nothing stays, since every file in its folder on the phone is
 * one a sync or an add wrote; and the audio file the owner gave it, when it has one. The removal leaves a tombstone,
 * so the song stays removed until it is asked for again.
 */
internal object RemovalQuestion {
    const val AFTER = "It stays gone from the phone until you ask again (the request form, or Fetch on a search's " +
        "line). The next sync removes it from the computer's library too, unless you keep theirs."

    /** The question's data, `{removal: {song, key, display, brief, goes, stays, notes}}`, as remove_routes gives it;
     * [givenAudio], the song keeps an audio file the owner gave it, which goes too, in removal.py's words of it
     * (AudioStore.REMOVAL_GOES, REMOVAL_BRIEF). */
    fun data(db: Db, song: SongRow, givenAudio: Boolean = false): JsonObject {
        val files = db.query("SELECT name FROM files WHERE song_id = ? ORDER BY name", song.id) { it.text(0)!! }
        val versions = db.one("SELECT COUNT(*) FROM versions WHERE song_id = ?", song.id) { it.long(0) } ?: 0L
        val goes = buildList {
            if (files.isNotEmpty()) add("${plural(files.size, "file")} the phone keeps for it: ${files.joinToString(", ")}")
            add("its entry on the phone: match, lyrics" +
                if (versions > 0) " and ${plural(versions.toInt(), "version")} seen" else "")
            if (givenAudio) add(AudioStore.REMOVAL_GOES)
        }
        val brief = buildList {
            if (files.isNotEmpty()) add("the phone's ${plural(files.size, "file")} for it")
            add("its entry")
            if (givenAudio) add(AudioStore.REMOVAL_BRIEF)
        }.let { "Deletes " + if (it.size > 1) it.dropLast(1).joinToString(", ") + " and " + it.last() + "." else it[0] + "." }
        return JsonObject(mapOf("removal" to JsonObject(linkedMapOf(
            "song" to JsonPrimitive(song.id), "key" to JsonPrimitive(song.key), "display" to JsonPrimitive(song.display),
            "brief" to JsonPrimitive(brief), "goes" to JsonArray(goes.map(::JsonPrimitive)),
            "stays" to JsonArray(emptyList()), "notes" to JsonArray(listOf(JsonPrimitive(AFTER))),
        ))))
    }

    /**
     * The question as a page, for a form posted with no script (the Journal's Try again of a removal): pages.remove_page,
     * what goes, the notes, and its form, which confirms it (the form token [csrf], the song, its key, `confirm`, and
     * [back], the library page's address after #, when there is one), over Keep it, back to [library]; its data the
     * question's ([question], what the page's script reads instead).
     */
    fun page(song: SongRow, question: JsonObject, csrf: String, back: String, library: String): Response {
        val removal = question.getValue("removal") as JsonObject
        fun texts(name: String) = (removal.getValue(name) as JsonArray).map { (it as JsonPrimitive).content }
        fun box(heading: String, ico: String, lines: List<String>) = if (lines.isEmpty()) emptyList() else
            listOf(Parts.section(heading, Parts.rows(*lines.map { Parts.row(ico, it, cls = "plain") }.toTypedArray())))
        val fields = listOf("csrf" to csrf, "song" to song.id.toString(), "key" to song.key, "confirm" to "1") +
            (if (back.isNotEmpty()) listOf("back" to back) else emptyList())
        val said = listOf(Parts.who(song.artist, Normalize.cleanTitle(song.title))) +
            box("What goes", "trash", texts("goes")) + box("What stays", "check", texts("stays")) +
            texts("notes").map(Parts::lead) +
            Parts.form("/remove", fields, "<div class=\"wides\">", Parts.wide("Remove it", "trash", cls = "danger"),
                       Parts.wide("Keep it", href = library, cls = "second"), "</div>")
        return MessagePage.answer(200, MessagePage.html("Remove ${song.display}?", said.joinToString("\n"),
                                                        LibraryName.phone(null), heading = "Remove this song?",
                                                        close = library), question)
    }

    private fun plural(n: Int, word: String) = "$n ${if (n == 1) word else word + "s"}"
}
