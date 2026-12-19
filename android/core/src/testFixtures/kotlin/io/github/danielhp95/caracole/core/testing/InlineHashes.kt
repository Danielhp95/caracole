package io.github.danielhp95.caracole.core.testing

import io.github.danielhp95.caracole.core.web.Inline

/**
 * What a page inlines, read from its bytes, against its Content-Security-Policy: each `<style>`'s text must be allowed
 * by its hash ([Inline.sha256Source]) under `style-src`, and each `<script>`'s that runs (no `src`, no data type such
 * as `application/json`) under `script-src`. The corpus masks every hash of a page (Masked), so its vectors can't see
 * a wrong one: a test of each page kind the phone serves holds its policy to its bytes with this.
 */
object InlineHashes {
    /** The text of each inline `<style>` and of each inline `<script>` that runs, in the page's order. */
    class Inlined(val styles: List<String>, val scripts: List<String>)

    /** Script types a browser runs; any other (JSON, a file's bytes) is data, which no policy needs to allow. */
    private val RUNS = setOf("", "text/javascript", "application/javascript", "module")

    fun inlined(page: String): Inlined = Inlined(elements(page, "style").map { it.second },
                                                 elements(page, "script").filter { (attributes, _) ->
                                                     attribute(attributes, "src") == null &&
                                                         (attribute(attributes, "type") ?: "").lowercase() in RUNS
                                                 }.map { it.second })

    /** The policy's directives, each name its sources. */
    fun directives(policy: String): Map<String, List<String>> = policy.split(';').map { it.trim() }
        .filter { it.isNotEmpty() }
        .associate { directive ->
            val words = directive.split(' ').filter { it.isNotEmpty() }
            words.first() to words.drop(1)
        }

    /** Each inline style or script of [page] that [policy] doesn't allow by its hash under its own directive, said;
     * empty when every one is. */
    fun unallowed(page: String, policy: String): List<String> {
        val allowed = directives(policy)
        val found = inlined(page)
        return found.styles.filter { Inline.sha256Source(it) !in allowed["style-src"].orEmpty() }
            .map { "a style not allowed by its hash: ${it.take(60)}" } +
            found.scripts.filter { Inline.sha256Source(it) !in allowed["script-src"].orEmpty() }
                .map { "a script not allowed by its hash: ${it.take(60)}" }
    }

    /** Each `<tag …>text</tag>` of [page]: its attributes' text and its text. */
    private fun elements(page: String, tag: String): List<Pair<String, String>> {
        val out = mutableListOf<Pair<String, String>>()
        var at = 0
        while (true) {
            val open = page.indexOf("<$tag", at)
            if (open < 0) return out
            val after = page.getOrNull(open + tag.length + 1)
            if (after != '>' && after != ' ') {
                at = open + 1
                continue
            }
            val end = page.indexOf('>', open)
            val close = page.indexOf("</$tag>", end)
            check(end >= 0 && close >= 0) { "a <$tag> not closed" }
            out += page.substring(open + tag.length + 1, end) to page.substring(end + 1, close)
            at = close + tag.length + 3
        }
    }

    /** An attribute's value as `name="value"` writes it; null where the attributes name none. */
    private fun attribute(attributes: String, name: String): String? {
        val at = attributes.indexOf(" $name=\"")
        if (at < 0) return if (" $name " in "$attributes " ) "" else null
        val start = at + name.length + 3
        return attributes.substring(start, attributes.indexOf('"', start))
    }
}
