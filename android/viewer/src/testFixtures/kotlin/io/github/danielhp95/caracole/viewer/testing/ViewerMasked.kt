package io.github.danielhp95.caracole.viewer.testing

import io.github.danielhp95.caracole.core.testing.Masked
import io.github.danielhp95.caracole.core.web.Inline
import io.github.danielhp95.caracole.viewer.ViewerAssets
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonPrimitive

/**
 * A viewer page (a sheet's, a songbook's, a harmonica tab's) masked as tests/helpers/viewer_corpus.py masks it: the
 * viewer/ files it inlines, found by the hashes its policy allows them by ([inlined]), and its policy's hashes
 * ([Masked]).
 */
object ViewerMasked {
    private val POLICY = Regex("""http-equiv="Content-Security-Policy" content="([^"]*)"""")
    private val SOURCES = Regex("""(script|style)-src ([^;]*);""")

    private val byHash: Map<String, String> by lazy {
        ViewerAssets.Page.entries.flatMap { it.styles + it.head + it.scripts }.distinct()
            .associateBy { Inline.sha256Source(ViewerAssets.text(it)) }
    }

    /** The viewer/ files [html] inlines, `(name, text)`, in its policy's order: its styles, then its scripts. */
    fun inlined(html: String): List<Pair<String, String>> {
        val policy = POLICY.find(html)?.groupValues?.get(1) ?: return emptyList()
        val found = SOURCES.findAll(policy).associate { it.groupValues[1] to it.groupValues[2] }
        return listOf("style", "script").flatMap { kind ->
            (found[kind] ?: "").split(' ').filter { it.isNotEmpty() }.mapNotNull { byHash[it] }
                .map { it to ViewerAssets.text(it) }
        }
    }

    fun page(html: String): String = Masked.page(html, inlined(html))

    fun digest(html: String): String = Masked.digest(html, inlined(html))

    /** A whole page's pieces (`viewer_corpus.pieces`) joined: each `{"asset": name}` its mark. */
    fun joined(pieces: JsonArray): String = pieces.joinToString("") { piece ->
        (piece as? JsonObject)?.let { Masked.asset(it.getValue("asset").jsonPrimitive.content) }
            ?: (piece as JsonPrimitive).content
    }
}
