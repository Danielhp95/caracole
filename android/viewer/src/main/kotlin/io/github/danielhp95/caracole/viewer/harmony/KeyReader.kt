package io.github.danielhp95.caracole.viewer.harmony

import io.github.danielhp95.caracole.viewer.ViewerData
import io.github.danielhp95.caracole.viewer.theory.Chord
import io.github.danielhp95.caracole.viewer.theory.Key
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.util.Collections

/** keyread.Lift: a run lifted [steps] semitones from chord [at] (an index into section [section]'s chords as given)
 * on, to the start of section [until], where the music comes back down, or to the song's end (null). */
data class Lift(val section: Int, val at: Int, val steps: Int, val until: Int? = null)

/** keyread.KeyReading: the song's [key], whether it is a [blues], its tonic's [score], the runner-up's key [second]
 * and the [margin] between them, the share of the weight the key holds in thousandths ([fit]), the [lifts] found and
 * each section's own key ([sections], null for the song's). */
data class KeyReading(val key: Key, val blues: Boolean, val score: Long, val second: Key?, val margin: Long,
                      val fit: Long, val lifts: List<Lift> = emptyList(), val sections: List<Key?> = emptyList()) {
    /** A reading is in doubt when `10 * margin < score`. */
    val uncertain: Boolean get() = 10 * margin < score
}

/**
 * viewer/keyread.py, function for function: the one key reader, a song's tonic first, then its mode among the seven, a
 * blues pass, the lifts read back down, a section's own key and how sure the reading is, in whole numbers (a weight is
 * a Long: 1 a chord on a sheet, the milliseconds a chord sounds on an auto sheet; a tonic's score in EIGHTHS of one).
 * Its constants are harmony.json's `keyread`; keyread.py's docstring says why each rule is as it is. Every answer held
 * by vectors/harmony/keyread.jsonl (HarmonyReadReplay).
 */
object KeyReader {
    private val json: JsonObject by lazy { ViewerData.table("harmony").getValue("keyread").jsonObject }
    private fun ints(name: String): List<Int> = Collections.unmodifiableList(json.getValue(name).jsonArray.map { it.jsonPrimitive.int })
    private fun strings(name: String): List<String> =
        Collections.unmodifiableList(json.getValue(name).jsonArray.map { it.jsonPrimitive.content })

    val MODE_ORDER: List<String> by lazy { strings("MODE_ORDER") }
    val BLUES_SHARE: List<Int> by lazy { ints("BLUES_SHARE") }
    val LIFT_STEPS: List<Int> by lazy { ints("LIFT_STEPS") }
    val LIFT_LEAST: Int by lazy { json.getValue("LIFT_LEAST").jsonPrimitive.int }
    val LIFT_DISTINCT: Int by lazy { json.getValue("LIFT_DISTINCT").jsonPrimitive.int }
    val OWN_SHARE: List<Int> by lazy { ints("OWN_SHARE") }
    val FLAT_EDGE: List<Int> by lazy { ints("FLAT_EDGE") }
    val HELD: Int by lazy { json.getValue("HELD").jsonPrimitive.int }
    val EIGHTHS: Int by lazy { json.getValue("EIGHTHS").jsonPrimitive.int }
    private val MAJOR_THIRD: Set<String> by lazy { strings("_MAJOR_THIRD").toSet() }

    private fun third(chord: Chord): String? {
        val iv = chord.intervals
        return if (4 in iv) "M" else if (3 in iv) "m" else null
    }

    private fun diminished(chord: Chord): Boolean {
        val iv = chord.intervals
        return 3 in iv && 6 in iv && 7 !in iv
    }

    private fun dominantSeventh(chord: Chord): Boolean {
        val iv = chord.intervals
        return 4 in iv && 10 in iv && 11 !in iv
    }

    private fun degrees(t: Int): Set<Int> = setOf(t, Math.floorMod(t + 5, 12), Math.floorMod(t + 7, 12))

