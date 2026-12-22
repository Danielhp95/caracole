package io.github.danielhp95.caracole

import java.net.URI
import java.net.URISyntaxException

/**
 * Where on the library page an intent opens it ([EXTRA]): the sync sheet at a flow (`#sheet=sync`, `export`,
 * `import`; sync.js takes the word out of the address once it is open), a tab (`#tab=sites`, the Journal's
 * `#tab=requests`) or a song's card (`#song=12&open=1`: the page loads
 * again onto it, so the card holds what was filed since it loaded). The app has no JavaScript bridge: its sync button,
 * and a notification each load one of these; Settings' Sync, Export and Import a file load the sheet alone ([alone])
 * in a screen of their own over Settings.
 */
object LibraryAt {
    /** The intent's extra naming the place: "sync", "export", "import", "sites", "journal" or "song:<id>". */
    const val EXTRA = "at"

    private val SHEETS = setOf("sync", "export", "import")
    private val SONG = Regex("song:([0-9]+)")

    /** The library page's address ([library], its own fragment dropped) at [at]; the page alone for any other word. */
    fun address(library: String, at: String?): String {
        val page = library.substringBefore('#')
        val fragment = when {
            at == null -> null
            at in SHEETS -> "sheet=$at"
            at == "sites" -> "tab=sites"
            at == "journal" -> "tab=requests"
            else -> SONG.matchEntire(at)?.let { "song=" + it.groupValues[1] + "&open=1" }
        }
        return if (fragment == null) page else "$page#$fragment"
    }

    /** The sheets Settings opens alone over itself ([alone]): Sync, Export and Import a file. */
    private val ALONE = setOf("sync", "export", "import")

    /**
     * The library page's address ([library], its own fragment dropped) with the sync sheet alone at [flow], sync,
     * export or import (`#sheet=export&alone=1`: sync.js shows the sheet with nothing of the page around it and, as it closes,
     * goes to `/app/settings`), for the screen Settings opens it in over itself ([SyncSheetActivity]); null for any
     * other word.
     */
    fun alone(library: String, flow: String): String? =
        if (flow in ALONE) library.substringBefore('#') + "#sheet=$flow&alone=1" else null

    /** Whether [url] is the library page at [origin]: its path `/` or `/index.html`, whatever its query or fragment. */
    fun isLibrary(url: String?, origin: String?): Boolean {
        if (url == null || origin == null) return false
        return try {
            val u = URI(url)
            val o = URI(origin)
            if (u.scheme != o.scheme || u.host != o.host || u.port != o.port) return false
            val path = u.path.orEmpty()
            path == "" || path == "/" || path == "/index.html"
        } catch (e: URISyntaxException) {
            false
        }
    }
}
