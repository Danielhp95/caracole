package io.github.danielhp95.caracole.viewer.progressions

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyUnicode
import io.github.danielhp95.caracole.viewer.harmony.Colours
import io.github.danielhp95.caracole.viewer.harmony.Harmony
import io.github.danielhp95.caracole.viewer.harmony.HarmonyProgressions
import io.github.danielhp95.caracole.viewer.harmony.KeyReader
import io.github.danielhp95.caracole.viewer.harmony.Sections
import io.github.danielhp95.caracole.viewer.shapes.Voicings
import io.github.danielhp95.caracole.viewer.sheet.ChordRow
import io.github.danielhp95.caracole.viewer.sheet.Item
import io.github.danielhp95.caracole.viewer.sheet.Lyrics
import io.github.danielhp95.caracole.viewer.sheet.SheetView
import io.github.danielhp95.caracole.viewer.sheet.Sheets
import io.github.danielhp95.caracole.viewer.theory.Chord
import io.github.danielhp95.caracole.viewer.theory.Key
import io.github.danielhp95.caracole.viewer.theory.Theory
import io.github.danielhp95.caracole.viewer.version.PyRepr
import io.github.danielhp95.caracole.viewer.version.VersionData
import java.math.BigInteger
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/** progressions.Wanted: a progression asked for, its own key, every key a song may play it as, its catalogue name and
 * how it is said. */
data class Wanted(val key: String, val keys: Set<String>, val name: String?, val label: String)

/** progressions.Playing: a song that plays a progression (or a colour), the sections that do, the key its sheet was
 * read in, and whether that key is in doubt (the record's `uncertain`, which [Progressions.songsWithColour] reads). */
data class Playing(val song: SongRow, val sections: List<String>, val key: String, val uncertain: Boolean = false)

/**
 * progressions.py: each song's progressions, read as its sheet is rendered and kept in kv `render:progressions:<song
 * id>` ([record], the text json.dumps writes), so the library page's data ([library]), `#prog=`, /api/search's
 * `progression` and a search by progression ([read], [songsWith]) read one row a song, never a sheet. Function for
 * function as progressions.py, its constants and patterns its own (caracole/viewer/version.json's `progressions`);
 * every answer held by vectors/viewer/progressions.jsonl (VersionReplay).
 *
 * Where Kotlin holds less than Python: a record's song id past a Long is none (Python's whole number names no song).
 */
object Progressions {
    private val D get() = VersionData.progressions

    /** KV: kv, then the song's id: its sheet's progressions. */
    val KV: String by lazy { D.text("KV") }

    /** UNNAMED: what a section with no heading is called where its name is said. */
    val UNNAMED: String by lazy { D.text("UNNAMED") }

    private val TYPED by lazy { D.pattern("_TYPED") }
    private val SEPARATORS by lazy { D.pattern("_SEPARATORS") }
    private val WORD by lazy { D.pattern("_WORD") }
    private val APOSTROPHES by lazy { D.pattern("_APOSTROPHES") }
    private val GENERIC by lazy { D.set("_GENERIC") }
    private val SAYS_PROGRESSION by lazy { D.set("_SAYS_PROGRESSION") }
    private val NAME_LETTERS by lazy { D.int("_NAME_LETTERS") }
    private val NOT_ALONE by lazy { D.set("_NOT_ALONE") }
    private val TITLES by lazy { D.set("_TITLES") }

    /** label: a progression's key as it is written: "I V vi IV" is "I–V–vi–IV". */
    fun label(key: String): String = Py.split(key).joinToString("–")

    /** catalogue: each progression of harmony's CATALOGUE by its key, in its own key and read in the relative one,
     * each name's first key its first row's. */
    fun catalogue(): Map<String, String> = Harmony.catalogue()

