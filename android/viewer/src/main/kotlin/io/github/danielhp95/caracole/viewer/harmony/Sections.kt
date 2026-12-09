package io.github.danielhp95.caracole.viewer.harmony

import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.viewer.ViewerData
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/**
 * viewer/sections.py, function for function: a sheet's sections by their labels, what kind of section a label names in
 * every language the owner's library has ([sectionKind]) and its number ([sectionNumber]), the section a chordless
 * one plays ([fillFrom]) and the song's form ([songForm]). Its tables are harmony.json's `sections` (`_FOLDED`, the
 * synonyms folded and cut as [words] cuts a label); sections.py's docstring says why each rule is as it is. A label is
 * folded with core's Normalize.fold and cut with ASCII tests alone, so no JDK or ICU text API reads it. Every answer
 * held by vectors/harmony/sections.jsonl (HarmonyReadReplay).
 *
 * A section's number past a Long reads as Long.MAX_VALUE, which sections.py's section_number gives too; a number of
 * 1, none, or more than 1 is all [fillFrom] and [songForm] ask of it.
 */
object Sections {
    private val json: JsonObject by lazy { ViewerData.table("harmony").getValue("sections").jsonObject }
    private fun strings(name: String): List<String> = json.getValue(name).jsonArray.map { it.jsonPrimitive.content }

    val KINDS: List<String> by lazy { strings("KINDS") }
    val LETTERS: List<String> by lazy { strings("LETTERS") }
    /** _FOLDED: each phrase of SYNONYMS folded and cut, its words joined by one space, to its kind. */
    private val FOLDED: Map<String, String> by lazy {
        json.getValue("_FOLDED").jsonObject.mapValues { it.value.jsonPrimitive.content }
    }
    private val MODIFIERS: Set<String> by lazy { strings("_MODIFIERS").toSet() }
    private val PUNCTUATION: Set<Int> by lazy { strings("_PUNCTUATION").map { Py.codePoints(it)[0] }.toSet() }
    private val TIMES: Set<String> by lazy { strings("_TIMES").toSet() }
    /** _REPEATS: a word after a number that makes it a repeat's ("Coro (2 veces)", "Chorus 2 times"). */
    private val REPEATS: Set<String> by lazy { strings("_REPEATS").toSet() }
    private val LONGEST: Int by lazy { FOLDED.keys.maxOf { it.split(" ").size } }
    val TWELVE_BAR: String by lazy { json.getValue("TWELVE_BAR").jsonPrimitive.content }
    private val LEFT_OUT: Set<String> by lazy { strings("_LEFT_OUT").toSet() }
    private val FORMS: Set<String> by lazy { strings("_FORMS").toSet() }

    private fun asciiLetter(cp: Int): Boolean = cp in 'a'.code..'z'.code || cp in 'A'.code..'Z'.code
    private fun asciiDigit(cp: Int): Boolean = cp in '0'.code..'9'.code
    private fun digits(word: String): Boolean = word.isNotEmpty() && word.all { it in '0'..'9' }

    /** _words: a folded label cut into words: ASCII letter runs, ASCII digit runs, every other character alone. */
    private fun words(label: String): List<String> {
        val words = ArrayList<String>()
        val run = StringBuilder()
        var runLetters = false
        for (cp in Py.codePoints(label)) {
            val ascii = cp < 0x80
            val kind = if (ascii && asciiLetter(cp)) 'a' else if (ascii && asciiDigit(cp)) 'd' else ' '
            if (run.isNotEmpty() && (kind == ' ' || kind != (if (runLetters) 'a' else 'd'))) {
                words += run.toString()
                run.setLength(0)
            }
            if (kind != ' ') {
                if (run.isEmpty()) runLetters = kind == 'a'
                run.appendCodePoint(cp)
            } else if (!ascii && cp !in PUNCTUATION) {
                words += StringBuilder().appendCodePoint(cp).toString()
            }
        }
        if (run.isNotEmpty()) words += run.toString()
        return words
    }

    private class Phrase(val start: Int, val end: Int, val kind: String)

