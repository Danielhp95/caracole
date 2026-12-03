package io.github.danielhp95.caracole

import java.net.URI
import java.net.URISyntaxException

/** What a link of the page to the app asks of it ([AppLinks]). */
sealed interface AppLink {
    /** The library page's sync sheet at its network sync. */
    data object Sync : AppLink

    /** Settings, opened at [card] ("computer"; null for any other word, or none). */
    data class Settings(val card: String?) : AppLink

    /** The site catalogues' download (the Getting started card's first step). */
    data object Catalogues : AppLink
}

/**
 * The page's links to the app: `/app/sync`, `/app/settings?card=computer` and `/app/catalogues` at the phone's server's
 * exact origin. The app has no JavaScript bridge: the page reaches it by such a link, which the app answers itself,
 * on a tap alone, before the WebView loads it, so none ever reaches the server.
 */
object AppLinks {
    const val PREFIX = "/app/"

    /** The cards Settings opens at by name. */
    private val CARDS = setOf("computer")

    /** What [url] asks of the app, at [origin]; null for any other address, an unknown app link among them. */
    fun of(url: String, origin: String?): AppLink? {
        val u = at(url, origin) ?: return null
        return when (u.path) {
            PREFIX + "sync" -> AppLink.Sync
            PREFIX + "settings" -> AppLink.Settings(card(u.rawQuery))
            PREFIX + "catalogues" -> AppLink.Catalogues
            else -> null
        }
    }

    /** Whether [url] is any path under `/app/` at [origin]: the app's, never loaded, known or not. */
    fun isApp(url: String, origin: String?): Boolean = at(url, origin)?.path?.startsWith(PREFIX) == true

    /** The query's `card`, where it is one Settings knows. */
    private fun card(query: String?): String? =
        query?.split('&')?.firstNotNullOfOrNull { part ->
            part.split('=', limit = 2).takeIf { it.size == 2 && it[0] == "card" }?.get(1)
        }?.takeIf { it in CARDS }

    /** [url] parsed, where it is at [origin] exactly (its scheme, host and port). */
    private fun at(url: String, origin: String?): URI? {
        origin ?: return null
        return try {
            val u = URI(url)
            val o = URI(origin)
            if (u.scheme == o.scheme && u.host == o.host && u.port == o.port && u.rawUserInfo == null) u else null
        } catch (e: URISyntaxException) {
            null
        }
    }
}