    /** key_words: "C major", "A minor", "D Dorian". */
    fun keyWords(key: Key): String {
        val mode = when (key.mode) {
            "ionian" -> "major"
            "aeolian" -> "minor"
            else -> PyUnicode.capitalize(key.mode)
        }
        return "${Theory.spelling(key)[key.tonic]} $mode"
    }

    /**
     * sheet_progressions: what a ChordPro sheet plays, as [record] keeps it: `{"key": "C major", "sections":
     * [{"section", "numerals", "repeats", "name", "ending", "key", "contains": [{"name", "key", "numerals"}]}]}`,
     * each section's heading (null for none), in the key its viewer reads it in ([key], the song's, from
     * [keySource], else the sheet's own, else estimated). A chord legend's line is no chord played; one caracole
     * can't read (N.C.) is left out. Null for a sheet with no chord it can read.
     *
     * What KeyReader.read reads of the sections (a weight of 1 a chord) adds, each only when so: the part of a section
     * after a lift is a section of its own, with the same heading, read in the key `lift` semitones up (`"lift": n`);
     * a section in a key of its own is read in it (`"in": "Eb major"`), and the record says `"blues": true`, both only
     * where the reading's tonic is the viewer's; and `"uncertain": true` where the viewer's key is that reading's
     * guess and the reading is in doubt. The sheet's [provider], when given, is kept as `"provider"`.
     *
     * A section's heading of a known kind is kept as `"kind"` (Sections.sectionKind); a section with no chords plays
     * the parts of the earlier section its heading names (Sections.fillFrom), each `"filled": true`; the key is read
     * from the chords as written all the same. The sections' `"form"` (Sections.songForm: "AABA", "ABAC", "12-bar")
     * is kept where there is one.
     *
     * The lean record, each member only where it carries something: a section's `"steps"` ([sectionSteps]: the
     * key-free intervals of its cycle), its `"tonic"` ([sectionTonic]: its numerals turned to start on the tonic) and
     * its `"colours"` (Colours.of, read in the viewer's key with the record's own doubt, [auto] for an auto sheet, an
     * iReal Pro chart's [provider] "ireal"); and `"heard": true` at the top for an auto sheet ([auto]), whose colours
     * come from audio. A filled section's are those of the section it plays, as its numerals are.
     */
    fun sheetProgressions(cho: String, key: String?, keySource: String? = null, provider: String? = null,
                          auto: Boolean = false): JsonObject? {
        val sheet = Sheets.parse(cho)
        val (shapes, origin) = SheetView.songKey(sheet, SheetView.chords(sheet), key, keySource)
        if (shapes == null) return null
        val sections = sheet.sections.map { section ->
            val played = ArrayList<Chord>()
            for (line in section.lines) {
                if (line !is Lyrics && line !is ChordRow) continue
                if (Voicings.chordLegend(Sheets.written(line, sheet.chords)).isNotEmpty()) continue
                val items = if (line is Lyrics) line.parts.map { it.first } else (line as ChordRow).items
                for (item in items) {
                    if (item is Item.Chord) Theory.parseChord(sheet.chords[item.index], strict = false)?.let { played += it }
                }
            }
            (section.label ?: "") to played.toList()
        }
        val reading = KeyReader.read(sections.map { (_, played) -> played.map { it to 1L } })
        val ours = reading != null && reading.key.tonic == shapes.tonic
        // Each section cut where the lifts running change; each part (name, chords, its key, its lift, its own key).
        val steps = HashMap<Pair<Int, Int>, Int>()
        for (lift in reading?.lifts.orEmpty()) {
            steps.merge(lift.section to lift.at, lift.steps, Int::plus)
            if (lift.until != null) steps.merge(lift.until to 0, -lift.steps, Int::plus)
        }
        // Each part's `at` is its section's place on the page (SheetView.sectionPlaces), null for none.
        class Part(val name: String, val chords: List<Chord>, val key: Key?, val lift: Int, val own: Key?,
                   val at: Int?, val filled: Boolean = false)

        // A chordless section of a known kind plays the parts of the section its label names (Sections.fillFrom).
        val fills = Sections.fillFrom(sections.map { (name, played) -> name.ifEmpty { null } to played.isNotEmpty() })
        val places = SheetView.sectionPlaces(sheet)
        val names = SheetView.partNames(sheet)
        val parts = ArrayList<Part>()
        val ofSection = ArrayList<List<Part>>()
        var shift = 0
        for ((s, pair) in sections.withIndex()) {
            val (name, played) = pair
            val own = if (ours && reading != null && s < reading.sections.size) reading.sections[s] else null
            var mine = ArrayList<Part>()
            var start = 0
            for (i in 0..played.size) {
                val change = if (i < played.size) steps[s to i] ?: 0 else 0
                if (i == played.size || (change != 0 && i > start)) {
                    val lifted = if (shift != 0) Key(Math.floorMod(shapes.tonic + shift, 12), shapes.mode) else null
                    mine += Part(name, played.subList(start, i).toList(), own ?: lifted, shift, own, places[s])
                    start = i
                }
                shift += change
            }
            val source = fills[s]
            if (source != null) {
                mine = ofSection[source].mapTo(ArrayList()) { Part(name, it.chords, it.key, it.lift, it.own, places[s], true) }
            }
            ofSection += mine
            parts += mine
        }
        val found = Harmony.progressions(parts.map { it.name to it.chords }, shapes, parts.map { it.key })
        if (found.isEmpty()) return null
        val extras = parts.filter { it.chords.isNotEmpty() }
        val out = linkedMapOf<String, JsonElement>(
            "key" to JsonPrimitive(keyWords(shapes)),
            "sections" to JsonArray(found.zip(extras).map { (named, part) ->
                val (name, p) = named
                val section = linkedMapOf<String, JsonElement>(
                    "section" to (name.ifEmpty { null }?.let(::JsonPrimitive) ?: JsonNull),
                )
                if (part.at != null) {
                    section["at"] = JsonPrimitive(part.at)
                    section["part"] = JsonPrimitive(names[part.at])
                }
                section += linkedMapOf<String, JsonElement>(
                    "numerals" to strings(p.numerals),
                    "repeats" to JsonPrimitive(p.repeats),
                    "name" to (p.name?.let(::JsonPrimitive) ?: JsonNull),
                    "ending" to (p.ending?.let(::JsonPrimitive) ?: JsonNull),
                    "key" to JsonPrimitive(Harmony.progressionKey(p.numerals)),
                    "contains" to JsonArray(p.contains.map { c ->
                        JsonObject(linkedMapOf("name" to JsonPrimitive(c.name), "key" to JsonPrimitive(c.key),
                                               "numerals" to strings(c.numerals)))
                    }),
                )
                if (part.lift != 0) section["lift"] = JsonPrimitive(part.lift)
                if (part.own != null) section["in"] = JsonPrimitive(keyWords(part.own))
                Sections.sectionKind(name.ifEmpty { null })?.let { section["kind"] = JsonPrimitive(it) }
                if (part.filled) section["filled"] = JsonPrimitive(true)
                JsonObject(section)
            }),
        )
        val form = Sections.songForm(
            sections.withIndex().filter { (s, pair) -> pair.second.isNotEmpty() || fills[s] != null }
                .map { it.value.first.ifEmpty { null } },
            found.map { it.second.name },
        )
        if (form != null) out["form"] = JsonPrimitive(form)
        if (reading != null && ours && reading.blues) out["blues"] = JsonPrimitive(true)
        val uncertain = reading != null && ours && origin == GUESSED && reading.uncertain
        val records = out.getValue("sections") as JsonArray
        val colours = Colours.of(records, shapes, uncertain = uncertain, auto = auto, ireal = provider == "ireal")
        out["sections"] = JsonArray(records.zip(colours).map { (s, here) ->
            val section = LinkedHashMap((s as JsonObject))
            val numerals = strings(section["numerals"])!!
            val cycle = sectionSteps(numerals)
            if (cycle.isNotEmpty()) section["steps"] = JsonPrimitive(cycle)
            sectionTonic(numerals)?.let { section["tonic"] = strings(it) }
            if (here.isNotEmpty()) section["colours"] = strings(here)
            JsonObject(section)
        })
        if (uncertain) out["uncertain"] = JsonPrimitive(true)
        if (provider != null) out["provider"] = JsonPrimitive(provider)
        if (auto) out["heard"] = JsonPrimitive(true)
        return JsonObject(out)
    }