    /** _blues_held: the weight of chords rooted on t, t+5 and t+7 with a major third or none (a power chord). */
    private fun bluesHeld(t: Int, chords: List<Pair<Chord, Long>>): Long {
        val on = degrees(t)
        return chords.filter { it.first.root in on && third(it.first) != "m" }.sumOf { it.second }
    }

    /** _blues: dominant sevenths on two of t, t+5 and t+7, their major or open chords three quarters of the weight,
     * and every chord rooted on t major or dominant (a minor ii stands in for no I). */
    private fun blues(t: Int, chords: List<Pair<Chord, Long>>, whole: Long): Boolean {
        val on = degrees(t)
        val sevenths = chords.map { it.first }.filter { it.root in on && dominantSeventh(it) }.map { it.root }.toSet()
        val tonic = chords.map { it.first }.filter { it.root == t }
        if (tonic.isEmpty() || tonic.any { third(it) == "m" }) return false
        val held = bluesHeld(t, chords)
        return sevenths.size >= 2 && BLUES_SHARE[1] * held >= BLUES_SHARE[0] * whole
    }

    /** _score: the tonic [t]'s score, in EIGHTHS of a weight; [edge], when given, in eighths too, the most the first
     * and last sections' weights count for. */
    private fun score(t: Int, sections: List<List<Pair<Chord, Long>>>, edge: Long? = null): Long {
        val fifth = Math.floorMod(t + 7, 12)
        val fourth = Math.floorMod(t + 5, 12)
        val aeolian = setOf(Token(Math.floorMod(t + 8, 12), "M"), Token(Math.floorMod(t + 10, 12), "M"))  // bVI and bVII
        val major = Key(t, "ionian")
        val minor = Key(t, "aeolian")
        var score = 0L
        var heldMajor = 0L
        var heldMinor = 0L
        var before: Chord? = null  // the chord played before, across a section's end too
        val played = ArrayList<Token>()  // the held chords played before, a chord held over several lines once
        for (section in sections) {
            for ((chord, w) in section) {
                val token = Token(chord.root, third(chord))
                if (chord.root == t) {
                    if (!diminished(chord)) score += 2 * w
                    if (before != null && before.root == fifth && third(before) == "M") score += 2 * w
                    if (token.third == "m" && played.isNotEmpty() && played.last() != token &&
                        played.takeLast(2).toSet() == aeolian) {
                        score += 2 * w  // the Aeolian cadence, bVI-bVII-i or bVII-bVI-i
                    }
                } else if (chord.root == fifth && third(chord) == "M") {
                    score += w
                } else if (chord.root == fourth) {
                    score += w
                }
                if (HarmonyChords.holds(major, chord)) heldMajor += w
                if (HarmonyChords.holds(minor, chord)) heldMinor += w
                before = chord
                if (played.isEmpty() || played.last() != token) played += token
            }
        }
        score = EIGHTHS * (score + HELD * maxOf(heldMajor, heldMinor))
        val given = sections.filter { it.isNotEmpty() }
        if (given.isNotEmpty()) {
            var first = EIGHTHS * given.first().sumOf { it.second }
            var last = EIGHTHS * given.last().sumOf { it.second }
            if (edge != null) {
                first = minOf(first, edge)
                last = minOf(last, edge)
            }
            if (given.first().first().first.root == t) score += first
            if (given.last().last().first.root == t) score += Math.floorDiv(last, 4L)
        }
        return score
    }

    /** _mode: the mode on [t] and the weight it holds. */
    private fun mode(t: Int, chords: List<Pair<Chord, Long>>): Pair<String, Long> {
        val thirds = chords.filter { it.first.root == t }.mapNotNull { third(it.first) }.toSet()
        val modes = MODE_ORDER.filter { m -> thirds.isEmpty() || (if (m in MAJOR_THIRD) "M" else "m") in thirds }
        var best: String? = null
        var bestFit = 0L
        for (m in modes) {
            val fit = chords.filter { HarmonyChords.holds(Key(t, m), it.first) }.sumOf { it.second }
            if (best == null || fit > bestFit) {  // ties keep the earlier in MODE_ORDER
                best = m
                bestFit = fit
            }
        }
        return best!! to bestFit
    }