    /** _phrase: the longest run of [words] that is a phrase of _FOLDED, then the earliest; a modifier's only when no
     * other is there. */
    private fun phrase(words: List<String>): Phrase? {
        for (modifiers in listOf(false, true)) {
            for (size in minOf(LONGEST, words.size) downTo 1) {
                for (start in 0..words.size - size) {
                    val phrase = words.subList(start, start + size).joinToString(" ")
                    val kind = FOLDED[phrase]
                    if (kind != null && (phrase in MODIFIERS) == modifiers) return Phrase(start, start + size, kind)
                }
            }
        }
        return null
    }

    private const val LETTER_EDGES = " \t:.[]()"

    private fun letter(label: String): String? {
        val bare = label.trim { it in LETTER_EDGES }
        return if (bare in LETTERS) bare else null
    }

    /** section_kind: the kind of section [label] names (one of [KINDS]), or its letter (one of [LETTERS]); null for
     * none or a label not known. */
    fun sectionKind(label: String?): String? {
        if (label == null) return null
        letter(label)?.let { return it }
        return phrase(words(Normalize.fold(label)))?.kind
    }

    /** section_number: the section's number its label gives ("Verse 2", "2nd Verse"), never a repeat's ("Chorus
     * x2", "Coro (2 veces)") nor a digit of its kind's name ("Middle 8"); null for none. */
    fun sectionNumber(label: String?): Long? {
        if (label == null) return null
        val folded = Normalize.fold(label)
        val words = words(folded)
        val found = phrase(words)
        // Where each word ends in the folded label, to tell "2x" (a repeat) from "2 x".
        val ends = IntArray(words.size)
        var at = 0
        for ((i, word) in words.withIndex()) {
            at = folded.indexOf(word, at) + word.length
            ends[i] = at
        }
        for ((i, word) in words.withIndex()) {
            if (!digits(word) || (found != null && i >= found.start && i < found.end)) continue
            if (i > 0 && words[i - 1] in TIMES) continue
            if (i + 1 < words.size && words[i + 1] in TIMES && folded.startsWith(words[i + 1], ends[i])) continue
            if (i + 1 < words.size && words[i + 1] in REPEATS) continue
            return word.toLongOrNull() ?: Long.MAX_VALUE
        }
        return null
    }

    /** fill_from: for each (label, has chords), the index of the section a chordless one of a known kind plays: the
     * first earlier one of that kind with chords, numbered 1 or not at all; null for every other section. */
    fun fillFrom(sections: List<Pair<String?, Boolean>>): List<Int?> {
        val read = sections.map { (label, _) -> sectionKind(label) to sectionNumber(label) }
        return sections.indices.map { i ->
            val kind = read[i].first
            if (sections[i].second || kind == null) {
                null
            } else {
                (0 until i).firstOrNull { j ->
                    sections[j].second && read[j].first == kind && (read[j].second == null || read[j].second == 1L)
                }
            }
        }
    }

    /** song_form: the song's form from its sections' [labels] and their progressions' [names] (Harmony's
     * CATALOGUE's): "12-bar", "AABA", "ABAC" or null. */
    fun songForm(labels: List<String?>, names: List<String?>): String? {
        if (TWELVE_BAR in names) return "12-bar"
        val letters = ArrayList<String>()
        var beforeFirst: String? = null  // the letter played before the last Ending 1
        for (label in labels) {
            val kind = sectionKind(label)
            val number = sectionNumber(label)
            if (kind in LETTERS) {
                letters += kind!!
            } else if (kind == "ending") {
                if (number == 1L) {
                    beforeFirst = letters.lastOrNull()
                } else if (number != null && number > 1L) {
                    if (beforeFirst == null) return null
                    letters += beforeFirst
                }
            } else if (kind !in LEFT_OUT) {
                return null
            }
        }
        val form = letters.joinToString("")
        return if (form in FORMS) form else null
    }

    /** plays: how often each loop is played across the song: the repeats of every section that plays it, by its key,
     * from (key, repeats) in the sheet's order. */
    fun plays(loops: List<Pair<String, Int>>): Map<String, Int> {
        val found = LinkedHashMap<String, Int>()
        for ((key, repeats) in loops) found[key] = (found[key] ?: 0) + repeats
        return found
    }
}