    /**
     * section_steps: a section's cycle as steps that need no key, so that a song whose key was misread still finds its
     * likes: "2m 8M 7M 7M" for vi–IV–I–V (and for I–V–vi–IV, in any key). Pinned as progressions.py pins it:
     *
     * - the chords are the section's folded cycle, the ones its `key` is made from: each numeral's core
     *   (HarmonyProgressions.core), a chord held once, a last chord that is the first again dropped while two or more
     *   are left, the shortest period that repeats the rest whole; each held chord read from the first numeral
     *   written of it;
     * - each chord's root is HarmonyProgressions.token's, the chord's own, never a slash's bass, and its third as
     *   written: "M", "m", or "?" for a sus or power chord;
     * - step i is `(root[i+1] - root[i]) mod 12`, then chord i+1's third, the last step going round to the first
     *   chord; a cycle of one chord gives its one step, to itself ("0M");
     * - the steps joined with one space, turned to the smallest rotation of the joined texts by code point ("10M 2M"
     *   before "2M 10M");
     * - "" where a numeral is none token reads (no root), or there are none.
     */
    fun sectionSteps(numerals: List<String>): String {
        val held = ArrayList<Pair<String, String>>()  // each chord held: its core, the first numeral written of it
        for (n in numerals) {
            val core = HarmonyProgressions.core(n)
            if (held.isEmpty() || held.last().first != core) held += core to n
        }
        while (held.size > 1 && held.first().first == held.last().first) held.removeAt(held.size - 1)
        if (held.isEmpty()) return ""
        val tokens = held.subList(0, HarmonyProgressions.period(held.map { it.first })).map { HarmonyProgressions.token(it.second) }
        if (HarmonyProgressions.NO_TOKEN in tokens) return ""
        val k = tokens.size
        val each = (0 until k).map { i ->
            val next = tokens[(i + 1) % k]
            "${Math.floorMod(next.first - tokens[i].first, 12)}${next.second}"
        }
        return (0 until k).map { i -> (each.drop(i) + each.take(i)).joinToString(" ") }.minWith(Py.CODE_POINT_ORDER)
    }

