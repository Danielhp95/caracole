package io.github.danielhp95.caracole.viewer.render.internal

import io.github.danielhp95.caracole.core.config.RankPolicy
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.inbox.GuitarFiles
import io.github.danielhp95.caracole.core.inbox.HarmonicaFile
import io.github.danielhp95.caracole.core.inbox.HarmonicaFiles
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.KeptFile
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyInt
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.core.ug.SheetVersion
import io.github.danielhp95.caracole.core.ug.SheetVersions
import io.github.danielhp95.caracole.core.web.DownloadNames
import io.github.danielhp95.caracole.viewer.autochords.Heard
import io.github.danielhp95.caracole.viewer.harpfit.HarmonicaTab
import io.github.danielhp95.caracole.viewer.harpfit.HarpFit
import io.github.danielhp95.caracole.viewer.pages.HarmonicaPage
import io.github.danielhp95.caracole.viewer.pages.SheetPage
import io.github.danielhp95.caracole.viewer.pages.ViewerInputs
import io.github.danielhp95.caracole.viewer.progressions.Progressions
import io.github.danielhp95.caracole.viewer.render.PhoneRender
import io.github.danielhp95.caracole.viewer.render.RenderNames
import io.github.danielhp95.caracole.viewer.render.WrittenPages
import io.github.danielhp95.caracole.viewer.sheet.MusicKeys
import io.github.danielhp95.caracole.viewer.sheet.SongKey
import io.github.danielhp95.caracole.viewer.version.Version
import io.github.danielhp95.caracole.viewer.version.Versions
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File
import java.io.IOException
import java.math.BigInteger
import java.nio.file.NoSuchFileException
import io.github.danielhp95.caracole.core.library.Versions as Rows

/** What a harmonica tab's page is made of (HarmonicaPage.build's arguments). */
private data class TabPage(val text: String, val title: String, val artist: String, val tabFile: String, val url: String?,
                           val pageKey: String?, val harp: String?, val pin: JsonElement?, val facts: JsonObject,
                           val cho: String?, val key: SongKey?, val back: String?, val versions: JsonObject?,
                           val kinds: JsonObject)

/**
 * One song's pass of render.py's page path with no PDF (`_render_song` and what it calls), as the phone makes a song's
 * pages: the pages of the versions kept beside the sheet, each sheet's .cho and page (the human one, then an auto one
 * beside it, or alone), then the pages of its harmonica tabs, whatever came of the sheets; each page of its sheets and
 * of its versions lights its lines by the song's timed lyrics (render._timed_lyrics, read once); every file written only
 * when its bytes change and recorded at the unit digest [unit] (WrittenPages), a page that leaves forgotten, deleted
 * while it is as written. [facts] alone records what the library finds the song by (its progressions and its sheet's
 * script), for a song whose pages the mirror serves.
 *
 * What fails a page is said in render.py's words ([failures], the first the song's why), and costs the song's other
 * pages nothing; a sheet that can't be read is a [RenderError], which stops the song's sheets (its tabs' pages are
 * still made), as render_all's `except (RenderError, OSError)`. Where render.py's `except Exception` keeps a bug from
 * costing the other pages (a viewer built, a tab's harp, a tab's page, the progressions), a StackOverflowError is
 * caught too: Python's RecursionError is an Exception.
 *
 * What it works out of the song alone it asks [made] for, which may hold it already: the same pass, looking ahead on
 * another thread (Made.looking), read the song and wrote nothing ([put]). The files it puts in the song's folder are on
 * the disk once [sync] is, which its caller calls before it records the song as made.
 */
