package io.github.danielhp95.caracole.viewer.testing.replays

import io.github.danielhp95.caracole.core.testing.AreaReplay
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.harmony.KeyReader
import io.github.danielhp95.caracole.viewer.harmony.KeyReading
import io.github.danielhp95.caracole.viewer.harmony.Lift
import io.github.danielhp95.caracole.viewer.theory.Chord
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonPrimitive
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
 * score, second, margin, fit, uncertain, lifts, sections]`, a lift `[section, at, steps, until]`.
 */
object HarmonyReadReplay : AreaReplay {
    override val area = "harmony-read"

    private const val HELPER = "test_conformance_harmony_read."
    private const val KEYREAD = "harmony/keyread.jsonl"

    override fun replay(misses: Misses) {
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
