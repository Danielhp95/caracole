package io.github.danielhp95.caracole.viewer.testing.replays

import io.github.danielhp95.caracole.core.testing.AreaReplay
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.harmony.Colours
import io.github.danielhp95.caracole.viewer.harmony.KeyReader
import io.github.danielhp95.caracole.viewer.harmony.KeyReading
import io.github.danielhp95.caracole.viewer.harmony.Lift
import io.github.danielhp95.caracole.viewer.harmony.Sections
import io.github.danielhp95.caracole.viewer.theory.Chord
import io.github.danielhp95.caracole.viewer.theory.Key
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.Assert.assertTrue
import org.junit.Assert.fail

/**
 * viewer/keyread.py (vectors/harmony/keyread.jsonl, the area `harmony-read`), every record answered by
 * viewer.harmony.KeyReader as Python answered it: KeyReaderTest's record loop, run on the device by
 * CorpusOnDeviceTest. tests/test_conformance_harmony_read.py's docstring says each record's shape: a record's chords
 * once (`[root, quality, bass, shown, tones]`), its sections `[[[index, weight], …], …]`, a reading `[key, blues,
 * score, second, margin, fit, uncertain, lifts, sections]`, a lift `[section, at, steps, until]`. And
 * viewer/sections.py (vectors/harmony/sections.jsonl), answered by viewer.harmony.Sections: `section_of`,
 * `fill_from_of`, `song_form_of`, `plays_of`, `part_names_of`. And viewer/colours.py (vectors/harmony/colours.jsonl), answered by
 * viewer.harmony.Colours: `colours_of(sections, key, uncertain, auto, ireal, bass)`, the sections as the record holds
 * them, a key that is no `[tonic, mode]` (a text, null) none, and `bass` read as colours.py reads it: a section's
 * bass that is no array none, a value that is no whole number none.
 */
object HarmonyReadReplay : AreaReplay {
    override val area = "harmony-read"

    private const val HELPER = "test_conformance_harmony_read."
    private const val KEYREAD = "harmony/keyread.jsonl"
    private const val SECTIONS = "harmony/sections.jsonl"
    private const val COLOURS = "harmony/colours.jsonl"

    override fun replay(misses: Misses) {
        replayKeyread(misses)
        replaySections(misses)
        replayColours(misses)
    }

    /** viewer/colours.py's records, answered by Colours. */
    fun replayColours(misses: Misses) {
        var n = 0
        for (record in Corpus.records(COLOURS)) {
            n++
            val args = record.args
            if (record.fn != HELPER + "colours_of") throw AssertionError("an unknown record: ${record.fn}")
            val key = (args[1] as? JsonArray)?.let { Key(it[0].jsonPrimitive.int, it[1].jsonPrimitive.content) }
            val found = Colours.of(args[0], key, args[2].jsonPrimitive.boolean, args[3].jsonPrimitive.boolean,
                                   args[4].jsonPrimitive.boolean, bass(args[5]))
            val got = JsonArray(found.map { s -> JsonArray(s.map(::JsonPrimitive)) })
            misses.check(got == (record.out ?: JsonNull)) { "colours_of(${args}): $got, Python's ${record.out}" }
        }
        assertTrue("colours' records: $n", n > 300)
    }

    /** colours_of's `bass` as colours.py reads it: each section's an array or none, each value a whole number or none
     * (a text, a bool, a float). */
    private fun bass(e: JsonElement): List<List<Long?>?> =
        (e as? JsonArray)?.map { section ->
            (section as? JsonArray)?.map { b -> (b as? JsonPrimitive)?.takeIf { !it.isString }?.content?.toLongOrNull() }
        } ?: emptyList()

    private fun text(e: JsonElement): String? = if (e is JsonNull) null else e.jsonPrimitive.contentOrNull

