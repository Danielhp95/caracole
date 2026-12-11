package io.github.danielhp95.caracole.core.ug

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.py.Py

/**
 * ug/directory.py's half the phone holds: UG's artist directory (`ug_directory`, schema 16), every artist UG's letter
 * listings name, by UG's id, with their page's address, their tabs and when caracole last saw them there and read
 * their page. The phone reads no listing and runs no directory pass, the computer's bulk work: it takes the directory
 * from a sync's or a file's index merge (core.index's Merge), searches it (core.search's `directoryArtists`) and finds
 * an artist's page in it ([artistPageFor], the fetch's last place to look). So this is how a row is filed
 * ([artistKeyOf], [formsText]) and filed again after a change to caracole's keys ([ensureCurrentKeys]), and read, with
 * no request. Every call runs inside Database.write.
 */
object UgDirectory {
    /** directory.LETTERS_KEY: each listing's rounds, `{letter: {pages, artists, started, next, done}}`. */
    const val LETTERS_KEY = "ug:directory:letters"

    /** directory.KEYS_KEY: the Normalize.KEY_VERSION the keys were made with. */
    const val KEYS_KEY = "ug:directory:keys"

    /** page_address: an artist page's address from UG's id and its slug: `/artist/{slug}_{id}`, or `/artist/{id}`. */
    fun pageAddress(artistId: Long, slug: String): String =
        "${UgUrls.ARTIST_HOST}/artist/${if (slug.isNotEmpty()) slug + "_" else ""}$artistId"

    /** forms_text: a row's forms, for the prefilter's `LIKE`: its name's (Normalize.nameForms) and its slug's key,
     * each hyphenated and written together, once each, in that order. */
    fun formsText(name: String, slug: String): String {
        val every = (Normalize.nameForms(name) +
            (if (slug.isNotEmpty()) listOf(Normalize.slugKey(slug.replace("_", " "))) else emptyList()))
            .filter { it.isNotEmpty() }
        val forms = LinkedHashSet<String>()
        forms.addAll(every)
        for (f in every) forms.add(f.replace("-", ""))
        return forms.joinToString(" ")
    }

    /** artist_key_of: the key an artist is filed under, as ArtistTabs files a page's tabs: the index's key where
     * their slug is one of its keys (`simon_garfunkel` is `simon-garfunkel`), else their name's slug key ("Song Dongye
     * (宋冬野)" is `song-dongye-宋冬野`), else their slug's, else their id. */
    fun artistKeyOf(db: Db, artistId: Long, name: String, slug: String): String {
        val slugged = if (slug.isNotEmpty()) Normalize.slugKey(slug.replace("_", " ")) else ""
        if (slugged.isNotEmpty() &&
            db.one("SELECT 1 FROM ug_index WHERE artist_key = ? LIMIT 1", slugged) { true } != null
        ) {
            return slugged
        }
        return Normalize.slugKey(name).ifEmpty { slugged }.ifEmpty { artistId.toString() }
    }

    /** ensure_current_keys: every row's key and forms made again from its name after a change to caracole's keys,
     * once (kv [KEYS_KEY]), a row at a time by its id; how many rows changed. */
    fun ensureCurrentKeys(db: Db): Int {
        val version = Normalize.KEY_VERSION.toString()
        if (db.kvGet(KEYS_KEY) == version) return 0
        return db.savepoint("ug_directory_keys") {
            val rows = db.query(
                "SELECT artist_id, name, slug, artist_key, forms FROM ug_directory ORDER BY artist_id",
            ) {
                Row(it.long(0)!!, it.text(1)!!, it.text(2)!!, it.text(3)!!, it.text(4)!!)
            }
            var changed = 0
            for (row in rows) {
                val key = artistKeyOf(db, row.id, row.name, row.slug)
                val forms = formsText(row.name, row.slug)
                if (key != row.key || forms != row.forms) {
                    db.execute("UPDATE ug_directory SET artist_key = ?, forms = ? WHERE artist_id = ?",
                               key, forms, row.id)
                    changed++
                }
            }
            db.kvSet(KEYS_KEY, version)
            changed
        }
    }

    private class Row(val id: Long, val name: String, val slug: String, val key: String, val forms: String)

    /**
     * artist_page_for: the page of the artist the directory names by one of an artist's [keys] (ArtistRoute's
     * `artistKeys`: a song's `[alias]` and its names' forms, its name's own key first), or null. Namesakes: the first
     * of [keys] that names any; then a whole-name match (the key they are filed under, or their name's slug key) before
     * one by a part of their name, and of parts the one that is more of the name; then the most tabs, then the
     * listing's first place, then UG's lowest id. The fetch's last place to look for an artist's page
     * (ArtistPages.knownArtistPage), and [ArtistRoute.artistIsKnown]'s.
     */
    fun artistPageFor(db: Db, keys: List<String>): String? {
        val wanted = LinkedHashSet(keys.filter { it.isNotEmpty() }.map(Normalize::compact)).toList()
        if (wanted.isEmpty()) return null
        var best: Found? = null
        val seen = HashSet<Long>()
        for (key in wanted) {
            // A row names the key only as one of its forms, whole: no limit, which rows holding it inside a longer
            // word would fill first.
            val pattern = "% " + key.replace("%", "").replace("_", "") + " %"
            val rows = db.query(
                "SELECT artist_id, name, slug, place, tabs, artist_key, forms FROM ug_directory " +
                    "WHERE artist_key = ? OR ' ' || forms || ' ' LIKE ? ORDER BY artist_id", key, pattern,
            ) {
                Named(it.long(0)!!, it.text(1)!!, it.text(2)!!, it.long(3)!!, it.long(4)!!, it.text(5)!!,
                      it.text(6)!!)
            }
            for (row in rows) {
                if (row.id in seen) continue
                val forms = Py.split(row.forms).mapTo(HashSet(), Normalize::compact)
                val first = wanted.indexOfFirst { it in forms }
                if (first < 0) continue
                seen += row.id
                val own = setOf(Normalize.compact(row.key), Normalize.compact(Normalize.slugKey(row.name)))
                val whole = maxOf(Py.len(Normalize.compact(row.key)),
                                  Py.len(Normalize.compact(Normalize.slugKey(row.name))), 1)
                val share = if (wanted[first] in own) 1.0 else minOf(Py.len(wanted[first]).toDouble() / whole, 0.99)
                val found = Found(first, -share, -row.tabs, row.place, row.id, pageAddress(row.id, row.slug))
                if (best == null || found < best) best = found
            }
        }
        return best?.url
    }

    private class Named(val id: Long, val name: String, val slug: String, val place: Long, val tabs: Long,
                        val key: String, val forms: String)

    /** artist_page_for's tuple, compared as Python compares it (the id is unique: the address never decides). */
    private data class Found(val first: Int, val share: Double, val tabs: Long, val place: Long, val id: Long,
                             val url: String) : Comparable<Found> {
        override fun compareTo(other: Found): Int =
            compareValuesBy(this, other, Found::first, Found::share, Found::tabs, Found::place, Found::id)
    }
}
