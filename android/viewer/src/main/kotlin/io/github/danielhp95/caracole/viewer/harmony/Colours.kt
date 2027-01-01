package io.github.danielhp95.caracole.viewer.harmony

import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyRegex
import io.github.danielhp95.caracole.core.py.PyUnicode
import io.github.danielhp95.caracole.viewer.ViewerData
import io.github.danielhp95.caracole.viewer.theory.Key
import io.github.danielhp95.caracole.viewer.theory.Theory
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.util.Collections
import java.util.concurrent.ConcurrentHashMap

/**
 * viewer/colours.py, function for function: a section's harmonic colours (the Mixolydian ♭VII, the double plagal, the
 * Aeolian shuttle, the axis, …) found in its folded loop played at least twice across the song, as rules stated as
 * data ([COLOURS], harmony.json's `colours`); colours.py's docstring says what each kind of rule matches and what a
 * colour needs. Chords are compared as HarmonyProgressions compares them (`token`, `merged`, `closed`, `fits`), a
 * numeral cut by harmony.py's own patterns, a mode word with core's Python lower case: no JDK or ICU text API.
 *
 * [CHIPS], the colours the library page offers, are read from harmony.json, never measured here: the dry run that
 * counts them runs on the computer (colours.py's `_chips`, tests/helpers/harmony_survey.py), and [STRUCK] holds each
 * colour its precision check struck, with its reason. Every answer held by vectors/harmony/colours.jsonl
 * (HarmonyReadReplay, ColoursTest).
 */
object Colours {
    /** colours.py's Rule: what a colour matches ([kind], [pattern]'s alternatives, [mode]), what it [needs], and how
     * it is said. */
    class Rule(val id: String, val kind: String, val pattern: List<String>, val mode: String, val needs: String?,
               val name: String, val heardAs: String, val source: String)

    private val json: JsonObject by lazy { ViewerData.table("harmony").getValue("colours").jsonObject }
    private fun strings(e: JsonElement): List<String> = Collections.unmodifiableList(e.jsonArray.map { it.jsonPrimitive.content })
    private fun strings(name: String): List<String> = strings(json.getValue(name))
    private fun text(e: JsonElement?): String? = (e as? JsonPrimitive)?.takeIf { it.isString }?.content

    val COLOURS: List<Rule> by lazy {
        Collections.unmodifiableList(json.getValue("COLOURS").jsonArray.map { row ->
            val r = row.jsonArray
            Rule(r[0].jsonPrimitive.content, r[1].jsonPrimitive.content, strings(r[2]), r[3].jsonPrimitive.content,
                 text(r[4]), r[5].jsonPrimitive.content, r[6].jsonPrimitive.content, r[7].jsonPrimitive.content)
        })
    }

    /** The named schemas an iReal Pro chart gets, and no other colour. */
    val JAZZ: Set<String> by lazy { Collections.unmodifiableSet(LinkedHashSet(strings("JAZZ"))) }

    /** The colours the library page offers, as colours.py's CHIPS (the dry run's shares, from 20‰ to 250‰ of the
     * songs, none struck), in COLOURS' order. */
    val CHIPS: List<String> by lazy { strings("CHIPS") }

    /** The colours the precision check struck, each with its reason (colour_shares.json's `struck`). */
    val STRUCK: Map<String, String> by lazy {
        val struck = json.getValue("shares").jsonObject["struck"] as? JsonObject
        Collections.unmodifiableMap(LinkedHashMap((struck ?: JsonObject(emptyMap())).mapValues { it.value.jsonPrimitive.content }))
    }

    private val MAJOR_THIRD: Set<String> by lazy { strings("_MAJOR_THIRD").toSet() }
    private val DOMINANT: Regex by lazy { PyRegex.compile(json.getValue("_DOMINANT").jsonPrimitive.content) }
    private val THIRDS: Set<Int> by lazy { json.getValue("_THIRDS").jsonArray.map { it.jsonPrimitive.int }.toSet() }
    private val DEGREES: Map<String, Int> by lazy { json.getValue("_DEGREES").jsonObject.mapValues { it.value.jsonPrimitive.int } }
    private val MODE_WORDS: Map<String, String> by lazy { json.getValue("_MODE_WORDS").jsonObject.mapValues { it.value.jsonPrimitive.content } }
    private val POSITIONAL: Set<String> by lazy { strings("_POSITIONAL").toSet() }
    private val STRICT_KINDS: Set<String> by lazy { strings("_STRICT_KINDS").toSet() }
    private val MINOR_OWN: Set<Pair<Int, String>> by lazy {
        json.getValue("_MINOR_OWN").jsonArray.map { it.jsonArray[0].jsonPrimitive.int to it.jsonArray[1].jsonPrimitive.content }.toSet()
    }