    /** viewer/sections.py's records, answered by Sections. */
    fun replaySections(misses: Misses) {
        val counts = HashMap<String, Int>()
        for (record in Corpus.records(SECTIONS)) {
            counts.merge(record.fn, 1, Int::plus)
            val args = record.args
            val out = record.out ?: JsonNull
            val got: JsonElement = when (record.fn) {
                HELPER + "section_of" -> {
                    val label = text(args[0])
                    JsonArray(listOf(Sections.sectionKind(label)?.let(::JsonPrimitive) ?: JsonNull,
                                     Sections.sectionNumber(label)?.let(::JsonPrimitive) ?: JsonNull))
                }
                HELPER + "fill_from_of" -> {
                    val given = args[0].jsonArray.map { it.jsonArray.let { s -> text(s[0]) to s[1].jsonPrimitive.boolean } }
                    JsonArray(Sections.fillFrom(given).map { it?.let(::JsonPrimitive) ?: JsonNull })
                }
                HELPER + "song_form_of" ->
                    Sections.songForm(args[0].jsonArray.map(::text), args[1].jsonArray.map(::text))
                        ?.let(::JsonPrimitive) ?: JsonNull
                HELPER + "plays_of" -> {
                    val loops = args[0].jsonArray.map { it.jsonArray.let { l -> l[0].jsonPrimitive.content to l[1].jsonPrimitive.int } }
                    JsonArray(Sections.plays(loops).map { (k, n) -> JsonArray(listOf(JsonPrimitive(k), JsonPrimitive(n))) })
                }
                HELPER + "part_names_of" ->
                    JsonArray(Sections.partNames(args[0].jsonArray.map(::text)).map(::JsonPrimitive))
                else -> throw AssertionError("an unknown record: ${record.fn}")
            }
            misses.check(got == out) { "${record.fn}(${args}): $got, Python's $out" }
        }
        assertTrue("records of every kind: $counts", counts.size == 5 && counts.getValue(HELPER + "section_of") > 400)
    }

    private fun replayKeyread(misses: Misses) {
        val counts = HashMap<String, Int>()
        for (record in Corpus.records(KEYREAD)) {
            counts.merge(record.fn, 1, Int::plus)
            val args = record.args
            val out = record.out ?: JsonNull
            val chords = args[0].jsonArray.map { HarmonyReplay.chord(it)!! }
            when (record.fn) {
                HELPER + "read_key_of" -> {
                    val sections = sections(chords, args[1])
                    val got = reading(KeyReader.read(sections))
                    misses.check(got == out) { "read_key(${args[1]}): $got, Python's $out" }
                }
                HELPER + "read_flat_of" -> {
                    val played = section(chords, args[1])
                    val got = reading(KeyReader.readFlat(played))
                    misses.check(got == out) { "read_flat(${args[1]}): $got, Python's $out" }
                }
                HELPER + "section_keys_of" -> {
                    val sections = sections(chords, args[1])
                    val key = TheoryReplay.key(args[2])!!
                    val lifts = args[3].jsonArray.map { row ->
                        val r = row.jsonArray
                        Lift(r[0].jsonPrimitive.int, r[1].jsonPrimitive.int, r[2].jsonPrimitive.int,
                             if (r[3] is JsonNull) null else r[3].jsonPrimitive.int)
                    }
                    val got = JsonArray(KeyReader.sectionKeys(sections, key, lifts).map(TheoryReplay::key))
                    misses.check(got == out) { "section_keys(${args[1]}, $key, $lifts): $got, Python's $out" }
                }
                else -> fail("an unknown record: ${record.fn}")
            }
        }
        assertTrue("records of every kind: $counts", counts.size == 3 && counts.getValue(HELPER + "read_key_of") > 400)
    }

    private fun section(chords: List<Chord>, e: JsonElement): List<Pair<Chord, Long>> =
        e.jsonArray.map { x -> x.jsonArray.let { chords[it[0].jsonPrimitive.int] to it[1].jsonPrimitive.long } }

    private fun sections(chords: List<Chord>, e: JsonElement): List<List<Pair<Chord, Long>>> =
        e.jsonArray.map { section(chords, it) }

    /** A reading as the corpus writes it; JsonNull for none. */
    fun reading(r: KeyReading?): JsonElement {
        if (r == null) return JsonNull
        return JsonArray(listOf(
            TheoryReplay.key(r.key), JsonPrimitive(r.blues), JsonPrimitive(r.score), TheoryReplay.key(r.second),
            JsonPrimitive(r.margin), JsonPrimitive(r.fit), JsonPrimitive(r.uncertain),
            JsonArray(r.lifts.map { x ->
                JsonArray(listOf(JsonPrimitive(x.section), JsonPrimitive(x.at), JsonPrimitive(x.steps),
                                 x.until?.let(::JsonPrimitive) ?: JsonNull))
            }),
            JsonArray(r.sections.map(TheoryReplay::key)),
        ))
    }
}
