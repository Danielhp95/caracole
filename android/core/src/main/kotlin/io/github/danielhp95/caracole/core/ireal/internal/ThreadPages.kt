package io.github.danielhp95.caracole.core.ireal.internal

import io.github.danielhp95.caracole.core.html.Html
import io.github.danielhp95.caracole.core.html.HtmlDoc
import io.github.danielhp95.caracole.core.html.HtmlNode
import io.github.danielhp95.caracole.core.http.IRealParseError
import io.github.danielhp95.caracole.core.ireal.IRealPost
import io.github.danielhp95.caracole.core.ireal.IRealThreadPage
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyRegex

/** ireal.parse_thread_page, through core.html (lexbor's tree, as selectolax builds it), its helpers' names kept. */
internal object ThreadPages {
    private val FORUM by lazy { PyRegex.compile("""forums/[a-z0-9_-]{1,200}\.[1-9][0-9]{0,9}/""") }
    private val POST_ID by lazy { PyRegex.compile("""post-([1-9][0-9]{0,11})""") }

    fun parse(html: ByteArray, url: String?): IRealThreadPage = read(Html.parse(html), url)

    fun parse(html: String, url: String?): IRealThreadPage = read(Html.parse(html), url)

    /** `_text`: the node's text, its whitespace made single spaces; "" for none. */
    private fun text(node: HtmlNode?): String = if (node == null) "" else Py.split(node.text(deep = true)).joinToString(" ")

    /** `_quoted`: whether a quote between the node and the post's body ([top]) holds it, a quote of another post. */
    private fun quoted(node: HtmlNode, top: HtmlNode): Boolean {
        var parent = node.parent
        while (parent != null && parent != top) {
            if (parent.tag == "blockquote") return true
            parent = parent.parent
        }
        return false
    }

    /** `_path_of`: the path of a thread's first page, from its canonical link, else the address it was asked at. */
    private fun pathOf(tree: HtmlDoc, url: String?): String {
        val canonical = tree.cssFirst("link[rel=\"canonical\"]")
        for (address in listOf(canonical?.attributes?.get("href") ?: "", url ?: "")) {
            val m = PyRe.fullmatch(Names.ANY_PAGE, address.substringBefore('#'))
            if (m != null) return m.groupValues[1]
        }
        return ""
    }

    private fun read(tree: HtmlDoc, url: String?): IRealThreadPage {
        val title = text(tree.cssFirst("h1.p-title-value"))
        val path = pathOf(tree, url)
        val articles = tree.css("article.message--post")
        if (title.isEmpty() || path.isEmpty() || articles.isEmpty()) {
            throw IRealParseError("no thread (h1.p-title-value, its address, article.message--post) on the page", url = url)
        }
        val forum = tree.css(".p-breadcrumbs a").firstNotNullOfOrNull {
            PyRe.search(FORUM, it.attributes["href"] ?: "")?.value
        } ?: ""
        val posts = ArrayList<IRealPost>()
        for (article in articles) {
            val found = PyRe.fullmatch(POST_ID, article.attributes["data-content"] ?: "") ?: continue
            val body = article.cssFirst(".message-body")
            val links = if (body == null) emptyList()
                        else body.css("a[href]").filter { !quoted(it, body) }.map { it.attributes["href"] ?: "" }
            posts.add(IRealPost(found.groupValues[1].toLong(), links.flatMap { Links.parseLink(it) }))
        }
        val thread = checkNotNull(Names.threadOf(path)) { "a path ANY_PAGE read is a thread's" }
        return IRealThreadPage(path, thread, title, forum, posts)
    }
}