    private val NO_TOKEN = HarmonyProgressions.NO_TOKEN

    /** _Want: a pattern's numeral: its token, a ° or ø sign, a dominant seventh, the "V" of any secondary dominant, the third as written. */
    private class Want(val token: Pair<Int, String>, val sign: Boolean, val dominant: Boolean, val secondary: String?,
                       val strict: Boolean = false)

    private fun strict(rule: Rule): Boolean = rule.kind in STRICT_KINDS || (rule.kind == "loop" && rule.needs == "key")

    private val wants = ConcurrentHashMap<Pair<String, Boolean>, Want>()  // the rules' numerals, a few dozen

    private fun want(text: String, strict: Boolean = false): Want = wants.getOrPut(text to strict) {
        if (text.endsWith("/*")) return@getOrPut Want(NO_TOKEN, false, false, text.substring(0, text.length - 2))
        val rest = PyRe.match(HarmonyData.numeral, text)?.groupValues?.get(3) ?: ""
        Want(HarmonyProgressions.token(text), "°" in rest, rest == "7", null, strict)
    }

    /** _parts: a numeral's accidental, roman, extension and slashes; none for a text that is no numeral. */
    private fun parts(text: String): List<String>? = PyRe.match(HarmonyData.numeral, text)?.groupValues?.subList(1, 5)

    /** str.isupper of a roman, whose letters are the pattern's ASCII ones. */
    private fun isUpper(roman: String): Boolean = roman.any { it in 'A'..'Z' } && roman.none { it in 'a'..'z' }

    private fun dominant(text: String): Boolean {
        val p = parts(text) ?: return false
        val rest = p[2]
        return isUpper(p[1]) && "maj" !in rest && "°ø+".none { it in rest } && PyRe.match(DOMINANT, rest) != null
    }

    private fun secondary(text: String, roman: String): Boolean {
        val p = parts(text)
        if (p == null || p[0].isNotEmpty() || p[1] != roman) return false
        return p[3].split("/").drop(1).any { PyRe.match(HarmonyData.romanOnly, it) != null }
    }

    /** _written_secondary: a numeral written as a secondary chord, V of another ("V7/iv"; not an inversion's "I/3"). */
    private fun writtenSecondary(text: String): Boolean {
        val p = parts(text) ?: return false
        return p[3].split("/").drop(1).any { PyRe.match(HarmonyData.romanOnly, it) != null }
    }

    /** _fit: a chord held (its texts as written, its token) fits a pattern's numeral. */
    private fun fit(texts: List<String>, token: Pair<Int, String>, want: Want): Boolean {
        if (want.secondary != null) return texts.any { secondary(it, want.secondary) }
        if (token == NO_TOKEN || !HarmonyProgressions.fits(token, want.token) ||
            (want.strict && token.second != want.token.second)) return false
        if (want.sign && !signed(texts)) return false
        return !want.dominant || texts.any(::dominant)
    }

    /** _signed: a chord held written diminished or half-diminished (° or ø). */
    private fun signed(texts: List<String>): Boolean = texts.any { t -> parts(t)?.let { "°" in it[2] || "ø" in it[2] } == true }

    /** _in_key: a triad the key's own scale makes; in a minor key its V and vii° too. */
    private fun inKey(token: Pair<Int, String>, mode: String): Boolean {
        if (mode !in MAJOR_THIRD && token in MINOR_OWN) return true
        val scale = Theory.SCALES.getValue(mode)
        if (token.first !in scale) return false
        val d = scale.indexOf(token.first)
        val third = Math.floorMod(scale[(d + 2) % 7] - scale[d], 12)
        return token.second == "?" || token.second == (if (third == 4) "M" else "m")
    }