internal class SongPass(
    private val db: Db,
    private val libraryDir: File,
    private val overrides: Overrides,
    private val rank: RankPolicy,
    private val mark: () -> JsonObject,
    private val song: SongRow,
    private val unit: String,
    private val made: Made,
) {
    private val folder: File = LibraryStore(libraryDir).folderOf(song)

    /** Whether a .cho or a page was written (its bytes changed). */
    var wrote: Boolean = false
        private set

    /** What failed, each as render.py logs it ("no viewer for Artist - Title: …"). */
    val failures = ArrayList<String>()

    /** The characters the song's sheet's Chinese is written in, from the sheet its progressions are read from. */
    var script: String? = null
        private set

    private fun fail(why: String) {
        failures.add("no viewer for ${song.display}: $why")
    }

    /** A write of the pass, which one that only looks ahead doesn't make. */
    private inline fun put(write: () -> Unit) {
        if (!made.looking) write()
    }

    /** [data] as the folder's file [name], unless it holds them. */
    private fun putFile(name: String, data: ByteArray) {
        if (LibraryReads.writeIfChanged(File(folder, name), data)) wrote = true
    }

    /** The files the pass wrote on the disk, a power cut or not. */
    fun sync() {
        if (wrote) Kept.syncFolder(folder.toPath())
    }

    /** Sources.cho, which the rest of the sheet's pass reads. */
    private fun cho(sheet: SheetSource, credit: Boolean = true): String =
        made.now(listOf("cho", song.title, song.artist, sheet, credit)) { Sources.cho(song, sheet, credit) }

    // --- the song's progressions and script alone -------------------------------------------------------------------

    /** The song's progressions and its sheet's script, from its human sheet, else its auto sheet; none for a song
     * with neither (or a sheet that can't be read). */
    fun facts() {
        val files = Kept.keptFiles(db, song.id).associateBy { it.name }
        val human = files[RenderNames.HUMAN_SHEET]
        val auto = files[RenderNames.AUTO_SHEET]
        if (human == null && auto == null) {
            put { Progressions.forget(db, song.id) }
            return
        }
        val (humanKey, autoKey) = MusicKeys.sheetKeys(db, libraryDir, song.id)
        val sheet = try {
            if (human != null) Sources.human(db, libraryDir, human) else Sources.auto(db, libraryDir, auto!!)
        } catch (_: RenderError) { // its pages are the computer's, which say what they can of it
            put { Progressions.forget(db, song.id) }
            return
        }
        // Read, as pages() does, from the text the sheet's page is drawn from: an auto sheet's from a video without
        // its credit's line.
        val text = cho(sheet)
        val shown = if (sheet.video != null) cho(sheet, credit = false) else text
        noteProgressions(text, shown, if (human != null) humanKey else autoKey,
                         human?.let { Rows.get(db, it.versionId)?.provider }, auto = human == null)
    }

    // --- render._render_song --------------------------------------------------------------------------------------

    fun pages() {
        val files = Kept.keptFiles(db, song.id).associateBy { it.name }
        val human = files[RenderNames.HUMAN_SHEET]
        val auto = files[RenderNames.AUTO_SHEET]
        val versions = SheetVersions.inLibrary(db, song.id, rank)
        val pins = SheetVersions.sheetPins(db, song.id, overrides.pin[song.key].orEmpty())
        val listed = versionsData(versions, human ?: auto, pinned = pins.isNotEmpty())
        val guitar = guitarNames()
        val tabs = HarmonicaFiles.of(db, song.id)
        val harmonica = tabs.map { f ->
            JsonObject(linkedMapOf<String, JsonElement>(
                "name" to JsonPrimitive(f.name), "href" to JsonPrimitive(PyUrl.quote(f.name, safe = "")),
                "page" to JsonPrimitive(PyUrl.quote(f.page, safe = ""))).apply {
                f.key?.takeIf { it.isNotEmpty() }?.let { put("key", JsonPrimitive(it)) }
            })
        }
        // What else it keeps to play from, which the pages of its sheet and of its versions name (not an auto sheet's
        // beside a human one, which lists no version either)
        val kinds = kindsData(files, tabs)
        // Its timed lyrics, which each of its pages matches to its own sheet's lines (Sung)
        val timed = Sources.timedLyrics(song)
        renderVersions(files, versions, listed, guitar, kinds, timed)
        val (humanKey, autoKey) = if (human != null || auto != null) MusicKeys.sheetKeys(db, libraryDir, song.id)
                                  else null to null
        val chosen = versions.firstOrNull { it.chosen }?.tabId
        var primary: Pair<String, SongKey?>? = null
        val harps = LinkedHashMap<String, Int>()

        fun render(kept: KeptFile, sheet: SheetSource, beside: Boolean, listing: JsonObject?) {
            val found = if (sheet.auto) autoKey else humanKey
            val text = cho(sheet)
            val isPrimary = !sheet.auto || human == null
            if (isPrimary) {
                if (primary == null) primary = text to found
                harps.putAll(tabHarps(tabs, files, text, found))
            }
            var played = Versions.ownVersion(overrides, song, text, found?.key, found?.source)
            if (beside) played = played.copy(at = emptyMap(), alt = emptyMap())
            val video = sheet.video?.let(::videoData)
            renderSheet(kept, text, played,
                        start = if (song.key in overrides.version) exportQuery(played) else null,
                        key = found, export = !beside, primary = isPrimary, versions = listing,
                        kinds = if (beside) null else kinds, guitar = guitar,
                        harmonica = harmonica.map { h ->
                            val harp = harps[(h["name"] as JsonPrimitive).content]
                            if (harp == null) h else JsonObject(LinkedHashMap(h).apply { put("harp", JsonPrimitive(harp)) })
                        },
                        video = video, viewerText = if (video != null) cho(sheet, credit = false) else null,
                        timed = sheet.timed ?: timed, heard = sheet.heard, shift = sheet.shift, model = sheet.model)
        }

        try {
            if (human != null) {
                render(human, Sources.human(db, libraryDir, human), beside = false, listing = onPage(listed, chosen))
                if (auto == null) put { // no auto sheet now: its outputs go
                    for (name in RenderNames.AUTO_OUTPUTS + RenderNames.TRADITIONAL_PDFS.getValue(RenderNames.AUTO_SHEET)) {
                        LibraryReads.unlink(File(folder, name))
                    }
                    db.kvDelete("render:${song.id}:auto")
                    db.kvDelete("render:${song.id}:auto:trad")
                    WrittenPages.forget(db, song.id, RenderNames.AUTO_OUTPUTS)
                }
            } else {
                // _drop_human_outputs: the .cho and the page made of a human sheet the song keeps no longer, while
                // they are as written (the phone keeps no PDF record, so no PDF of it goes)
                put {
                    WrittenPages.forget(db, song.id, listOf(RenderNames.HUMAN_OUTPUTS[0], RenderNames.HUMAN_OUTPUTS[2]), folder)
                    if (auto == null) Progressions.forget(db, song.id)
                }
            }
            if (auto != null) {
                val beside = human != null
                render(auto, Sources.auto(db, libraryDir, auto), beside = beside,
                       listing = if (beside) null else onPage(listed, null))
            }
        } finally { // the tabs' pages, whatever came of the sheets: with the sheet's text read, if it was
            val back = when {
                human != null -> RenderNames.HUMAN_OUTPUTS[2]
                auto != null -> RenderNames.AUTO_OUTPUTS[2]
                else -> null
            }
            renderHarmonica(tabs, files, primary, back, listed, kinds)
        }
    }

    /** render._versions_data: what every page of the song says of its UG chords versions (sheet_versions.as_data with
     * each entry's `coverage`, `sheet`, the provider of the sheet the title opens, and `pinned`); null when UG lists no chords version of it. */
    private fun versionsData(versions: List<SheetVersion>, one: KeptFile?, pinned: Boolean): JsonObject? {
        if (versions.isEmpty()) return null
        val provider = one?.let { Rows.get(db, it.versionId)?.provider }
        val data = SheetVersions.asData(versions, versions.size)
        val list = (data["list"] as kotlinx.serialization.json.JsonArray).zip(versions).map { (entry, v) ->
            JsonObject(LinkedHashMap(entry as JsonObject).apply { put("coverage", v.coverage?.let(PyJson::float) ?: JsonNull) })
        }
        return JsonObject(LinkedHashMap(data).apply {
            put("list", kotlinx.serialization.json.JsonArray(list))
            put("sheet", provider?.let(::JsonPrimitive) ?: JsonNull)
            put("pinned", JsonPrimitive(pinned))
        })
    }

    /** render._on_page: [listed] as one page holds it, each entry's `this` true on the page's own ([tab]'s). */
    private fun onPage(listed: JsonObject?, tab: String?): JsonObject? {
        if (listed == null) return null
        val list = (listed["list"] as kotlinx.serialization.json.JsonArray).map { v ->
            val entry = v as JsonObject
            val mine = tab != null && (entry["tab"] as? JsonPrimitive)?.content == tab
            JsonObject(LinkedHashMap(entry).apply { put("this", JsonPrimitive(mine)) })
        }
        return JsonObject(LinkedHashMap(listed).apply { put("list", kotlinx.serialization.json.JsonArray(list)) })
    }

    /** render._kinds_data: what every page of the song says of what it keeps to play from (its data's `kinds`), as its
     * library card names it: `sheet`, its chord sheet's kind ("ukulele" for one of UG's Ukulele Chords,
     * SheetVersions.sheetKind; "sheet" for any other; null for none); `page`, the page its sheet opens in; and `groups`,
     * each other kind of [files] it keeps one of in the card's order (RenderNames.KINDS), its `items` in the card's
     * order: by N (Python's int of its digits), then name in code points; a score's formats by N, then in
     * RenderNames.SCORE_FORMATS' order (inbox.SCORE_EXTENSIONS', library_page._scores'). Each label names the source
     * its version came from as icons.SOURCES names it (PhoneRender.sourceName), none for the inbox nor for a score; a
     * Guitar Pro or Power Tab file's item its `browser` and `download`, as a score's but a PDF's has a `download`; a
     * harmonica tab's its `page`. */
    private fun kindsData(files: Map<String, KeptFile>, tabs: List<HarmonicaFile>): JsonObject {
        fun said(label: String, kept: KeptFile): String {
            val provider = Rows.get(db, kept.versionId)?.provider
            val name = provider?.takeIf { it != RenderNames.INBOX }?.let(PhoneRender::sourceName)
            return if (name != null) "$label · $name" else label
        }
        fun download(name: String): JsonPrimitive =
            JsonPrimitive(DownloadNames.downloadName(song.artist, Normalize.cleanTitle(song.title), name))
        fun number(digits: String): BigInteger = PyInt.parse(digits) ?: throw IllegalArgumentException(
            "Exceeds the limit (${PyInt.MAX_DIGITS} digits) for integer string conversion: value has " +
                "${Py.len(digits)} digits; use sys.set_int_max_str_digits() to increase the limit")
        fun item(vararg members: Pair<String, JsonElement>) = JsonObject(linkedMapOf(*members))

        // Each item by N, then its place among a score's formats (0 for the other kinds), then its name
        val found = RenderNames.KINDS.associateWith { ArrayList<KindItem>() }
        for (f in GuitarFiles.of(db, song.id)) {
            val kept = files[f.name] ?: continue
            val m = PyRe.fullmatch(RenderNames.KIND_GUITAR_RE, f.name) ?: continue
            val digits = m.groupValues[1]
            val kind = if (PyText.lower(m.groupValues[2]) == ".ptb") "Power Tab" else "Guitar Pro"
            found.getValue("guitar").add(KindItem(number(digits), 0, f.name, item(
                "name" to JsonPrimitive(f.name), "label" to JsonPrimitive(said("$kind $digits", kept)),
                "browser" to JsonPrimitive(f.inBrowser), "download" to download(f.name))))
        }
        files[RenderNames.TAB]?.let { kept ->
            found.getValue("tab").add(KindItem(BigInteger.ZERO, 0, RenderNames.TAB, item(
                "name" to JsonPrimitive(RenderNames.TAB), "label" to JsonPrimitive(said("Guitar tab", kept)))))
        }
        for (t in tabs) {
            val kept = files[t.name] ?: continue
            val m = PyRe.fullmatch(HarmonicaFiles.FILE, t.name) ?: continue
            val digits = m.groupValues[1]
            found.getValue("harmonica").add(KindItem(number(digits), 0, t.name, item(
                "name" to JsonPrimitive(t.name), "label" to JsonPrimitive(said("Harmonica tab $digits", kept)),
                "page" to JsonPrimitive(t.page))))
        }
        for ((name, kept) in files) {
            val game = PyRe.fullmatch(RenderNames.GAMETAB_FILE_RE, name)
            if (game != null) {
                val digits = game.groupValues[1]
                found.getValue("gametab").add(KindItem(number(digits), 0, name, item(
                    "name" to JsonPrimitive(name), "label" to JsonPrimitive(said("Game music tab $digits", kept)))))
                continue
            }
            val score = PyRe.fullmatch(RenderNames.KIND_SCORE_RE, name) ?: continue
            val format = RenderNames.SCORE_FORMATS[score.groupValues[2]] ?: continue
            val digits = score.groupValues[1]
            val members = linkedMapOf<String, JsonElement>(
                "name" to JsonPrimitive(name), "label" to JsonPrimitive("Score $digits ($format)"))
            if (score.groupValues[2] != ".pdf") members["download"] = download(name)
            val place = RenderNames.SCORE_FORMATS.keys.indexOf(score.groupValues[2])
            found.getValue("score").add(KindItem(number(digits), place, name, JsonObject(members)))
        }
        val order = compareBy<KindItem> { it.n }.thenBy { it.place }.thenBy(Py.CODE_POINT_ORDER) { it.name }
        val groups = found.filterValues { it.isNotEmpty() }.map { (kind, items) ->
            item("kind" to JsonPrimitive(kind), "items" to JsonArray(items.sortedWith(order).map { it.item }))
        }
        val human = files[RenderNames.HUMAN_SHEET]
        val auto = files[RenderNames.AUTO_SHEET]
        val sheet = when {
            human == null && auto == null -> null
            SheetVersions.sheetKind(db, song.id) == "ukulele" -> "ukulele"
            else -> "sheet"
        }
        val page = when {
            human != null -> RenderNames.HUMAN_OUTPUTS[2]
            auto != null -> RenderNames.AUTO_OUTPUTS[2]
            else -> null
        }
        return item("sheet" to (sheet?.let(::JsonPrimitive) ?: JsonNull), "page" to (page?.let(::JsonPrimitive) ?: JsonNull),
                    "groups" to JsonArray(groups))
    }

    /** One item of a viewer's `kinds`, with what the card orders it by: its [n], its [place] among a score's formats,
     * its [name]. */
    private class KindItem(val n: BigInteger, val place: Int, val name: String, val item: JsonObject)

    /** The song's Guitar Pro files the Guitar Pro page shows (inbox.guitar_files' `in_browser`), each page links. */
    private fun guitarNames(): List<String> = GuitarFiles.of(db, song.id).filter { it.inBrowser }.map { it.name }

    /** render.export_query: the version as an address that always says its `t`. */
    private fun exportQuery(v: Version): String {
        val rest = Versions.query(v).split("&").filter { it.isNotEmpty() && !it.startsWith("t=") }
        return (listOf("t=${v.t}") + rest).joinToString("&")
    }

    /** render._video_data: the video an auto sheet's audio came from, as its page's data gives it, with YouTube's mark
     * as the library page draws it ([mark]). */
    private fun videoData(video: Video): JsonObject = JsonObject(linkedMapOf(
        "title" to JsonPrimitive(video.title.ifEmpty { video.id }), "href" to JsonPrimitive(video.url),
        "channel" to JsonPrimitive(video.channel), "mark" to mark()))

    // --- the versions kept beside the sheet ---------------------------------------------------------------------------

    /** render._render_versions: a page for each version kept beside the sheet, `version-<tab>.html`, lighting its own
     * lines by the song's [timed] lyrics; the page of one no longer kept goes while it is as written. */
    private fun renderVersions(files: Map<String, KeptFile>, versions: List<SheetVersion>, listed: JsonObject?,
                               guitar: List<String>, kinds: JsonObject, timed: List<Pair<Double, String>>) {
        val pages = LinkedHashMap<String, SheetVersion>()
        for (v in versions) if (v.page != null && v.page == SheetVersions.versionNames(v.tabId).third) pages[v.page!!] = v
        for ((page, v) in pages) renderVersion(files, v, page, onPage(listed, v.tabId), guitar, kinds, timed)
        put {
            val left = WrittenPages.record(db, song.id).keys.filter { SheetVersions.tabOf(it) != null && it !in pages }
            WrittenPages.forget(db, song.id, left, folder)
        }
    }

    private fun renderVersion(files: Map<String, KeptFile>, v: SheetVersion, page: String, listed: JsonObject?,
                              guitar: List<String>, kinds: JsonObject, timed: List<Pair<Double, String>>) {
        val doc = SheetVersions.versionNames(v.tabId).second
        val kept = files[doc] ?: return fail("$doc isn't kept")
        val raw = Sources.raw(db, kept.versionId)
        val sheet = try {
            Sources.ug(File(libraryDir, kept.path), raw)
        } catch (e: RenderError) {
            return fail(e.message.orEmpty())
        }
        val found = made.now(listOf("key", raw, sheet.markup, sheet.capo)) {
            MusicKeys.sheetKey(raw, sheet.markup, sheet.capo)
        }
        val text = cho(sheet)
        val data = writeViewer(text, page, ViewerInputs(text, key = found?.key, keySource = found?.source, export = false,
                                                        versions = listed, guitar = guitar, kinds = kinds,
                                                        timed = timed)) ?: return
        WrittenPages.note(db, song.id, page, data, unit)
    }

    // --- a sheet ----------------------------------------------------------------------------------------------------

    /** render._render_sheet, no PDF: the sheet's .cho ([text]), its progressions when it is the song's [primary]
     * sheet, then its page, in the song's own version [played] (from [start]), naming the song's other [kinds] (none
     * beside a human sheet), lighting its lines by the song's [timed] lyrics, an auto sheet's playing the chords
     * [heard] along with the song, on the lyrics' clock ([shift]), and naming the [model] that heard them. */
    private fun renderSheet(kept: KeptFile, text: String, played: Version, start: String?, key: SongKey?,
                            export: Boolean, primary: Boolean, versions: JsonObject?, kinds: JsonObject?,
                            guitar: List<String>, harmonica: List<JsonObject>, video: JsonObject?, viewerText: String?,
                            timed: List<Pair<Double, String>>, heard: Heard? = null, shift: Double = 0.0,
                            model: String? = null) {
        val (cho, _, page) = RenderNames.SHEET_OUTPUTS.getValue(kept.name)
        put {
            val data = text.toByteArray(Charsets.UTF_8)
            putFile(cho, data)
            WrittenPages.note(db, song.id, cho, data, unit)
        }
        val shown = viewerText?.takeIf { it.isNotEmpty() } ?: text
        if (primary) {
            val human = kept.name == RenderNames.HUMAN_SHEET
            noteProgressions(text, shown, key, if (human) Rows.get(db, kept.versionId)?.provider else null, auto = !human)
        }
        val bytes = writeViewer(shown, page, ViewerInputs(shown, key = key?.key, keySource = key?.source,
                                                          transpose = played.t, start = start, export = export,
                                                          versions = versions, guitar = guitar, harmonica = harmonica,
                                                          video = video, kinds = kinds, timed = timed, heard = heard,
                                                          shift = shift, model = model)) ?: return
        WrittenPages.note(db, song.id, page, bytes, unit)
    }

    /** render._write_viewer, no PDF: the page built ([SheetPage.build]) and written unless it holds those bytes; its
     * bytes, or null, said as "no viewer for", when it can't be built (a bug) or written (a link in its place), and
     * for a pass that looks ahead. */
    private fun writeViewer(text: String, page: String, inputs: ViewerInputs): ByteArray? {
        val asked = inputs.copy(cho = text)
        return write(page) { made.later(asked) { SheetPage.build(asked).toByteArray(Charsets.UTF_8) } }
    }

    /** The file [page] of the bytes [build] gives: a sheet or a tab the page can't read must never cost the song's
     * other pages. */
    private fun write(page: String, build: () -> Made.Answer<ByteArray>?): ByteArray? = try {
        val built = try {
            build()
        } catch (e: Exception) {
            throw RenderError("cannot build $page")
        } catch (e: StackOverflowError) {
            throw RenderError("cannot build $page")
        }
        built?.value?.also { putFile(page, it) }
    } catch (e: RenderError) {
        fail(e.message.orEmpty())
        null
    } catch (e: IOException) {
        fail(e.message.orEmpty())
        null
    }

    /** render._note_progressions: what the sheet plays, read from [shown], the text its page is drawn from (so that
     * each section's part is the page's), in its [key], with the human sheet's [provider] (null for the auto one,
     * [auto], whose record says it was heard), for finding the song by it; a sheet its code can't read leaves none.
     * And the characters the Chinese of its .cho, [text], is written in (page.written_script). */
    private fun noteProgressions(text: String, shown: String, key: SongKey?, provider: String?, auto: Boolean) {
        try {
            made.later(listOf("plays", shown, key, provider, auto)) {
                Progressions.sheetProgressions(shown, key?.key, key?.source, provider, auto)
            }?.let { Progressions.record(db, song.id, it.value) }
        } catch (e: Exception) { // a bug in the theory must never cost the pages
            Progressions.forget(db, song.id)
        } catch (e: StackOverflowError) {
            Progressions.forget(db, song.id)
        }
        script = made.later(listOf("script", text)) { SheetPage.writtenScript(text) }?.value
    }

    // --- the harmonica tabs -----------------------------------------------------------------------------------------

    /** render._tab_harps: the harp each harmonica tab is played on, by its file's name (HarpFit.tabHarps), with the
     * song's chord sheet [cho] in [key], each kept tab's text read as its page reads it, a regular file decoded with
     * U+FFFD; one that can't be read has none (its page says why). */
    private fun tabHarps(tabs: List<HarmonicaFile>, files: Map<String, KeptFile>, cho: String,
                         key: SongKey?): Map<String, Int> {
        val read = tabs.mapNotNull { tab ->
            val kept = files[tab.name] ?: return@mapNotNull null
            val text = try {
                LibraryReads.replaced(LibraryReads.regular(File(libraryDir, kept.path)))
            } catch (_: IOException) {
                null
            }
            HarmonicaTab(tab.name, text, harp = tab.harp, pageKey = tab.key, pin = pinOf(tab))
        }
        return made.now(listOf("harps", read, cho, key)) { HarpFit.tabHarps(read, cho, key?.key, key?.source) }
    }

    /** render._harmonica_pin: how the phone's overrides (`[harmonica]`) have the tab read, or null: as guessed. */
    private fun pinOf(tab: HarmonicaFile): JsonElement? = overrides.harmonica[song.key]?.get(tab.name)

    /** render._render_harmonica: a page for each harmonica tab the song keeps, `harmonica-N.html` beside its text,
     * with the song's chord sheet [sheet] (its ChordPro and its key), [back] the sheet's page, and its version line's
     * data: the song's UG chords versions [listed], none of them the page's (`_on_page` with no tab), and its [kinds];
     * the page of a tab no longer kept, or whose text is gone from the folder, goes while it is as written. */
    private fun renderHarmonica(tabs: List<HarmonicaFile>, files: Map<String, KeptFile>, sheet: Pair<String, SongKey?>?,
                                back: String?, listed: JsonObject?, kinds: JsonObject) {
        val pages = HashSet<String>()
        for (tab in tabs) {
            val kept = files[tab.name] ?: continue
            if (tab.page.isEmpty()) continue
            val text = try {
                LibraryReads.replaced(LibraryReads.regular(File(libraryDir, kept.path)))
            } catch (_: NoSuchFileException) {
                continue // deleted from the folder: its page goes too
            } catch (e: IOException) {
                fail("cannot read ${tab.name}: ${e.message}")
                pages.add(tab.page)
                continue
            }
            pages.add(tab.page)
            val version = Rows.get(db, kept.versionId) ?: throw NoSuchElementException("no version ${kept.versionId}")
            val asked = TabPage(text, Normalize.cleanTitle(song.title), song.artist, tab.name, version.url, tab.key,
                                tab.harp, pinOf(tab), version.raw, sheet?.first, sheet?.second, back,
                                onPage(listed, null), kinds)
            val data = write(tab.page) { made.later(asked) { tabPage(asked) } } ?: continue
            WrittenPages.note(db, song.id, tab.page, data, unit)
        }
        put {
            val left = WrittenPages.record(db, song.id).keys
                .filter { PyRe.fullmatch(HarmonicaFiles.PAGE, it) != null && it !in pages }
            WrittenPages.forget(db, song.id, left, folder)
        }
    }

    private fun tabPage(t: TabPage): ByteArray =
        HarmonicaPage.build(t.text, title = t.title, artist = t.artist, tabFile = t.tabFile, url = t.url,
                            pageKey = t.pageKey, harp = t.harp, pin = t.pin, facts = t.facts, cho = t.cho,
                            key = t.key?.key, keySource = t.key?.source, back = t.back, versions = t.versions,
                            kinds = t.kinds).toByteArray(Charsets.UTF_8)
}
