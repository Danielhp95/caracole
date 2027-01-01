package io.github.danielhp95.caracole

import android.webkit.PermissionRequest
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** The phone's microphone is the tuner's alone: its page, at the phone's own server, asking for the microphone and
 * nothing beside it. */
class MicrophoneAskTest {
    private val origin = "http://127.0.0.1:8738"
    private val microphone = listOf(MicrophoneAsk.MICROPHONE)

    private fun grants(asking: String? = "$origin/", page: String? = "$origin/tuner#from=%2FA%2FB%2Fsheet.html",
                       at: String? = origin, resources: List<String> = microphone) =
        MicrophoneAsk.grants(asking, page, at, resources)

    @Test
    fun `the tuner has it, with what its sheet told it or without`() {
        assertTrue(grants())
        assertTrue(grants(asking = origin), "an origin with no slash after it")
        assertTrue(grants(page = "$origin/tuner"))
        assertTrue(grants(page = "$origin/tuner?x=1#tuning=E+A+D+G+B+E&theme=dark"))
        assertEquals(PermissionRequest.RESOURCE_AUDIO_CAPTURE, MicrophoneAsk.MICROPHONE)
    }

    @Test
    fun `no other page has it`() {
        for (page in listOf("$origin/", "$origin/A/B/sheet.html", "$origin/tuner/", "$origin/tuner.html", "$origin/Tuner",
                            "$origin/guitar?file=/tuner", "$origin/#/tuner", "about:blank", "", "not a url ::", null)) {
            assertFalse(grants(page = page), "$page")
        }
    }

    @Test
    fun `no other origin has it, another port of the phone among them`() {
        for (other in listOf("http://127.0.0.1:8737", "http://127.0.0.1", "https://127.0.0.1:8738", "http://localhost:8738",
                             "http://evil.example", "http://127.0.0.1:8738@evil.example", "http://x@127.0.0.1:8738",
                             "null", "", "data:text/html,x", "file:///tuner")) {
            assertFalse(grants(asking = other), "asked by $other")
            assertFalse(grants(page = "$other/tuner"), "shown from $other")
        }
        assertFalse(grants(asking = null))
        assertFalse(grants(at = null), "no server yet")
    }

    @Test
    fun `the microphone alone, never the camera beside it`() {
        assertFalse(grants(resources = listOf(PermissionRequest.RESOURCE_VIDEO_CAPTURE)))
        assertFalse(grants(resources = microphone + PermissionRequest.RESOURCE_VIDEO_CAPTURE))
        assertFalse(grants(resources = listOf(PermissionRequest.RESOURCE_PROTECTED_MEDIA_ID)))
        assertFalse(grants(resources = emptyList()))
    }
}