    /** _plr: two triads a neo-Riemannian P, L or R apart. */
    private fun plr(a: Pair<Int, String>, b: Pair<Int, String>, which: String): Boolean {
        if (a.second == "?" || b.second == "?" || a.second == b.second) return false
        val step = Math.floorMod(b.first - a.first, 12)
        return when (which) {
            "P" -> step == 0
            "L" -> step == (if (a.second == "M") 4 else 8)
            else -> step == (if (a.second == "M") 9 else 3)
        }
    }

    /** _Section: each chord held (the numerals written for it), its token and first numeral's index, whether it is
     * played round, its mode, and each numeral's bass. */
    private data class Section(val groups: List<List<String>>, val tokens: List<Pair<Int, String>>, val firsts: List<Int>,
                               val cyclic: Boolean, val mode: String, val bass: List<Long?>) {
        /** How many chords the runs are read on: the cycle's when played round, else every chord held. */
        val sequence: Int = if (cyclic) HarmonyProgressions.closed(tokens).size else tokens.size
    }

    private fun section(texts: List<String>, cyclic: Boolean, mode: String, bass: List<Long?>): Section {
        val merged = HarmonyProgressions.merged(texts)
        val groups = merged.indices.map { n ->
            val end = if (n + 1 < merged.size) merged[n + 1].second else texts.size
            texts.subList(merged[n].second, end).toList()
        }
        return Section(groups, merged.map { it.first }, merged.map { it.second }, cyclic, mode, bass)
    }

    /** _runs: every run of [k] chords held whose j-th chord fits, as the set of its chords; one across the seam of a
     * section played round only with [seam]. */
    private fun runs(sec: Section, k: Int, seam: Boolean = true, fits: (Int, Int) -> Boolean): List<Set<Int>> {
        val m = sec.sequence
        if (k < 1 || k > m) return emptyList()
        val starts = if (sec.cyclic && seam) 0 until m else 0 until m - k + 1
        val found = starts.filter { s -> (0 until k).all { j -> fits(j, (s + j) % m) } }
            .map { s -> (0 until k).map { j -> (s + j) % m }.toSet() }
        if (sec.cyclic || found.isEmpty()) return found
        // Played once: it counts where it is played twice, or ends the section.
        val apart = found.sortedBy { it.min() }
        val twice = apart.size > 1 && apart.maxOf { it.min() } >= apart[0].min() + k
        return if (twice) found else found.filter { it.max() == m - 1 }
    }

    /** _positional: where a loop, run, pair or falls rule matches, as sets of the section's chords held. */
    private fun positional(rule: Rule, sec: Section): List<Set<Int>> {
        val m = sec.sequence
        val found = ArrayList<Set<Int>>()
        val t = sec.tokens
        if (rule.kind == "loop") {
            val cycle = HarmonyProgressions.closed(t)
            val n = cycle.size
            for (alt in rule.pattern) {
                val wants = alt.split(" ").map { want(it, strict(rule)) }
                if (n == wants.size && n >= 2 && (0 until n).any { r ->
                        (0 until n).all { j -> fit(sec.groups[(r + j) % n], cycle[(r + j) % n], wants[j]) }
                    }) {
                    found.add((0 until m).toSet())
                    break
                }
            }
            return found
        }
        if (rule.kind == "falls") {
            for (alt in rule.pattern) {
                val thirds = alt.split(" ")
                found += runs(sec, thirds.size) { j, i ->
                    t[i] != NO_TOKEN && (thirds[j] == "?" || thirds[j] == t[i].second) &&
                        (j == 0 || Math.floorMod(t[i].first - t[Math.floorMod(i - 1, m)].first, 12) == 5)
                }
            }
            return found
        }
        for (alt in rule.pattern) {
            when (alt) {
                "M M" -> found += runs(sec, 2) { j, i ->
                    t[i].second == "M" && (j == 0 ||
                        (Math.floorMod(t[i].first - t[Math.floorMod(i - 1, m)].first, 12) in THIRDS && !inKey(t[i], sec.mode)))
                }
                "P", "L", "R" -> found += runs(sec, 2) { j, i ->
                    val before = t[Math.floorMod(i - 1, m)]
                    t[i] != NO_TOKEN && !signed(sec.groups[i]) && (j == 0 ||
                        (plr(before, t[i], alt) && !(inKey(t[i], sec.mode) && inKey(before, sec.mode))))
                }
                else -> {
                    val wants = alt.split(" ").map { want(it, strict(rule)) }
                    val cadence = rule.id == "deceptive"
                    // a loop on its own last chord: no cadence there
                    if (cadence && fit(sec.groups[0], t[0], wants[wants.size - 1])) continue
                    found += runs(sec, wants.size, seam = !cadence) { j, i -> fit(sec.groups[i], t[i], wants[j]) }
                }
            }
        }
        return found
    }