    /** section_tonic: a section's numerals turned to start on the first one rooted on the tonic (token's root 0: the
     * chord's own root), the numerals as written otherwise; null where none is, or where they start there already. */
    fun sectionTonic(numerals: List<String>): List<String>? {
        val at = numerals.indexOfFirst { HarmonyProgressions.token(it).first == 0 }
        return if (at <= 0) null else numerals.drop(at) + numerals.take(at)
    }

    /** page.GUESSED: where a key the chords gave came from, in words. */
    private const val GUESSED = "guessed from the chords"

    private fun strings(xs: List<String>): JsonArray = JsonArray(xs.map(::JsonPrimitive))

    /** record: keep what the song's sheet [cho] plays ([sheetProgressions]), from [provider] ([auto]: an auto sheet's,
     * heard), in kv `render:progressions:<song id>`, written only when it changed (as json.loads reads what is there);
     * a sheet that plays nothing leaves no record. A record there that is no JSON is PyJson.DecodeError, as
     * kv_get_json's is. */
    fun record(db: Db, songId: Long, cho: String, key: String?, keySource: String? = null, provider: String? = null,
               auto: Boolean = false) {
        val found = sheetProgressions(cho, key, keySource, provider, auto)
        if (found == null) {
            forget(db, songId)
            return
        }
        val text = PyJson.dumps(found)
        val current = db.kvGet("$KV$songId")
        if (current == text || (current != null && PyJson.loads(current) == found)) return
        db.kvSet("$KV$songId", text)
    }

