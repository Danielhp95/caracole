package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.InlineHashes
import io.github.danielhp95.caracole.core.testing.Masked
import io.github.danielhp95.caracole.core.web.Inline
import io.github.danielhp95.caracole.core.sync.Behind
import io.github.danielhp95.caracole.core.sync.KnownComputer
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** The phone's library page is caracole serve's for the same data and controls, its Requests tab counted and its
 * sync the sheet alone (the vector's "sheet" cases; its "tab" cases are caracole serve's alone), byte for byte but for
 * the files it inlines and its policy's hashes, which the corpus masks (core.testing.Masked)
 * (tests/conformance/vectors/web/library_page.json, vectors/web/requests.jsonl's tabs). */
class LibraryPageTest {
    private val vector = Corpus.json("web/library_page.json")
    private val page = LibraryPage(LibraryAssets.load())
    private val name = vector.getValue("library_name").jsonPrimitive.content

    /** A case's sync as the phone serves it: "sheet" the sheet, null none; null for "tab", which it never serves. */
    private fun sheet(of: JsonObject): Boolean? = when (val sync = of.getValue("sync")) {
        is JsonNull -> false
        else -> if (sync.jsonPrimitive.content == "sheet") true else null
    }

    private fun controls(of: JsonObject) = ServerControls(
        csrf = of.getValue("csrf").jsonPrimitive.content,
        badge = of.getValue("badge").let { if (it is JsonNull) null else it.jsonPrimitive.content },
        sync = sheet(of) ?: throw AssertionError("the phone never serves the Sync tab"),
        active = of.getValue("active").jsonPrimitive.int,
        inApp = of.getValue("in_app").jsonPrimitive.boolean,
        youtube = if ("youtube" in of) of.getValue("youtube").let { if (it is JsonNull) null else it.jsonPrimitive.content }
                  else LibraryPage.YOUTUBE_PROBLEM,
    )

    private val cases get() = vector.getValue("cases").jsonArray.map { it.jsonObject }

    /** The cases the phone serves: every one but caracole serve's Sync tab. */
    private val phones get() = cases.filter { sheet(it.getValue("controls").jsonObject) != null }

    @Test
    fun `the server's member is build_library_page's for the same controls`() {
        val server = vector.getValue("server").jsonObject
        val of = server.getValue("controls").jsonObject
        fun ids(name: String) = of.getValue(name).jsonArray.map { it.jsonPrimitive.long }.toSet()
        val controls = ServerControls(
            csrf = of.getValue("csrf").jsonPrimitive.content, busy = ids("busy"), active = of.getValue("active").jsonPrimitive.int,
            held = ids("held"), removing = ids("removing"), jobs = of.getValue("jobs").jsonArray.map { it.jsonObject },
            start = StartCard.of(hasIndex = false, synced = false),
            behind = Behind.of("1.0.0", KnownComputer.Known("Studio", "0.9.0")),
            page = of.getValue("page").jsonPrimitive.content,
        )
        assertEquals<JsonElement?>(of.getValue("start"), controls.start)
        assertEquals(of.getValue("behind").jsonObject.getValue("said").jsonPrimitive.content, controls.behind?.said)
        val member = page.withServer(mirroredData(emptyList()), controls).getValue("server").jsonObject
        assertEquals(server.getValue("member"), member)
        assertEquals(listOf("csrf", "busy", "active", "removing", "jobs", "guitar", "youtube", "transcribe", "audio",
                            "lyricsSearch", "page", "start", "behind"),
                     member.keys.toList())
        assertEquals(JsonPrimitive(true), member.getValue("lyricsSearch"))  // lyrics searched under a name: LyricsRoutes
        assertEquals(listOf("ok", "why", "off"), member.getValue("youtube").jsonObject.keys.toList())
        assertEquals(listOf("ok", "why", "songs", "nothing", "unsung", "transcribed", "time", "hears"),
                     member.getValue("transcribe").jsonObject.keys.toList())
        assertEquals(obj("ok" to false, "why" to LibraryPage.AUDIO_PROBLEM, "limit" to 0, "too_big" to "",
                         "video_limit" to 0, "video_too_big" to ""),
                     member.getValue("audio"))
    }

    @Test
    fun `where the phone makes sheets from audio files its server's audio is caracole serve's that does`() {
        val python = io.github.danielhp95.caracole.core.testing.Corpus.records("web/audio_routes.jsonl")
            .single { it.fn == "caracole.library_page.audio_member" }.out
        val member = page.withServer(mirroredData(emptyList()), ServerControls("tok", audio = null))
            .getValue("server").jsonObject.getValue("audio")
        assertEquals(python, member)
        assertEquals(listOf("ok", "why", "limit", "too_big", "video_limit", "video_too_big"),
                     member.jsonObject.keys.toList())
    }

    @Test
    fun `a song is fetchable unless a review comes first or the phone hasn't got it, its fields as they were`() {
        val cards = listOf(mirroredCard(3, "a/x", "A", "X"), mirroredCard(4, "c/z", "C", "Z", "fetchable" to true),
                           mirroredCard(-1, "b/y", "B", "Y"))
        val served = page.withServer(mirroredData(cards), ServerControls("tok", held = setOf(4L)))
        val songs = served.getValue("songs").jsonArray.map { it.jsonObject }
        assertEquals(listOf(true, false, false), songs.map { it.getValue("fetchable").jsonPrimitive.boolean })
        assertEquals(cards[0].keys.toList() + "fetchable", songs[0].keys.toList(), "added at its end")
        assertEquals(cards[1].keys.toList(), songs[1].keys.toList(), "set in its place")
        assertEquals(cards[0], JsonObject(songs[0] - "fetchable"))
    }

    /** The files the page inlines, its stylesheets then its scripts, as the corpus masks them. */
    private val inlined get() = (page.assets.styleNames + page.assets.scriptNames).map { it to LibraryAssets.file(it) }

    @Test
    fun `the page's policy is caracole serve's served page's`() {
        assertEquals(vector.getValue("csp").jsonPrimitive.content, Masked.hashes(page.csp))
    }

    @Test
    fun `the policy allows the very style and script the page inlines, by their hashes`() {
        val made = page.served(cases.first().getValue("data").jsonObject, ServerControls("tok"), name)
        assertTrue("<style>${page.assets.styles}</style>" in made && page.assets.scripts in made)
        assertTrue(Inline.sha256Source(page.assets.styles) in page.csp, "the style's hash")
        assertTrue(Inline.sha256Source(page.assets.scripts) in page.csp, "the script's hash")
        // each under its own directive, as the page's bytes hold them
        assertEquals(emptyList(), InlineHashes.unallowed(made, page.csp))
        assertEquals(1, InlineHashes.inlined(made).scripts.size)
    }

    @Test
    fun `the phone's page is the sheet case byte for byte`() {
        val case = cases.first()
        assertEquals(JsonPrimitive("sheet"), case.getValue("controls").jsonObject.getValue("sync"))
        val made = Masked.page(page.served(case.getValue("data").jsonObject, controls(case.getValue("controls").jsonObject), name), inlined)
        val expected = case.getValue("page").jsonPrimitive.content
        if (made != expected) {
            val at = made.indices.firstOrNull { it >= expected.length || made[it] != expected[it] } ?: expected.length
            throw AssertionError("the page differs from Python's at $at: …${made.substring(maxOf(0, at - 80), minOf(made.length, at + 80))}…")
        }
        assertEquals(case.getValue("masked").jsonPrimitive.content, Masked.sha256(made))
    }

    @Test
    fun `every case the phone serves has Python's masked SHA-256`() {
        assertTrue(phones.size >= 4 && phones.size < cases.size, "caracole serve's Sync tab is a case of its own")
        for (case in phones) {
            val made = page.served(case.getValue("data").jsonObject, controls(case.getValue("controls").jsonObject), name)
            assertEquals(case.getValue("masked").jsonPrimitive.content, Masked.digest(made, inlined), case.getValue("name").jsonPrimitive.content)
        }
    }

    @Test
    fun `the Requests tab counts the requests that wait or run as library_page's tab does, none for none`() {
        val tabs = Corpus.records("web/requests.jsonl").filter { it.fn == "caracole.library_page._requests_tab" }
        assertTrue(tabs.size >= 5)
        for (r in tabs) {
            val active = r.extra.getValue("active").jsonPrimitive.int
            assertEquals(r.out!!.jsonPrimitive.content, page.requests.tab(active), "$active")
            val made = page.served(cases.first().getValue("data").jsonObject, ServerControls("tok", active = active), name)
            assertTrue(r.out!!.jsonPrimitive.content in made, "$active")
        }
        assertTrue("Journal <span class=\"n\"></span>" in page.requests.tab(0))
    }
}