    /** _pairs: how often the section plays the two chords of [alt] one after the other (across the seam when round). */
    private fun pairs(sec: Section, alt: String): Int {
        val (a, b) = alt.split(" ").map { want(it) }
        val m = sec.sequence
        val ends = if (sec.cyclic) 0 until m else 0 until m - 1
        return ends.count { i ->
            m >= 2 && fit(sec.groups[i], sec.tokens[i], a) && fit(sec.groups[(i + 1) % m], sec.tokens[(i + 1) % m], b)
        }
    }

    private fun bassRun(sec: Section, alt: String): Boolean {
        val words = alt.split(" ")
        if (words.all { it == "x" }) { // one bass under that many chords held in a row
            val held = sec.firsts.map { f -> if (f < sec.bass.size) sec.bass[f] else null }
            return (0 until held.size - words.size + 1).any { i ->
                held[i] != null && (0 until words.size).all { j -> held[i + j] == held[i] }
            }
        }
        val want = words.map { DEGREES[it]?.toLong() }
        val line = ArrayList<Long?>()
        for (b in sec.bass) if (line.isEmpty() || b != line[line.size - 1]) line.add(b)
        return (0 until line.size - want.size + 1).any { i -> line.subList(i, i + want.size) == want }
    }

    /** _matches: a rule that isn't positional matches the section. */
    private fun matches(rule: Rule, sec: Section): Boolean {
        val g = sec.groups
        val t = sec.tokens
        return when (rule.kind) {
            "chord" -> {
                val wants = rule.pattern.map { want(it, true) }
                g.indices.any { i -> wants.any { w -> fit(g[i], t[i], w) } }
            }
            "ending" -> !(t.isNotEmpty() && g[g.size - 1].any(::writtenSecondary)) && rule.pattern.any { alt ->
                val wants = alt.split(" ").map { want(it, true) }
                val last = wants[wants.size - 1]
                t.isNotEmpty() && fit(g[g.size - 1], t[t.size - 1], last) &&
                    wants.dropLast(1).all { w -> (0 until g.size - 1).any { i -> fit(g[i], t[i], w) } }
            }
            "quality" -> g.any { group ->
                group.any { text -> parts(text)?.let { p -> HarmonyChords.tokens(p[2]).any { it in rule.pattern } } == true }
            }
            "count" -> {
                val (first, second, fewer) = rule.pattern.map { pairs(sec, it) }
                first > 0 && first + second > fewer
            }
            "bass" -> rule.pattern.any { bassRun(sec, it) }
            else -> { // blues
                val roots = rule.pattern.map { HarmonyProgressions.token(it).first }.toSet()
                val on = t.count { it.first in roots && (it.second == "M" || it.second == "?") }
                val dominant = t.indices.filter { i -> t[i].first in roots && g[i].any(::dominant) }.map { t[it].first }.toSet()
                t.isNotEmpty() && 4 * on >= 3 * t.size && dominant.size >= 2
            }
        }
    }

    /** _own_mode: the mode of a section's own key as the record says it ("E♭ major", "D Dorian"); null where it names
     * none. */
    private fun ownMode(words: JsonElement?): String? {
        val text = text(words) ?: return null
        val split = Py.split(text)
        if (split.isNotEmpty()) {
            val last = PyUnicode.lower(split[split.size - 1])
            val mode = MODE_WORDS[last] ?: last
            if (mode in Theory.MODES) return mode
        }
        return null
    }

    /** _mode_fits: a rule's `mode` holds for a section read in [mode]: "any", "major" or "minor" by the third, else
     * that mode by its name. */
    private fun modeFits(rule: Rule, mode: String): Boolean = when (rule.mode) {
        "any" -> true
        "major", "minor" -> (rule.mode == "major") == (mode in MAJOR_THIRD)
        else -> rule.mode == mode
    }

    private fun numerals(section: JsonElement?): List<String>? {
        val numerals = (section as? JsonObject)?.get("numerals") as? JsonArray ?: return null
        if (numerals.isEmpty() || numerals.any { (it as? JsonPrimitive)?.isString != true }) return null
        return numerals.map { it.jsonPrimitive.content }
    }