    /** forget: the song keeps no sheet: no progressions. */
    fun forget(db: Db, songId: Long) {
        db.kvDelete("$KV$songId")
    }

    /** any_recorded: whether any song's progressions were read. */
    fun anyRecorded(db: Db): Boolean =
        db.one("SELECT 1 FROM kv WHERE substr(key, 1, ?) = ? LIMIT 1", KV.length, KV) { true } ?: false

    // --- the records, read as data ---------------------------------------------------------------------------------

    private fun text(e: JsonElement?): String? = (e as? JsonPrimitive)?.takeIf { it.isString }?.content

    private fun strings(e: JsonElement?): List<String>? {
        val list = e as? JsonArray ?: return null
        return list.map { text(it) ?: return null }
    }

    /** _searchable: a record's sections that are progressions to search: a cycle of two chords or more, its key and
     * numerals well formed. */
    private fun searchable(record: JsonElement?): List<JsonObject> {
        val sections = (record as? JsonObject)?.get("sections") as? JsonArray ?: return emptyList()
        return sections.mapNotNull { s ->
            val section = s as? JsonObject ?: return@mapNotNull null
            val key = text(section["key"]) ?: return@mapNotNull null
            if (' ' !in key || strings(section["numerals"]) == null) null else section
        }
    }

    /** _rows: every song's record as it is kept, by song id, in the order SQLite reads kv, those that read as JSON (a
     * later row of the same id, "007" and "7", in the first one's place). */
    private fun rows(db: Db): LinkedHashMap<Long, JsonElement> {
        val found = LinkedHashMap<Long, JsonElement>()
        val rows = db.query("SELECT key, value FROM kv WHERE substr(key, 1, ?) = ?", KV.length, KV) {
            it.text(0)!! to it.text(1)!!
        }
        for ((key, value) in rows) {
            val number = key.substring(KV.length)
            if (number.isEmpty() || !number.all { it in '0'..'9' }) continue
            val id = number.toLongOrNull() ?: continue
            found[id] = try {
                PyJson.loads(value)
            } catch (e: PyJson.DecodeError) {
                continue
            }
        }
        return found
    }

    /** _records: every song's record, by song id, those with sections to search. */
    private fun records(db: Db): LinkedHashMap<Long, JsonObject> {
        val found = LinkedHashMap<Long, JsonObject>()
        for ((id, record) in rows(db)) if (searchable(record).isNotEmpty()) found[id] = record as JsonObject
        return found
    }

    /** _contained: the named progressions a record's section plays within it, those well formed. */
    private fun contained(section: JsonObject): List<JsonObject> {
        val contains = section["contains"] as? JsonArray ?: return emptyList()
        return contains.mapNotNull { c ->
            val o = c as? JsonObject ?: return@mapNotNull null
            val key = text(o["key"])
            if (text(o["name"]) == null || key == null || ' ' !in key || strings(o["numerals"]) == null) null else o
        }
    }

