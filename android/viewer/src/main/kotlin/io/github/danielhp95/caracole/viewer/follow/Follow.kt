package io.github.danielhp95.caracole.viewer.follow

import io.github.danielhp95.caracole.core.fuzz.Fuzz
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.py.PyFormat
import io.github.danielhp95.caracole.core.py.PyHtml
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyRegex
import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.viewer.autochords.AutoSheet
import io.github.danielhp95.caracole.viewer.autochords.Heard
import io.github.danielhp95.caracole.viewer.autochords.bisectLeft
import io.github.danielhp95.caracole.viewer.autochords.bisectRight
import io.github.danielhp95.caracole.viewer.autochords.pySortedSet
import io.github.danielhp95.caracole.viewer.sung.Sung
import io.github.danielhp95.caracole.viewer.theory.Chord
import io.github.danielhp95.caracole.viewer.theory.Theory
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import kotlin.math.abs

/**
 * web/follow.py: what a sheet's page needs to follow its song's recording by, beat by beat ([following]), of what the
 * models heard in it ([Heard]) and of the page's own lines and chords, read back from its bytes ([drawnOf]); function
 * for function, each rule and its reason said there. Pure: no database, no file, no clock.
 *
 * Every time is in milliseconds of the recording, every beat an index into `beats`. Held to Python's answers by
 * vectors/viewer/follow.jsonl (tests/test_conformance_follow.py).
 */
object Follow {
    private const val LONGEST = 4 * 3600.0
    private const val QUICKEST = 0.1
    private const val CLEARLY = 0.15
    private const val KINDS = 3
    private const val HARDLY = 0.25
    private const val LONG = 1.75
    private const val AGAIN = 2

    // --- the page, read back --------------------------------------------------------------------------------------

    /** A line the page draws: its [words], "" for one of chords alone; its [chords], each an index into the data's
     * `chords`; and whether it is a row of [bars]. */
    data class Line(val words: String, val chords: List<Int>, val bars: Boolean)

    /** A sheet as its page holds it: its [chords] as written (null for a name that is no chord), its own [capo], the
     * [lines] of its song, and the line [sung] from each time on, on the lyrics' clock. */
    class Drawn(val chords: List<Chord?>, val capo: Int, val lines: List<Line>, val sung: List<Pair<Long, Int?>>)

