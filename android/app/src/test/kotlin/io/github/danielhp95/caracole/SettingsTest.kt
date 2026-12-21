package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals

class SettingsTest {
    @Test
    fun `the text size is the pages' own until a pinch changes it, and kept`() {
        val prefs = MemoryPreferences()
        assertEquals(100, Settings(prefs).textZoom)
        Settings(prefs).textZoom = 135
        // A new Settings over the same preferences: the app started again.
        assertEquals(135, Settings(prefs).textZoom)
        assertEquals(135, prefs.getInt("text_zoom", 0))
    }

    @Test
    fun `a text size is kept fitted, and one stored out of bounds reads fitted`() {
        val prefs = MemoryPreferences()
        val settings = Settings(prefs)
        settings.textZoom = 400
        assertEquals(250, prefs.getInt("text_zoom", 0))
        settings.textZoom = 33
        assertEquals(50, settings.textZoom)
        prefs.edit().putInt("text_zoom", 1234).apply()
        assertEquals(250, settings.textZoom)
        prefs.edit().putInt("text_zoom", 103).apply()
        assertEquals(105, settings.textZoom)
    }

    @Test
    fun `the text size leaves the other settings as they were`() {
        val prefs = MemoryPreferences()
        val settings = Settings(prefs)
        settings.server = "http://192.168.1.20:8737"
        settings.syncOnWifi = true
        settings.textZoom = 80
        assertEquals("http://192.168.1.20:8737", settings.server)
        assertEquals(true, settings.syncOnWifi)
        assertEquals(80, Settings(prefs).textZoom)
    }

    @Test
    fun `the last unattended sync's outcome is kept, and none at first`() {
        val prefs = MemoryPreferences()
        val settings = Settings(prefs)
        assertEquals(null, settings.lastOutcome)
        settings.lastOutcome = Outcome(1L, true, "nothing changed")
        assertEquals(Outcome(1L, true, "nothing changed"), Settings(prefs).lastOutcome)
        settings.lastOutcome = Outcome(2L, false, "2 changed on both sides", next = "choose")
        assertEquals(Outcome(2L, false, "2 changed on both sides", next = "choose"), Settings(prefs).lastOutcome)
        settings.lastOutcome = Outcome(3L, true, "Up to date")
        assertEquals(Outcome(3L, true, "Up to date"), Settings(prefs).lastOutcome, "no next: none kept from before")
        settings.lastOutcome = null
        assertEquals(null, Settings(prefs).lastOutcome)
    }

    @Test
    fun `the last time Sync on Wi-Fi found no computer is kept, and none at first`() {
        val prefs = MemoryPreferences()
        val settings = Settings(prefs)
        assertEquals(null, settings.unreached)
        settings.unreached = Unreached(5L, "http://192.168.1.20:8737", "No answer from 192.168.1.20:8737 (refused).")
        assertEquals(Unreached(5L, "http://192.168.1.20:8737", "No answer from 192.168.1.20:8737 (refused)."),
                     Settings(prefs).unreached)
        settings.unreached = null
        assertEquals(null, Settings(prefs).unreached)
    }

    @Test
    fun `the catalogues' question answered is kept, so no screen asks it again`() {
        val prefs = MemoryPreferences()
        assertEquals(null, Settings(prefs).cataloguesAnswered)
        Settings(prefs).cataloguesAnswered = "41@1795608000"
        assertEquals("41@1795608000", Settings(prefs).cataloguesAnswered)
    }

    @Test
    fun `Sync on Wi-Fi switched off forgets that it once found no computer`() {
        val settings = Settings(MemoryPreferences())
        settings.syncOnWifi = true
        settings.unreached = Unreached(1L, "192.168.1.20:8737", "No answer")
        settings.syncOnWifi = true
        assertEquals(Unreached(1L, "192.168.1.20:8737", "No answer"), settings.unreached)
        settings.syncOnWifi = false
        assertEquals(null, settings.unreached)
    }
}
