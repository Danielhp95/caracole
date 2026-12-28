package io.github.danielhp95.caracole.viewer.render

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.viewer.pages.internal.PageConstants
import io.github.danielhp95.caracole.viewer.pages.internal.PageFrame

/**
 * pages_design.py on the phone (docs/superpowers/specs/2026-12-04-sheet-design-version.md): the design the phone's pages
 * were last drawn in, kv `pages:design` ([DESIGN_KEY]), and the question a newer one asks.
 *
 * [VERSION] is page.py's `PAGES_VERSION`, read from the corpus (caracole/viewer/page.json), which every page's head says
 * (PageFrame). A library with no page yet takes it silently ([settle]: nothing to ask about); one whose pages came before
 * the tag is in design 1. While the phone draws in a newer design than that ([pending]), nothing redraws a page by itself
 * (PhoneRender.stale and owed pass over a song whose only change is the build), the mirror's pages stay served as before,
 * and the library page offers "Redraw N sheets" in its card over the search box ([question], LibraryPage's
 * `server.redraw`, after.js):
 *
 * - Redraw ([accept], with PhoneRender.redraw: every song owed) takes this design, so the phone serves the computer's
 *   page of a song only while it is at least this new, and draws its own of every other;
 * - Not now ([decline]) notes the version declined, kv `pages:design-declined` ([DECLINED_KEY]); Settings' Redraw
 *   sheets still offers it.
 *
 * The records are the phone's own: nothing of them crosses at a sync, as the computer keeps its own.
 */
object PagesDesign {
    const val DESIGN_KEY = "pages:design"
    const val DECLINED_KEY = "pages:design-declined"

    /** page.PAGES_VERSION: the design this build draws its pages in. */
    val VERSION: Int get() = PageConstants.PAGES_VERSION

    /** page.pages_version: the design [page] was drawn in, read from its head; 1 for a page without the tag. */
    fun pageVersion(page: ByteArray): Int = PageFrame.pagesVersion(page)

    /** How many of a page's first bytes [pageVersion] reads: page.PAGES_HEAD. */
    val HEAD: Int get() = PageConstants.PAGES_HEAD

    private const val RENDERED = "render:[0-9]*:phone"

    /** Whether the phone rendered any song (kv `render:<song id>:phone`: its own pages, or the mirror's taken). */
    fun hasPages(db: Db): Boolean = db.one("SELECT 1 FROM kv WHERE key GLOB ? LIMIT 1", RENDERED) { true } ?: false

    /** How many songs the phone rendered: the question's count. */
    fun sheets(db: Db): Int = db.one("SELECT COUNT(*) FROM kv WHERE key GLOB ?", RENDERED) { it.long(0)!!.toInt() } ?: 0

    /** A positive integer written as text, else null (pages_design._number). */
    private fun number(text: String?): Int? {
        if (text == null || text.isEmpty() || text.length > 9 || text[0] == '0' || text.any { it !in '0'..'9' }) {
            return null
        }
        return text.toInt()
    }

    /** The design the phone's pages were last drawn in: kv `pages:design`; before it is noted, 1 for a library with
     * pages, else [VERSION]; 1 for a record that isn't a number. */
    fun design(db: Db): Int {
        val noted = db.kvGet(DESIGN_KEY) ?: return if (hasPages(db)) 1 else VERSION
        return number(noted) ?: 1
    }

    /** kv `pages:design` noted where it isn't yet ([design]'s answer), before a pass makes any page. */
    fun settle(db: Db) {
        if (db.kvGet(DESIGN_KEY) == null) db.kvSet(DESIGN_KEY, design(db).toString())
    }

    /** Whether the phone draws in a newer design than its pages are in: nothing redraws a page by itself then. */
    fun pending(db: Db): Boolean = design(db) < VERSION

    /** Whether Not now was answered for this design. */
    fun declined(db: Db): Boolean = (number(db.kvGet(DECLINED_KEY)) ?: 0) >= VERSION

    /** The question the library page asks: its count of sheets, while the pages are in an older design, there are
     * any, and Not now wasn't answered for it; else null. */
    fun question(db: Db): Question? {
        if (!pending(db) || declined(db)) return null
        val count = sheets(db)
        return if (count > 0) Question(count, VERSION) else null
    }

    /** `server.redraw`: how many songs have pages, and the design asked for. */
    data class Question(val sheets: Int, val version: Int)

    /** Redraw: this design is the phone's from now on (PhoneRender.redraw also owes every song's pages). */
    fun accept(db: Db) {
        db.kvSet(DESIGN_KEY, VERSION.toString())
        db.kvDelete(DECLINED_KEY)
    }

    /** Not now: the question isn't asked again for this design; the pages stay as they are. */
    fun decline(db: Db) {
        db.kvSet(DECLINED_KEY, VERSION.toString())
    }
}