    private class Tonics(val best: Int, val score: Long, val second: Int, val secondScore: Long)

    /** _tonics: (tonic, its score, the runner-up, its score), or null for no weight. */
    private fun tonics(sections: List<List<Pair<Chord, Long>>>, edge: Long? = null): Tonics? {
        val chords = sections.flatten()
        val whole = chords.sumOf { it.second }
        if (chords.isEmpty() || whole <= 0) return null
        val first = chords[0].first.root
        val bluesTonics = (0 until 12).filter { blues(it, chords, whole) }
        val candidates = bluesTonics.ifEmpty { (0 until 12).toList() }
        val scores = (0 until 12).map { score(it, sections, edge) }
        val rank = compareBy<Int>({ scores[it] }, { it == first }, { -it })
        val best = candidates.maxWith(rank)
        val second = (0 until 12).filter { it != best }.maxWith(rank)
        return Tonics(best, scores[best], second, scores[second])
    }

    // --- lifts ---------------------------------------------------------------------------------------------------

    /** A chord's root and its third. */
    private data class Token(val root: Int, val third: String?)

    /** _held: the section's tokens, a chord held over several lines once, each with the index of its first chord. */
    private fun held(section: List<Pair<Chord, Long>>): List<Pair<Token, Int>> {
        val held = ArrayList<Pair<Token, Int>>()
        for ((i, x) in section.withIndex()) {
            val token = Token(x.first.root, third(x.first))
            if (held.isEmpty() || held.last().first != token) held += token to i
        }
        return held
    }

    private fun down(token: Token, steps: Int): Token = Token(Math.floorMod(token.root - steps, 12), token.third)

    /** _cycle: the tokens folded to their shortest whole period. */
    private fun cycle(tokens: List<Token>): List<Token> = tokens.subList(0, HarmonyProgressions.period(tokens)).toList()

    private fun rotation(a: List<Token>, b: List<Token>): Boolean =
        a.size == b.size && a.indices.any { i -> a.drop(i) + a.take(i) == b }

    /** find_lifts: the runs lifted a semitone or a tone, each ending where the music comes back down (keyread.py's). */
    fun findLifts(sections: List<List<Pair<Chord, Long>>>): List<Lift> {
        var lifts = ArrayList<Lift>()
        val earlier = ArrayList<List<Token>>()
        var shift = 0
        for ((s, section) in sections.withIndex()) {
            val held = held(section)
            var tokens = held.map { it.first }.toMutableList()
            if (shift != 0 && tokens.isNotEmpty() && earlier.any { rotation(cycle(tokens), it) }) {
                lifts = ArrayList(lifts.map { if (it.until == null) it.copy(until = s) else it })
                shift = 0
            }
            tokens = tokens.map { down(it, shift) }.toMutableList()
            for (p in (if (s != 0) 0 else 1) until tokens.size - LIFT_LEAST + 1) {
                val cycle = cycle(tokens.subList(p, tokens.size))
                if (cycle.toSet().size < LIFT_DISTINCT) continue
                val pool = if (p != 0) earlier + listOf(cycle(tokens.subList(0, p))) else earlier.toList()
                for (d in LIFT_STEPS) {
                    val lowered = cycle.map { down(it, d) }
                    if (pool.any { rotation(lowered, it) }) {
                        lifts += Lift(s, held[p].second, d)
                        shift += d
                        for (j in p until tokens.size) tokens[j] = down(tokens[j], d)
                        break
                    }
                }
            }
            if (tokens.isNotEmpty()) earlier += cycle(tokens)
        }
        return Collections.unmodifiableList(lifts)
    }