    /**
     * library_progressions: what the library page's data gives each song: its progressions, each once, in the order
     * its sheet plays them, `{"key": "I V vi IV", "plays": "vi–IV–I–V", "steps", "parts", "colours"}` (as its first
     * section that plays it does): each section's cycle, then those of the catalogue it plays within it, by their
     * name's key, and a section that is a named progression whole by its name's key too, where its own is none of that
     * name's. `steps` is the section's ([sectionSteps]), "" for one played within a section, or a record that has none
     * (an older caracole's), or none that is text; an item first met within a section takes the steps of a later
     * section that plays it whole (its plays stay the first's). `parts` are the parts that play it ([part]: each
     * `[at, name]` once, in the song's order), every section that gave the item; `[]` for a record with no part.
     * `colours`, left out where none, are the chip colours (Colours.CHIPS, base ids, in CHIPS' order) of the sections
     * that play it whole.
     */
    fun library(db: Db): Map<Long, JsonArray> {
        val names = catalogue()
        val keys = HashMap<String, String>()  // each name's first key
        for ((key, name) in names.entries.reversed()) keys[name] = key
        val found = LinkedHashMap<Long, JsonArray>()
        for ((id, record) in records(db)) {
            val seen = LinkedHashMap<String, Pair<String, String>>()
            val parts = HashMap<String, java.util.TreeMap<BigInteger, String>>()
            val bases = HashMap<String, MutableSet<String>>()
            fun played(key: String, part: Pair<BigInteger, String>?) {
                if (part != null) parts.getOrPut(key) { java.util.TreeMap() }.putIfAbsent(part.first, part.second)
            }
            // whole: a section's own loop, or its name's; an item first met within a section takes its steps
            fun whole(key: String, plays: String, cycle: String, part: Pair<BigInteger, String>?, colours: List<String>) {
                val had = seen[key]
                if (had == null) seen[key] = plays to cycle
                else if (cycle.isNotEmpty() && had.second.isEmpty()) seen[key] = had.first to cycle
                played(key, part)
                bases.getOrPut(key) { HashSet() }.addAll(colours.map { it.substringBefore('/') })
            }
            for (s in searchable(record)) {
                val plays = strings(s["numerals"])!!.joinToString("–")
                val cycle = text(s["steps"]) ?: ""
                val own = text(s["key"])!!
                val part = part(s)
                val colours = coloured(s)
                whole(own, plays, cycle, part, colours)
                val name = text(s["name"])
                if (name != null && name in keys && names[own] != name) whole(keys.getValue(name), plays, cycle, part, colours)
                for (c in contained(s)) {
                    val key = text(c["key"])!!
                    seen.putIfAbsent(key, strings(c["numerals"])!!.joinToString("–") to "")
                    played(key, part)
                }
            }
            found[id] = JsonArray(seen.map { (key, value) ->
                val item = linkedMapOf<String, JsonElement>(
                    "key" to JsonPrimitive(key), "plays" to JsonPrimitive(value.first),
                    "steps" to JsonPrimitive(value.second),
                    "parts" to JsonArray(parts[key].orEmpty().map { (at, n) -> JsonArray(listOf(JsonPrimitive(at), JsonPrimitive(n))) }))
                val chips = Colours.CHIPS.filter { it in bases[key].orEmpty() }
                if (chips.isNotEmpty()) item["colours"] = strings(chips)
                JsonObject(item)
            })
        }
        return found
    }

    /** _part: a record's section's part, (at, name): its place among the page's sections, a whole number (never a
     * bool, as Python's isinstance(at, int) and not a bool; past a Long too), and its name, a text; null for a section
     * with none (the notes before the song, or a record an older caracole wrote) or with either of odd types. */
    private fun part(section: JsonElement?): Pair<BigInteger, String>? {
        val o = section as? JsonObject ?: return null
        val at = o["at"] as? JsonPrimitive ?: return null
        if (at is JsonNull || at.isString) return null
        val digits = at.content.removePrefix("-")
        if (digits.isEmpty() || !digits.all { it in '0'..'9' }) return null  // a bool or a float: no part
        val place = BigInteger(at.content)
        if (place.signum() < 0) return null  // -0 is 0, as Python reads it
        val name = text(o["part"]) ?: return null
        return place to name
    }

