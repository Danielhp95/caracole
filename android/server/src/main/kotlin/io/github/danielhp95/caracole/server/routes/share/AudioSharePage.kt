package io.github.danielhp95.caracole.server.routes.share

import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.Parts
import io.github.danielhp95.caracole.server.http.Response

/**
 * What the page of an audio file shared to the app shows ([AudioSharePage]): the staged upload's id ([upload], null
 * where none was staged), its [name], [format] and length ([length], "3:18"), the names its tags or its name give
 * ([artist], [title]: the guess, editable), the library's song of them ([song], its display, and [sheet]: what it
 * holds now, [SHEET_SITES], [SHEET_AUTO] or [SHEET_NONE]; [replaces]: the audio this file replaces as its source,
 * "purchase", "youtube", "upload" or none, the upload's answer's `song.audio`), whether its auto sheet has words heard on the computer
 * ([heard]: a transcript's, which a sheet made here can't have), and why no sheet can be made here ([why], the
 * refusal's words whole), or why there is no upload to make it of ([gone]); or, an upload its job kept as its
 * song's audio, that song ([kept], its display, also the [name] shown) and the Journal's line of the job that kept
 * it ([journal]).
 */
internal data class AudioShareView(
    val upload: String?, val name: String, val format: String = "", val length: String = "",
    val artist: String = "", val title: String = "", val song: String? = null, val sheet: String = SHEET_NONE,
    val heard: Boolean = false, val why: String? = null, val gone: String? = null, val replaces: String? = null,
    val kept: String? = null, val journal: String? = null,
) {
    companion object {
        const val SHEET_SITES = "sites"
        const val SHEET_AUTO = "auto"
        const val SHEET_NONE = "none"
    }
}

/**
 * The page of an audio file shared to the app (ShareRoutes' `GET /share/audio?upload=ID`; the chords-on-the-phone
 * design's §8.2), in the look of a song's ([SharePage]; the message page's frame and policy: no script, forms to the
 * server alone): the file in a box ("River Road.mp3", "MP3 · 3:18"), Artist and Title filled with the guess, the library's
 * song of it and what becomes of its sheet, the note where its sheet has words heard on the computer, and Make sheet
 * (`POST /audio`, the library page's own route, with the form token: its answer the Journal) and Cancel ([CANCEL], with
 * the form token: the upload dropped, then the share left; its × leaves it too, the upload swept in its time); or why no
 * sheet is made here, which names Settings, and Close. Opened again once its job kept the file (Back from the Journal),
 * the song it is the audio of now, Open the Journal and Done (the share left).
 */
internal object AudioSharePage {
    const val PATH = "/share/audio"
    const val CANCEL = "/share/audio/cancel"

    /** §8.2's words where the song's sheet has words heard on the computer. */
    const val HEARD = "Its sheet now has words heard on the computer. A sheet made here has words only where a " +
        "lyrics site has them."

    /** Where the upload its job kept is shown again (Back from the Journal after Make sheet): [AudioShareView.kept]. */
    const val KEPT = "This file is now the audio of {song}: the Journal says how its sheet goes."

    /** The Journal, where no job of the upload is listed any more. */
    const val JOURNAL = "/#tab=requests"

    private const val TITLE = "Sheet from an audio file"

    /** What the file replaces as its song's audio, in the computer's dialog's words (library.js's `replaces`). */
    val REPLACES = mapOf(
        "purchase" to "This file will replace its bought audio (the file in Music/ stays).",
        "youtube" to "This file will replace its audio from YouTube.",
        "upload" to "This file will replace the file you gave it before.",
    )

    fun page(view: AudioShareView, csrf: String, name: LibraryName, status: Int = 200): Response = MessagePage.answer(
        status, MessagePage.html(TITLE, body(view, csrf).joinToString("\n"), name, close = SharePage.CANCEL))

    private fun body(v: AudioShareView, csrf: String): List<String> = buildList {
        add(Parts.rows(Parts.row("note", v.name, listOf(v.format, v.length).filter { it.isNotEmpty() }.joinToString(" · "))))
        val upload = v.upload
        val kept = v.kept
        val stopped = v.why ?: v.gone.takeIf { kept == null }
        when {
            stopped == null && kept != null -> {
                add(Parts.lead(KEPT.replace("{song}", kept)))
                add(wides(Parts.wide("Open the Journal", "clock", href = v.journal ?: JOURNAL),
                          Parts.wide("Done", href = SharePage.CANCEL, cls = "second")))
            }
            stopped == null && upload != null -> add(make(v, upload, csrf))
            else -> {
                stopped?.let { add(Parts.lead(it)) }
                add(Parts.wide("Close", href = SharePage.CANCEL, cls = "second"))
            }
        }
    }

    /** The names, the library's song, and Make sheet: `POST /audio` with the upload and the names as typed; and Cancel. */
    private fun make(v: AudioShareView, upload: String, csrf: String): String {
        val fields = listOf("csrf" to csrf, "upload" to upload)
        val song = v.song?.let {
            Parts.rows(Parts.row("sheet", it, when (v.sheet) {
                // The owner's choice of 2026-12-04: its auto chords are made beside the sheet it has.
                AudioShareView.SHEET_SITES -> "In your library. Its auto chords are made beside the sheet it has."
                AudioShareView.SHEET_AUTO -> "In your library. Its auto sheet is made again from this file."
                else -> SharePage.WANTED
            })) + REPLACES[v.replaces]?.let(Parts::lead).orEmpty()
        }.orEmpty()
        val label = if (v.song != null && v.sheet == AudioShareView.SHEET_SITES) "Make auto chords" else "Make sheet"
        return Parts.form("/audio", fields,
                          ShareParts.field("Artist", "artist", v.artist, "words", required = true),
                          ShareParts.field("Title", "title", v.title, "sentences", required = true),
                          song, if (v.heard) Parts.lead(HEARD) else "", Parts.wide(label, "sheet")) + "\n" +
            Parts.form(CANCEL, fields, Parts.wide("Cancel", cls = "second"))
    }

    private fun wides(vararg each: String): String = "<div class=\"wides\">${each.joinToString("")}</div>"
}