    /** _lowered: the sections with each lifted chord transposed down by the steps of the lifts running. */
    private fun lowered(sections: List<List<Pair<Chord, Long>>>, lifts: List<Lift>): List<List<Pair<Chord, Long>>> {
        val at = HashMap<Pair<Int, Int>, Int>()
        for (lift in lifts) {
            at.merge(lift.section to lift.at, lift.steps, Int::plus)
            if (lift.until != null) at.merge(lift.until to 0, -lift.steps, Int::plus)
        }
        var shift = 0
        return sections.withIndex().map { (s, section) ->
            section.withIndex().map { (i, x) ->
                shift += at[s to i] ?: 0
                var chord = x.first
                if (shift != 0) {
                    chord = chord.copy(root = Math.floorMod(chord.root - shift, 12),
                                       bass = chord.bass?.let { Math.floorMod(it - shift, 12) })
                }
                chord to x.second
            }
        }
    }

    // --- a section's own key ---------------------------------------------------------------------------------------

    /** section_keys: each section's own key where its tonic holds it whole, else null; a lifted section keeps the
     * song's. */
    fun sectionKeys(sections: List<List<Pair<Chord, Long>>>, song: Key, lifts: List<Lift>): List<Key?> {
        fun lifted(s: Int): Boolean = lifts.any { it.section <= s && (it.until == null || s < it.until) }
        return Collections.unmodifiableList(sections.withIndex().map { (s, section) -> if (lifted(s)) null else ownKey(section, song) })
    }

    private fun ownKey(section: List<Pair<Chord, Long>>, song: Key): Key? {
        if (held(section).size < LIFT_LEAST) return null
        val own = read(listOf(section))
        if (own == null || own.key.tonic == song.tonic || own.uncertain) return null
        if (own.key.tonic != section.first().first.root && own.key.tonic != section.last().first.root) return null
        val weight = section.sumOf { it.second }
        val outside = section.filter { !HarmonyChords.holds(song, it.first) }.sumOf { it.second }
        if (OWN_SHARE[1] * outside < OWN_SHARE[0] * weight) return null  // the song's own notes: nothing modulated
        val theirs = score(song.tonic, listOf(section))
        if (own.score <= theirs || 10 * (own.score - theirs) < theirs) return null
        return own.key
    }

    /** read_key: the song's key, read from its sections with their lifts read back down; null for nothing to read. */
    fun read(sections: List<List<Pair<Chord, Long>>>): KeyReading? = reading(sections, null)

    /** read_flat: the key of chords given with no sections, their start and end counting for at most FLAT_EDGE of
     * their weight, or their whole weight when they are one loop played over whole at least twice. */
    fun readFlat(chords: List<Pair<Chord, Long>>): KeyReading? {
        val whole = chords.sumOf { it.second }
        val tokens = held(chords).map { it.first }
        if (tokens.size > 1 && HarmonyProgressions.period(tokens) < tokens.size) return reading(listOf(chords), EIGHTHS * whole)
        return reading(listOf(chords), Math.floorDiv(EIGHTHS * whole * FLAT_EDGE[0], FLAT_EDGE[1].toLong()))
    }

    /** _read. */
    private fun reading(sections: List<List<Pair<Chord, Long>>>, edge: Long?): KeyReading? {
        val lifts = findLifts(sections)
        val secs = lowered(sections, lifts)
        val found = tonics(secs, edge) ?: return null
        val chords = secs.flatten()
        val whole = chords.sumOf { it.second }
        val isBlues = blues(found.best, chords, whole)
        val (mode, fit) = if (isBlues) "ionian" to bluesHeld(found.best, chords) else mode(found.best, chords)
        val runner = Key(found.second, if (blues(found.second, chords, whole)) "ionian" else mode(found.second, chords).first)
        val key = Key(found.best, mode)
        val rooted = chords.any { it.first.root == found.best && !diminished(it.first) }
        val margin = if (rooted) maxOf(0L, found.score - found.secondScore) else 0L
        // One section's own key is the song's: none to read again (and no reading reads itself).
        val own = if (secs.size > 1) sectionKeys(sections, key, lifts) else listOf(null)
        return KeyReading(key, isBlues, found.score, runner, margin, Math.floorDiv(1000 * fit, whole), lifts, own)
    }
}
