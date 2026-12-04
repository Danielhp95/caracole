package io.github.danielhp95.caracole.server.page

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/**
 * The phone's Getting started card (the spec's 4.4), as the library page's data carries it (`server.start`, drawn by
 * library.js `startCard`; caracole serve's is library_page.start_member's, two steps): the site catalogues, the first
 * song, a sync with a computer, each with where it leads (the app's own links, AppLinks), the song's the search box.
 * Written on every page: the page decides whether its card shows (no songs as it loads, not hidden in its
 * localStorage, a step left). No size before a download has begun: nothing is asked of GitHub before the tap.
 * The vector's `start` states each card (tests/test_conformance_library_page.py).
 */
object StartCard {
    const val CATALOGUES = "/app/catalogues"
    const val COMPUTER = "/app/settings?card=computer"

    /** The card of a phone that holds a site's catalogue or not ([hasIndex]) and has synced with a computer or not
     * ([synced]). */
    fun of(hasIndex: Boolean, synced: Boolean): JsonObject = JsonObject(linkedMapOf(
        "steps" to JsonArray(listOf("catalogues", "song", "computer").map(::JsonPrimitive)),
        "done" to JsonObject(linkedMapOf("catalogues" to JsonPrimitive(hasIndex), "computer" to JsonPrimitive(synced))),
        "size" to JsonNull,
        "go" to JsonObject(linkedMapOf("catalogues" to JsonPrimitive(CATALOGUES), "computer" to JsonPrimitive(COMPUTER))),
    ))
}
