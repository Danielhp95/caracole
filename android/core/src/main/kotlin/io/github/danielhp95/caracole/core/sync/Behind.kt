package io.github.danielhp95.caracole.core.sync

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.py.Py
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/**
 * When one side is behind (docs/superpowers/specs/2026-12-04-behind-and-starting.md): the phone's version against the
 * computer's as the last sync learned it (KnownComputer), each read as its leading dotted numbers ("0.9.9-debug+abc"
 * is 0.9.9), compared number by number (a missing one is 0). A computer that named none is an older caracole: behind.
 * A version that can't be read as numbers compares with nothing, and two equal ones say nothing: [of] is null.
 *
 * The words: [said], the sentence a sync's message adds and the Sync sheet's top says; [line], Settings' computer
 * card's line under its name and version; [named], the Sync tab's dot for a screen reader. [once] gives [said] to the
 * first sync that finds a pair of versions, kv [SAID_KV] keeping the pair (a restore keeps it, OwnRecords).
 */
data class Behind(val side: Side, val name: String, val computer: String?, val phone: String) {
    enum class Side { COMPUTER, PHONE }

    /** "Desk's caracole is older (0.9.0). Update it.", "This app is older than Desk's caracole (1.0.0). Update the
     * app.", the version the other side's ("Desk's caracole is older. Update it." of one that names none). */
    val said: String get() = when (side) {
        Side.COMPUTER -> "$name's caracole is older${computer?.let { " ($it)" }.orEmpty()}. Update it."
        Side.PHONE -> "This app is older than $name's caracole ($computer). Update the app."
    }

    /** "Older than this phone's (1.0.0). Update it.", "Newer than this app (0.9.9). Update the app." */
    val line: String get() = when (side) {
        Side.COMPUTER -> "Older than this phone's ($phone). Update it."
        Side.PHONE -> "Newer than this app ($phone). Update the app."
    }

    /** The Sync tab's dot, named. */
    val named: String get() = when (side) {
        Side.COMPUTER -> "The computer's caracole is older"
        Side.PHONE -> "This app is older than the computer's caracole"
    }

    /** As the library page reads it (its `server.behind`, and a comparison's `behind`): [said] and [named]. */
    val json: JsonObject get() = JsonObject(linkedMapOf("said" to JsonPrimitive(said), "named" to JsonPrimitive(named)))

    companion object {
        /** The pair of versions a sync's message said last: `{"phone", "computer"}`. */
        const val SAID_KV = "phone:behind-said"

        private val LEADING = Regex("^[0-9]+(?:[.][0-9]+)*")

        /** [version]'s leading dotted numbers ("1.0.0-debug+abc" is [1, 0, 0]); null for none, or a number too big. */
        fun numbers(version: String): List<Long>? =
            LEADING.find(Py.strip(version))?.value?.split('.')?.map { it.toLongOrNull() ?: return null }

        /** -1, 0 or 1 as [a] is older than, the same as or newer than [b], number by number. */
        fun compare(a: List<Long>, b: List<Long>): Int {
            for (i in 0 until maxOf(a.size, b.size)) {
                val c = (a.getOrElse(i) { 0 }).compareTo(b.getOrElse(i) { 0 })
                if (c != 0) return c
            }
            return 0
        }

        /** Which side is behind, the phone at [phoneVersion] (its versionName) and the computer [known]; null for
         * none known, equal versions, or one that can't be read. */
        fun of(phoneVersion: String, known: KnownComputer.Known?): Behind? {
            known ?: return null
            val mine = numbers(phoneVersion) ?: return null
            val shown = mine.joinToString(".")
            val theirs = known.version ?: return Behind(Side.COMPUTER, known.name, null, shown)
            val other = numbers(theirs) ?: return null
            return when (compare(other, mine)) {
                -1 -> Behind(Side.COMPUTER, known.name, theirs, shown)
                1 -> Behind(Side.PHONE, known.name, theirs, shown)
                else -> null
            }
        }

        /** [of] the computer at [address] (KnownComputer.at), its sentence ([said]) the first time a sync finds that
         * pair of versions, the pair kept; null after, and for none. */
        fun once(db: Db, phoneVersion: String, address: String): String? {
            val behind = of(phoneVersion, KnownComputer.at(db, address)) ?: return null
            val pair = JsonObject(linkedMapOf("phone" to JsonPrimitive(behind.phone),
                                              "computer" to (behind.computer?.let(::JsonPrimitive) ?: JsonNull)))
            val kept = runCatching { db.kvGetJson(SAID_KV) }.getOrNull()
            if (kept == pair) return null
            db.kvSetJson(SAID_KV, pair)
            return behind.said
        }
    }
}
