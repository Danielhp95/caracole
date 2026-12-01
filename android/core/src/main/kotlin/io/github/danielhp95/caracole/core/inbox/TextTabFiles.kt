package io.github.danielhp95.caracole.core.inbox

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyInt
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyRegex
import java.math.BigInteger

/** inbox.TextTabFile: a text guitar tab caracole keeps for a song, recorded in `files`: Ultimate Guitar's `tab.txt`
 * ([number] null) or gametabs.net's `gametab-N.txt` ([number] N, Python's int of any size); [path] where it is,
 * relative to the library. */
data class TextTabFile(val songId: Long, val name: String, val path: String, val number: BigInteger?) {
    /** TextTabFile.label: what the Guitar Pro page calls it, "Guitar tab" or "Game music tab 2". */
    val label: String get() = if (number == null) "Guitar tab" else "Game music tab $number"
}

/**
 * inbox.text_tab_files: the text guitar tabs caracole keeps, which the Guitar Pro page converts and plays in the
 * browser (textab.js, copied with guitar.js): `tab.txt` recorded for a version of kind [TAB_KIND], `gametab-N.txt`
 * for one of kind [GAMETAB_KIND]. Held by vectors/web/guitar.jsonl's `caracole.inbox.text_tab_files` records
 * (GuitarReplay).
 */
object TextTabFiles {
    /** inbox.TEXT_TAB_KIND: ug.fetch.TAB_KINDS' one kind. */
    const val TAB_KIND = "tabs"

    /** inbox.GAMETAB_KIND. */
    const val GAMETAB_KIND = "gametab"

    /** inbox.TEXT_TAB. */
    const val TAB = "tab.txt"

    /** inbox.GAMETAB_FILE (`\d` Python's: any decimal digit). */
    private val GAMETAB: Regex = PyRegex.compile("""gametab-(\d+)\.txt""")

    /**
     * inbox.text_tab_files: of the song [songId] or every song's, or the one at [path]; by song, `tab.txt` first, then
     * N (Python's int, of any size), then name (in code points). N is `int()`'s of its digits, of any script; past
     * Python's 4300 digits, its ValueError, an IllegalArgumentException.
     */
    fun of(db: Db, songId: Long? = null, path: String? = null): List<TextTabFile> {
        val sql = StringBuilder("SELECT f.song_id, f.name, f.path, v.kind FROM files f JOIN versions v ON " +
                                    "v.id = f.version_id WHERE v.kind IN (?, ?)")
        val args = mutableListOf<Any?>(TAB_KIND, GAMETAB_KIND)
        if (songId != null) {
            sql.append(" AND f.song_id = ?")
            args.add(songId)
        }
        if (path != null) {
            sql.append(" AND f.path = ?")
            args.add(path)
        }
        val rows = db.query(sql.toString(), *args.toTypedArray()) {
            listOf(it.long(0)!!.toString(), it.text(1)!!, it.text(2)!!, it.text(3)!!)
        }
        val found = ArrayList<TextTabFile>()
        for ((song, name, at, kind) in rows) {
            if (kind == TAB_KIND && name == TAB) {
                found.add(TextTabFile(song.toLong(), name, at, null))
            } else if (kind == GAMETAB_KIND) {
                val m = PyRe.fullmatch(GAMETAB, name) ?: continue
                found.add(TextTabFile(song.toLong(), name, at, number(m.groupValues[1])))
            }
        }
        return found.sortedWith(compareBy<TextTabFile> { it.songId }.thenBy { it.number != null }
                                    .thenBy { it.number ?: BigInteger.ZERO }.thenBy(Py.CODE_POINT_ORDER) { it.name })
    }

    /** int() of a name's digits, of any script; Python's ValueError past its 4300 digits. */
    private fun number(digits: String): BigInteger = PyInt.parse(digits) ?: throw IllegalArgumentException(
        "Exceeds the limit (${PyInt.MAX_DIGITS} digits) for integer string conversion: value has " +
            "${Py.len(digits)} digits; use sys.set_int_max_str_digits() to increase the limit")
}