    /**
     * library_parts: what the library page's data gives each song whose record names any part: `{"colourParts":
     * {"axis": [[0, "Verse", "I V vi IV"], …]}, "partCount": 4}`. `colourParts` are its colours that are chips
     * (Colours.CHIPS, base ids, in CHIPS' order), each with the parts whose section has it, `[at, name, key]`, in the
     * song's order, each part once (a lifted part's first half that has it gives its `key`), `key` that section's own
     * cycle's; `partCount` how many parts its record has with a progression. Both read the record's progressions alone
     * ([searchable]: a cycle of two chords or more, as [library] does), each with its part ([part]): a part held on one
     * chord is none, so a loop every other part plays is played in every part, and a colour's `key` is always an item
     * of the song's progressions. A song with none is left out.
     */
    fun libraryParts(db: Db): Map<Long, JsonObject> {
        val found = LinkedHashMap<Long, JsonObject>()
        for ((id, record) in rows(db)) {
            val places = HashSet<BigInteger>()
            val byColour = HashMap<String, java.util.TreeMap<BigInteger, JsonArray>>()
            for (o in searchable(record)) {
                val (at, name) = part(o) ?: continue
                val key = text(o["key"])!!
                places.add(at)
                for (colour in coloured(o)) {
                    byColour.getOrPut(colour.substringBefore('/')) { java.util.TreeMap() }
                        .putIfAbsent(at, JsonArray(listOf(JsonPrimitive(at), JsonPrimitive(name), JsonPrimitive(key))))
                }
            }
            if (places.isEmpty()) continue
            val colourParts = LinkedHashMap<String, JsonElement>()
            for (c in Colours.CHIPS) byColour[c]?.let { colourParts[c] = JsonArray(it.values.toList()) }
            found[id] = JsonObject(linkedMapOf("colourParts" to JsonObject(colourParts),
                                               "partCount" to JsonPrimitive(places.size)))
        }
        return found
    }

    /** _coloured: a record's section's colour ids: none where it is no section, or its `colours` no list of texts. */
    private fun coloured(section: JsonElement?): List<String> = strings((section as? JsonObject)?.get("colours")) ?: emptyList()

    /** _sections: a record's sections, none where they are no list. */
    private fun sections(record: JsonElement?): List<JsonElement> = (record as? JsonObject)?.get("sections") as? JsonArray ?: emptyList()

    /** library_colours: what the library page's data gives each song with any: its colours that are chips
     * (Colours.CHIPS), each base id once ("flat-seven" for either of its sub-labels), in CHIPS' order, from any of its
     * sections. */
    fun colours(db: Db): Map<Long, JsonArray> {
        val found = LinkedHashMap<Long, JsonArray>()
        for ((id, record) in rows(db)) {
            val bases = sections(record).flatMap { s -> coloured(s).map { it.substringBefore('/') } }.toSet()
            val chips = Colours.CHIPS.filter { it in bases }
            if (chips.isNotEmpty()) found[id] = strings(chips)
        }
        return found
    }

    /** read_progression: the progression [text] asks for: numerals, two chords or more ("vi IV I V"), or a catalogue
     * name or words of one ("andalusian"); null for anything else. */
    fun read(text: String): Wanted? {
        val names = catalogue()
        val tokens = PyRe.split(SEPARATORS, Py.strip(text)).filterNotNull().filter { it.isNotEmpty() }
        if (tokens.isNotEmpty() && tokens.all { PyRe.fullmatch(TYPED, it) != null }) {
            val read = Harmony.readTyped(tokens)
            val key = Harmony.progressionKey(read)
            if (' ' !in key) return null
            val name = Harmony.nameOf(read)
            // A name that is numerals ("ii–V–I", whose key is "I ii V") says them as they are played.
            val said = if (name != null && Harmony.progressionKey(name) == key) name else label(key)
            val keys = LinkedHashSet<String>()
            keys += key
            if (name != null) names.forEach { (k, n) -> if (n == name) keys += k }
            return Wanted(key, keys, name, said)
        }
        val words = words(text)
        val rest = words.filter { it !in GENERIC }
        val says = words.any { it in SAYS_PROGRESSION }
        val short = rest.sumOf { Py.len(it) } < NAME_LETTERS && !says
        if (rest.isEmpty() || short || (rest.size == 1 && rest[0] in NOT_ALONE) || (TITLES.containsAll(rest) && !says)) {
            return null
        }
        val wanted = words.toSet()
        val found = LinkedHashSet(names.values).filter { name -> words(name).toSet().containsAll(wanted) }
        if (found.isEmpty()) return null
        val keys = names.filter { it.value in found }.keys.toList()
        return Wanted(keys[0], LinkedHashSet(keys), found[0], found.joinToString(" or "))
    }

