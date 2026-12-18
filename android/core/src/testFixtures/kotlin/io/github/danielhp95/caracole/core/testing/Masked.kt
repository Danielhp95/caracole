package io.github.danielhp95.caracole.core.testing

import java.security.MessageDigest

/**
 * A page as the corpus holds it, tests/helpers/corpus.py's `masked`: the first occurrence of each stylesheet and
 * script it inlines, `(name, text)`, as `\u0000asset:NAME\u0000`, then each policy hash `'sha256-…'` as
 * `'sha256-\u0000hash\u0000'`. The phone copies those files byte for byte, so a page vector holds what the phone
 * assembles around them, and a stylesheet or script edited moves no vector.
 */
object Masked {
    const val HASH = "'sha256-\u0000hash\u0000'"

    fun asset(name: String) = "\u0000asset:$name\u0000"

    /** [page] masked; an asset of [assets] it doesn't inline is an error unless [anyOf] (then passed over). */
    fun page(page: String, assets: List<Pair<String, String>>, anyOf: Boolean = false): String {
        var out = page
        for ((name, text) in assets) {
            val at = if (text.isEmpty()) -1 else out.indexOf(text)
            if (at < 0) {
                if (anyOf) continue
                throw AssertionError("the page inlines no $name")
            }
            out = out.substring(0, at) + asset(name) + out.substring(at + text.length)
        }
        return hashes(out)
    }

    /** The SHA-256 (hex) of [page] masked, as a record's `masked`. */
    fun digest(page: String, assets: List<Pair<String, String>>, anyOf: Boolean = false): String =
        sha256(page(page, assets, anyOf))

    /** [text] with each `'sha256-<base64>'` as [HASH]. */
    fun hashes(text: String): String {
        val out = StringBuilder()
        var at = 0
        while (true) {
            val start = text.indexOf("'sha256-", at)
            if (start < 0) break
            var end = start + "'sha256-".length
            while (end < text.length && (text[end] in 'A'..'Z' || text[end] in 'a'..'z' || text[end] in '0'..'9' ||
                    text[end] == '+' || text[end] == '/')) end++
            val body = end - start - "'sha256-".length
            var pad = 0
            while (pad < 2 && end < text.length && text[end] == '=') { end++; pad++ }
            if (body > 0 && end < text.length && text[end] == '\'') {
                out.append(text, at, start).append(HASH)
                at = end + 1
            } else {
                out.append(text, at, start + 1)
                at = start + 1
            }
        }
        return out.append(text, at, text.length).toString()
    }

    fun sha256(text: String): String =
        MessageDigest.getInstance("SHA-256").digest(text.toByteArray()).joinToString("") { "%02x".format(it) }
}