    private val DATA = PyRegex.compile("""(?s)<script type="application/json" id="song">(.*?)</script>""")
    private val SECTION = PyRegex.compile("""(?s)<section class="sec[^"]*">(.*?)</section>""")
    private val LINE = PyRegex.compile("""(?s)<p class="l([^"]*)">(.*?)</p>""")
    private val CHORD = PyRegex.compile("""<b class="c" data-c="(\d+)"""")
    private val NO_WORDS = PyRegex.compile("""(?s)<([bi]) [^>]*>.*?</\1>|<[^>]*>""")

    /** drawn_of: the sheet of a [page] caracole wrote, read back; null for bytes that hold no such sheet. */
    fun drawnOf(page: ByteArray): Drawn? {
        val text = PyText.utf8(page) ?: return null
        val found = PyRe.search(DATA, text) ?: return null
        return try {
            val data = PyJson.loads(found.groupValues[1]).jsonObject
            val chords = data.getValue("chords").jsonArray.map { c -> if (c is JsonNull) null else written(c.jsonArray) }
            val sung = (data["sung"] as? JsonArray).orEmpty()
                .map { it.jsonArray[0].jsonPrimitive.long to it.jsonArray[1].jsonPrimitive.intOrNull }
            val lines = PyRe.finditer(SECTION, text).flatMap { PyRe.finditer(LINE, it.groupValues[1]) }.map { m ->
                val (kind, body) = m.destructured
                val kinds = kind.split(' ')
                Line(if ("chords" in kinds) "" else PyHtml.unescape(PyRe.sub(NO_WORDS, body) { "" }),
                     PyRe.findall(CHORD, body).map(String::toInt), "bars" in kinds)
            }.toList()
            Drawn(chords, (data["capoSheet"] as? JsonPrimitive)?.intOrNull ?: 0, lines, sung)
        } catch (_: RuntimeException) {  // no page of caracole's
            null
        }
    }

    /** A chord of the data's `chords`, `[root, suffix, bass, …]`, as the page read it off the sheet. */
    private fun written(c: JsonArray): Chord? =
        chord(c[0].jsonPrimitive.int, c[1].jsonPrimitive.content)?.copy(bass = c[2].jsonPrimitive.intOrNull)

    private fun chord(root: Int, suffix: String): Chord? = Theory.parseChord(Theory.SHARPS[root] + suffix, strict = false)

    // --- the beats, the bars and the chords ----------------------------------------------------------------------

    /** What was heard, on its beats: each beat's time; the beats that begin a bar; and the chord sounding from each
     * beat it changes on, by the name it was heard by, null where none sounds. */
    private class Beats(val at: List<Long>, val bars: List<Int>, val chords: List<Pair<Int, String?>>) {
        val times: List<Double> = at.map(Long::toDouble)
        val gap: Double = AutoSheet.median(times.zipWithNext { a, b -> b - a })
    }

    /** beats_of: [heard] on its beats, or null where there are none to follow. */
    private fun beatsOf(heard: Heard): Beats? {
        val times = heard.chords.flatMap { listOf(it.start, it.end) } + heard.beats + heard.downbeats
        if (!times.all { it in 0.0..LONGEST }) return null
        val found = pySortedSet(heard.beats)
        if (found.size < 2 || AutoSheet.median(found.zipWithNext { a, b -> b - a }) < QUICKEST) return null
        val segments = AutoSheet.snapToBeats(heard.chords, heard.beats)
        val grid = AutoSheet.beatGrid(heard.beats, segments.maxOfOrNull { it.end } ?: 0.0)
        val index = HashMap<Double, Int>()
        grid.forEachIndexed { k, t -> index[t + 0.0] = k }  // + 0.0: -0.0 and 0.0 one, as Python's keys
        fun at(t: Double) = index.getValue(t + 0.0)
        val bars = AutoSheet.barStarts(grid, segments.map { it.start }, heard.downbeats).map(::at).distinct().sorted()
        val chords = ArrayList<Pair<Int, String?>>()
        for (s in segments) {
            if (chords.isNotEmpty() && chords.last().first == at(s.start)) chords.removeAt(chords.size - 1)  // no rest before it
            chords += at(s.start) to s.label
            chords += at(s.end) to null
        }
        return Beats(grid.map { PyFormat.roundHalfEven(it * 1000) }, bars, chords)
    }

    /** What a chord is to the eye that follows it (`_key`): its root, and the third above it in semitones, null for one
     * with none (sus4, 5). */
    private data class Kind(val root: Int, val third: Int?) {
        /** `_alike`: a Dsus4 is the D or the Dm beside it. */
        fun like(other: Kind) = root == other.root && (third == other.third || third == null || other.third == null)
    }

    private fun kind(chord: Chord, down: Int = 0) =
        Kind(Math.floorMod(chord.root - down, 12), listOf(4, 3).firstOrNull { it in chord.intervals })

    /** offset: how many semitones the recording sounds above the chords the sheet writes, 0 to 11. */
    private fun offset(beats: Beats, drawn: Drawn): Int {
        val capo = Math.floorMod(drawn.capo, 12)
        val written = drawn.chords.filterNotNull().map { kind(it) }
        val ends = beats.chords.drop(1).map { it.first } + (beats.at.size - 1)
        val held = LinkedHashMap<Kind, Long>()
        for ((n, heard) in beats.chords.withIndex()) {
            val chord = heard.second?.let { Theory.parseChord(it, strict = false) } ?: continue
            held.merge(kind(chord), beats.at[ends[n]] - beats.at[heard.first], Long::plus)
        }
        val total = held.values.sum()
        if (written.isEmpty() || total == 0L) return capo
        fun fits(k: Int): List<Long> = held.filterKeys { heard ->
            val down = Kind(Math.floorMod(heard.root - k, 12), heard.third)
            written.any { it.like(down) }
        }.values.toList()
        val shares = (0 until 12).map { fits(it).sum().toDouble() / total }
        val best = (0 until 12).maxWithOrNull(compareBy({ shares[it] },
                                                        { -minOf(Math.floorMod(it - capo, 12), Math.floorMod(capo - it, 12)) }))!!
        val kinds = fits(best).count { it >= total / 50.0 } + if (shares[capo] < HARDLY) 1 else 0
        return if (kinds >= KINDS && shares[best] >= shares[capo] + CLEARLY) best else capo
    }

    /** A chord heard as the sheet names it (`_named`): the sheet's [own], an index into the data's `chords`, else its
     * root and suffix, the page's to spell. */
    private data class Named(val own: Int?, val root: Int = 0, val suffix: String = "") {
        fun json(): JsonElement = own?.let(::JsonPrimitive) ?: JsonArray(listOf(JsonPrimitive(root), JsonPrimitive(suffix)))
    }

    private fun named(name: String, down: Int, drawn: Drawn): Named? {
        val chord = Theory.parseChord(name, strict = false) ?: return null
        val heard = kind(chord, down)
        val own = drawn.chords.withIndex().filter { (_, c) -> c != null && kind(c).like(heard) }
        if (own.isNotEmpty() && own.mapNotNull { kind(it.value!!).third }.distinct().size <= 1) {
            return Named(own.minWith(compareBy({ it.value!!.intervals != chord.intervals },
                                               { it.value!!.quality != "" && it.value!!.quality != "m" },
                                               { it.value!!.bass != null })).index)
        }
        return Named(null, heard.root, chord.suffix)
    }

    // --- the lines ------------------------------------------------------------------------------------------------

    /** lines_of: the page's lines on the recording's clock, [shift] seconds after the lyrics', those that come back
     * among the song's [timed] ones lit again; null for a page with none, or lyrics not timed for this recording. */
    private fun linesOf(drawn: Drawn, timed: List<Pair<Double, String>>, shift: Double?): List<Pair<Long, Int?>>? {
        if (shift == null || drawn.sung.isEmpty()) return null
        val moved = PyFormat.roundHalfEven(shift * 1000)
        val again = sungAgain(drawn, timed)
        return drawn.sung.map { (ms, n) -> ms + moved to (n ?: again[ms]) }
    }

    /** `_sung_again`: the sheet's line for each timed line, by its time, that the page's own match left out and that
     * comes back. */
    private fun sungAgain(drawn: Drawn, timed: List<Pair<Double, String>>): Map<Long, Int> {
        val lit = HashMap<Long, Int>()
        val left = HashSet<Long>()
        for ((ms, n) in drawn.sung) if (n == null) left += ms else lit[ms] = n
        val keys by lazy(LazyThreadSafetyMode.NONE) { drawn.lines.map { Sung.lineKey(it.words) } }
        val out = HashMap<Long, Int>()
        val run = ArrayList<Pair<Long, String>>()
        var near = 0  // the sheet's line lit before the run
        for (line in timed + null) {
            val ms = line?.first?.takeIf { it >= 0.0 && it < Sung.MAX_SECONDS }?.let { PyFormat.roundHalfEven(it * 1000) }
            if (ms != null && ms in left) {
                val words = Sung.lineKey(line.second)
                if (words.isNotEmpty()) run += ms to words
            } else if (line == null || ms != null && ms in lit) {
                if (run.size >= AGAIN) comeBack(keys, run.toList(), near, out)
                run.clear()
                near = lit[ms] ?: near
            }
        }
        return out
    }

    /** One pair of a way down the sheet ([comeBack]): the run's line [j] on the sheet's line [i], after [before]. */
    private class Way(val j: Int, val i: Int, val before: Way?)

    /** The best way so far to end on a sheet line: how many lines, and the first of them (the lower, the closer
     * together). */
    private class Ending(val count: Int, val first: Int, val way: Way?) {
        fun over(other: Ending?) = other == null || count > other.count || count == other.count && first > other.first
    }

    /** `_come_back`: into [out], by their times, the sheet's lines ([keys]: their words) that [run] sings again. */
    private fun comeBack(keys: List<String>, run: List<Pair<Long, String>>, near: Int, out: MutableMap<Long, Int>) {
        val ending = arrayOfNulls<Ending>(keys.size)
        for ((j, sung) in run.withIndex()) {
            var above: Ending? = null
            val row = ArrayList<Pair<Int, Ending>>()
            for ((i, own) in keys.withIndex()) {
                if (own.isNotEmpty() && Fuzz.ratio(own, sung.second) >= Sung.LINE_MATCH) {
                    row += i to Ending((above?.count ?: 0) + 1, above?.first ?: i, Way(j, i, above?.way))
                }
                val here = ending[i]
                if (here != null && here.over(above)) above = here
            }
            for ((i, found) in row) if (found.over(ending[i])) ending[i] = found
        }
        val best = ending.withIndex().filter { it.value != null }.maxWithOrNull(
            compareBy({ it.value!!.count }, { it.value!!.count - (it.index - it.value!!.first) },
                      { -abs(it.value!!.first - near) }))?.value
        if (best == null || best.count < AGAIN) return
        val pairs = generateSequence(best.way) { it.before }.toList().asReversed()
        var start = 0
        var last = near
        for (pair in pairs + null) {
            val j = pair?.j ?: run.size
            if (j - start >= AGAIN) comeBack(keys, run.subList(start, j), last, out)
            if (pair != null) {
                out[run[j].first] = pair.i
                last = pair.i
            }
            start = j + 1
        }
    }

    // --- the chords of a line sung -------------------------------------------------------------------------------

    /** Chords one after another, neighbours alike as one: what they are, and what is [held] of them. */
    private class Group<T>(var kind: Kind, val held: T)

    /** `_join`: [kind] put after [groups]: into the last one where that is alike, else as one of its own. */
    private fun <T> join(groups: MutableList<Group<T>>, kind: Kind, held: () -> T): Group<T> {
        val last = groups.lastOrNull()
        if (last == null || !last.kind.like(kind)) return Group(kind, held()).also { groups += it }
        last.kind = Kind(kind.root, last.kind.third ?: kind.third)
        return last
    }

    /** What is lit from a beat on: the chords of line [n] at [places], none in a rest. */
    private data class Lit(val n: Int, val places: List<Int>)

    /** marks_of: the chords lit on the page from each beat on, and null where they go out. */
    private fun marksOf(drawn: Drawn, beats: Beats, lines: List<Pair<Long, Int?>>?,
                        chords: List<Pair<Int, Named?>>): List<Pair<Int, Lit?>> {
        if (lines.isNullOrEmpty() || chords.isEmpty()) return emptyList()
        val heard = ArrayList<Group<Int>>()  // the chords heard one after another, rests aside, each by its first beat
        val which = chords.map { (beat, named) ->  // for each of [chords], the one it is, or null for a rest
            val chord = named?.let { if (it.own != null) drawn.chords[it.own] else chord(it.root, it.suffix) }
            if (chord == null) null else {
                join(heard, kind(chord)) { beat }
                heard.size - 1
            }
        }
        val changes = chords.map { it.first }
        val half = beats.gap / 2
        val ends = lines.drop(1).map { it.first.toDouble() } + (beats.times.last() + 2 * half)
        val lengths = lines.zip(ends) { line, end -> end - line.first }
        val long = LONG * AutoSheet.median(lengths)
        val written = lines.map { (_, n) -> writtenIn(drawn, n) }
        val lit = arrayOfNulls<Lit>(beats.at.size)
        var early: Int? = null  // the chord the last line left to this one
        for (k in lines.indices) {
            val own = written[k]
            val left = early
            early = null
            if (own.isEmpty()) continue
            val first = bisectLeft(beats.times, lines[k].first - half)
            val last = bisectLeft(beats.times, ends[k] - half)
            val at = bisectRight(changes, first) - 1
            val ringing = if (at >= 0) which[at] else null
            val starts = when {
                ringing == null -> listOf(heard.indexOfFirst { it.held >= first }.takeIf { it >= 0 } ?: heard.size)
                heard[ringing].held < first -> listOf(ringing, ringing + 1)
                else -> listOf(ringing)
            }
            for (s in starts) {
                val after = s + own.size
                if (after > heard.size || heard[s].held >= last || own.indices.any { !own[it].kind.like(heard[s + it].kind) }) {
                    continue
                }
                val to = if (after < heard.size) minOf(heard[after].held, last) else last
                if (to < last && lengths[k] <= long) {  // a chord heard that the line doesn't write: its next line's, or none
                    val follows = written.getOrNull(k + 1).orEmpty()
                    val more = heard.getOrNull(after + 1)?.held ?: last
                    if (more < last || follows.isEmpty() || !follows[0].kind.like(heard[after].kind)) continue
                    early = after
                }
                val start = if (s == left) heard[s].held else maxOf(heard[s].held, first)
                for (e in bisectRight(changes, start) - 1 until changes.size) {
                    if (changes[e] >= to) break
                    val group = which[e]
                    for (beat in maxOf(changes[e], start) until minOf(changes.getOrElse(e + 1) { to }, to)) {
                        lit[beat] = Lit(lines[k].second!!, if (group == null) emptyList() else own[group - s].held)
                    }
                }
                break
            }
        }
        return lit.indices.filter { lit[it] != lit.getOrNull(it - 1) }.map { it to lit[it] }
    }

    /** `_written`: line [n]'s chords one after another, each with its places in the line; none for no line, a row of
     * bars, or one that writes a name that is no chord. */
    private fun writtenIn(drawn: Drawn, n: Int?): List<Group<MutableList<Int>>> {
        val line = n?.let { drawn.lines.getOrNull(it) }
        if (line == null || line.bars) return emptyList()
        val out = ArrayList<Group<MutableList<Int>>>()
        for ((j, c) in line.chords.withIndex()) {
            val chord = drawn.chords[c] ?: return emptyList()
            join(out, kind(chord)) { ArrayList() }.held += j
        }
        return out
    }

    // --- the whole -------------------------------------------------------------------------------------------------

    /** following: what [drawn]'s page follows its recording by, as the page reads it: `beats`, `bars`, `chords`, `lines`
     * and `marks`, or its `lines` alone where nothing was [heard] to follow. [timed] and [shift]: the song's timed lines
     * and the seconds they are moved by to the recording's clock; [auto]: the page is the sheet made of this hearing. */
    fun following(drawn: Drawn, heard: Heard?, timed: List<Pair<Double, String>>, shift: Double?,
                  auto: Boolean): Map<String, JsonElement> {
        var lines = linesOf(drawn, timed, shift)
        val beats = heard?.let(::beatsOf) ?: return mapOf("lines" to json(lines))
        if (lines != null) {
            val on = HashMap<Long, Long>()  // a bar's time was rounded twice
            for (ms in beats.at) for (near in ms - 2..ms + 2) on[near] = ms
            lines = lines.map { (ms, n) -> (if (n != null && drawn.lines[n].bars) on[ms] ?: ms else ms) to n }
        }
        val down = if (auto) 0 else offset(beats, drawn)
        val chords = ArrayList<Pair<Int, Named?>>()
        for ((beat, name) in beats.chords) {
            val chord = name?.let { named(it, down, drawn) }
            if (chords.isEmpty() || chords.last().second != chord) chords += beat to chord
        }
        val marks = marksOf(drawn, beats, lines, chords)
        // The grid closes where the last chord ends, which is no beat unless one was heard there.
        val count = beats.at.size - if (heard.beats.any { PyFormat.roundHalfEven(it * 1000) == beats.at.last() }) 0 else 1
        return linkedMapOf(
            "beats" to JsonArray(beats.at.take(count).map(::JsonPrimitive)),
            "bars" to JsonArray(beats.bars.filter { it < count }.map(::JsonPrimitive)),
            "chords" to JsonArray(chords.filter { it.first < count }.map { (beat, chord) ->
                JsonArray(listOf(JsonPrimitive(beat), chord?.json() ?: JsonNull)) }),
            "lines" to json(lines),
            "marks" to JsonArray(marks.filter { it.first < count }.map { (beat, lit) ->
                JsonArray(listOf(JsonPrimitive(beat), lit?.let { JsonPrimitive(it.n) } ?: JsonNull,
                                 JsonArray(lit?.places.orEmpty().map(::JsonPrimitive)))) }))
    }

    private fun json(lines: List<Pair<Long, Int?>>?): JsonElement = lines?.let {
        JsonArray(it.map { (ms, n) -> JsonArray(listOf(JsonPrimitive(ms), n?.let(::JsonPrimitive) ?: JsonNull)) })
    } ?: JsonNull
}