    /** _words: the words of [text], folded, its apostrophes dropped. */
    private fun words(text: String): List<String> =
        PyRe.findall(WORD, PyRe.sub(APOSTROPHES, Normalize.fold(text)) { "" })

    /** _plays: a record's section plays [wanted]: its cycle is one of its keys, or, for a named progression, the
     * section is it whole or plays it within it. */
    private fun plays(section: JsonObject, wanted: Wanted): Boolean {
        if (text(section["key"]) in wanted.keys) return true
        if (wanted.name == null) return false
        return text(section["name"]) == wanted.name || contained(section).any { text(it["name"]) == wanted.name }
    }

    /** songs_with: your songs that play [w] (any of its keys, or its name within a section), by name (casefolded,
     * then by id). A section is named by its heading, [UNNAMED] for none, as Python's `str` writes what a record
     * holds.
     *
     * It reads the library's keys as they are and re-keys none, where Python's list_songs runs ensure_current_keys
     * first: its caller (library-cards' Found.kt, /api/search's `progression`) runs LibraryStore.ensureCurrentKeys
     * in its own write first, as Songbooks.kt's callers of find_song do, so that after a KEY_VERSION bump each
     * [Playing.song] and the order are the computer's. */
    fun songsWith(db: Db, w: Wanted): List<Playing> {
        val records = records(db)
        val order = compareBy<SongRow, String>(Py.CODE_POINT_ORDER) { PyUnicode.casefold(it.display) }.thenBy { it.id }
        val found = ArrayList<Playing>()
        for (song in Songs.list(db).sortedWith(order)) {
            val record = records[song.id] ?: continue
            val sections = searchable(record).filter { plays(it, w) }.map { s ->
                val named = s["section"]
                if (PyRepr.falsy(named)) UNNAMED else PyRepr.str(named)
            }
            if (sections.isNotEmpty()) {
                found += Playing(song, sections.distinct(), text(record["key"]) ?: "")
            }
        }
        return found
    }

    /** _has_colour: a section's colour [found] is [colour]: the same id, or a sub-label of a base id asked for. */
    private fun hasColour(found: String, colour: String): Boolean =
        found == colour || ('/' !in colour && found.startsWith("$colour/"))

    /** songs_with_colour: your songs that play [colour] (a colour id; a base id finds its sub-labels: "flat-seven"
     * finds "flat-seven/borrowed"), by name, each with the sections that do, its key and whether that key is in doubt.
     * Any colour recorded, a chip or not; a record of odd types has none. Its songs are read as [songsWith] reads
     * them (its caller re-keys first). */
    fun songsWithColour(db: Db, colour: String): List<Playing> {
        val records = rows(db)
        val order = compareBy<SongRow, String>(Py.CODE_POINT_ORDER) { PyUnicode.casefold(it.display) }.thenBy { it.id }
        val found = ArrayList<Playing>()
        for (song in Songs.list(db).sortedWith(order)) {
            val record = records[song.id] ?: continue
            val sections = sections(record).filter { s -> coloured(s).any { hasColour(it, colour) } }.map { s ->
                val named = (s as JsonObject)["section"]
                if (named == null || PyRepr.falsy(named)) UNNAMED else PyRepr.str(named)
            }
            if (sections.isNotEmpty()) {
                val o = record as JsonObject
                found += Playing(song, sections.distinct(), text(o["key"]) ?: "", o["uncertain"] == JsonPrimitive(true))
            }
        }
        return found
    }
}
