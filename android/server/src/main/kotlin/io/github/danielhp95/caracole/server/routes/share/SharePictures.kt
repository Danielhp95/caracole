package io.github.danielhp95.caracole.server.routes.share

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.health.Health
import io.github.danielhp95.caracole.core.http.BudgetExhausted
import io.github.danielhp95.caracole.core.http.Client
import io.github.danielhp95.caracole.core.http.ProviderBlocked
import io.github.danielhp95.caracole.core.http.ProviderError
import io.github.danielhp95.caracole.core.lookup.Clients
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.core.share.ShareAsk
import io.github.danielhp95.caracole.core.share.ShareLinks
import io.github.danielhp95.caracole.core.youtube.Thumbs
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.routes.ShareRoutes
import java.io.File
import java.time.temporal.ChronoUnit

/**
 * The picture at the head of the share page (`GET /share/picture?link=`): a video's thumbnail (Thumbs, YouTube's image
 * host, provider `ytimg`), else the cover or the photo whose address the link's service gave with its names
 * (ShareLinks.Read's `picture`, provider [ShareAsk.COVERS]), known from its cached answer alone. Asked for once, after
 * the page is there and by its own `<img>`, never by another site's page (ShareRoutes.asks), as a lookup's request
 * (`lookup:share:`, a block cooling its host down, an error counted), no write held while it goes; then kept in the
 * phone's cache. Whatever it comes to, the page is whole without it.
 */
internal class SharePictures(private val parts: PhoneParts, private val links: ShareRoutes.LinkReader) {
    /** A picture to have: its [provider], what is [kept] of it, and [keep], the one request for it. */
    private class Wanted(val provider: String, val kept: () -> ByteArray?, val keep: (Client) -> Unit)

    /** Where the page finds the picture of what [link] names; null where it has none, or where it isn't kept and may not
     * be asked for: not by this page ([ask]), or its provider turned off. */
    fun src(link: String, ask: Boolean): String? {
        val wanted = wanted(link) ?: return null
        val shown = wanted.kept() != null || (ask && parts.config().provider(wanted.provider).enabled)
        return if (shown) "$PATH?link=${PyUrl.quote(link, safe = "")}" else null
    }

    /** The picture's bytes, a JPEG's: the kept ones, else, where the page may [ask], asked for once; null for none. */
    fun read(link: String, ask: Boolean): ByteArray? {
        val wanted = wanted(link) ?: return null
        wanted.kept()?.let { return it }
        if (!ask) return null
        return synchronized(this) {  // a page's two <img> of the one picture: the second finds it kept
            wanted.kept() ?: run { ask(wanted); wanted.kept() }
        }
    }

    private fun wanted(link: String): Wanted? {
        val linked = ShareLinks.of(link) ?: return null
        if (linked is ShareLinks.Song && linked.service.provider == ShareLinks.YOUTUBE.provider) {
            val thumbs = Thumbs(File(parts.stateDir, CACHE))
            return Wanted(Thumbs.PROVIDER, { thumbs.read(linked.id) }, { thumbs.keep(it, linked.id) })
        }
        val address = when (val read = links.read(linked, ask = false)) {
            is ShareLinks.Read.Named -> read.picture
            is ShareLinks.Read.Artist -> read.picture
            else -> null
        } ?: return null
        val cache = parts.clients().cacheDir
        return Wanted(ShareAsk.COVERS, { ShareAsk.picture(address, cache) }, { it.get(address, accept = ShareAsk.PICTURE_ACCEPT) })
    }

    private fun ask(wanted: Wanted) {
        val now = parts.pacing.clock().truncatedTo(ChronoUnit.SECONDS)
        val provider = wanted.provider
        if (!parts.config().provider(provider).enabled || parts.database.read { Health.isCooling(it, provider, now) }) return
        val run = ShareAsk.runId(now)
        val client = parts.clients().interactive(writes, provider, run)
        try {
            wanted.keep(client)
        } catch (e: ProviderBlocked) {
            val state = parts.database.writeBlocking { db -> Health.recordBlock(db, provider, now, e.message.orEmpty()) }
            parts.alerts.blocked(provider, state.cooldownUntil, e.message.orEmpty())
            return
        } catch (_: BudgetExhausted) {
            return  // the hour's
        } catch (e: ProviderError) {
            parts.database.writeBlocking { db -> Health.recordError(db, provider, now, e.message.orEmpty()) }
            return
        } finally {
            client.close()
        }
        parts.database.writeBlocking { db ->
            if (Health.answeredAny(db, run, provider, client.requestsMade)) Health.recordOk(db, provider, now)
        }
    }

    private val writes = object : Clients.Writes {
        override fun <T> use(block: (Db) -> T): T = parts.database.writeBlocking(block)
    }

    companion object {
        const val PATH = "/share/picture"
        private const val CACHE = "cache"
    }
}