    /** _repeats, held to 2: a whole number above 0 (no bool, no float) or 0, and nothing asks more of it than whether
     * it, or the plays it sums to, is 2 or more, so a number past an Int reads as Python's does. */
    private fun repeats(section: JsonObject): Int {
        val r = section["repeats"] as? JsonPrimitive ?: return 0
        if (r.isString || r is JsonNull) return 0
        val digits = r.content
        if (digits.isEmpty() || digits.any { it !in '0'..'9' }) return 0
        val value = digits.trimStart('0')
        return when {
            value.isEmpty() -> 0
            value == "1" -> 1
            else -> 2
        }
    }

    /** colours_of: each section's colour ids, in COLOURS' order (the ♭VII colour as "flat-seven/mixolydian" or
     * "flat-seven/borrowed"), for the record's `sections` read in the viewer's [key]; none for sections that are no
     * array, and each section none for a key that is none or of no mode. `bass[i]`, where given, is the i-th
     * section's bass under each of its numerals in semitones above its key's tonic (null for none written); a null
     * [bass] is none. */
    fun of(sections: JsonElement?, key: Key?, uncertain: Boolean, auto: Boolean, ireal: Boolean,
           bass: List<List<Long?>?>? = emptyList()): List<List<String>> {
        val given = sections as? JsonArray ?: return emptyList()
        val out = given.map { ArrayList<String>() }
        if (key == null || key.mode !in Theory.MODES) return out
        val loops = given.mapIndexed { i, section ->
            val o = section as? JsonObject
            val k = text(o?.get("key"))
            (k ?: "\u0000$i") to (if (o != null && numerals(o) != null) repeats(o) else 0)
        }
        val played = Sections.plays(loops)
        val ownKey = BooleanArray(given.size) // read in the song's own key: no "in" of its own
        val read = given.mapIndexed { i, s ->
            val texts = numerals(s) ?: return@mapIndexed null
            val o = s as JsonObject
            val mode = ownMode(o["in"])
            ownKey[i] = mode == null
            section(texts, repeats(o) >= 2, mode ?: key.mode, bass?.getOrNull(i) ?: emptyList())
        }
        val v = want("V", true)
        val withV = read.withIndex().any { (i, s) ->
            s != null && ownKey[i] && s.tokens.indices.any { j -> fit(s.groups[j], s.tokens[j], v) }
        }
        for ((i, sec) in read.withIndex()) {
            if (sec == null || played.getValue(loops[i].first) < 2) continue
            for (id in heardIn(sec, uncertain, auto, ireal)) {
                out[i].add(if (id == "flat-seven") (if (withV) "flat-seven/borrowed" else "flat-seven/mixolydian") else id)
            }
        }
        return out
    }

    /** What [heardIn] is asked: a section, and its record's doubt, its audio and its chart. */
    private data class Asked(val section: Section, val uncertain: Boolean, val auto: Boolean, val ireal: Boolean)

    private val heard = Kept<Asked, List<String>>(4096)

    /** _heard_in: the ids of the colours a section has by itself, in COLOURS' order: a song's verses have the same
     * ones. */
    private fun heardIn(sec: Section, uncertain: Boolean, auto: Boolean, ireal: Boolean): List<String> =
        heard.getOrPut(Asked(sec, uncertain, auto, ireal)) {
            val rules = COLOURS.filter { r ->
                modeFits(r, sec.mode) && !(r.needs == "key" && uncertain) &&
                    !(auto && (r.needs == "bass" || r.needs == "extension")) && !(ireal && r.id !in JAZZ)
            }
            val found = LinkedHashMap<String, List<Set<Int>>>()
            for (rule in rules) {
                if (rule.kind in POSITIONAL) {
                    val runs = positional(rule, sec)
                    if (runs.isNotEmpty()) found[rule.id] = runs
                } else if (matches(rule, sec)) {
                    found[rule.id] = emptyList()
                }
            }
            rules.map { it.id }.filter { id ->
                val runs = found[id]
                runs != null && !(runs.isNotEmpty() && runs.all { run ->
                    found.any { (other, theirs) ->
                        other != id && theirs.any { longer -> longer.size > run.size && longer.containsAll(run) }
                    }
                })
            }
        }
}
