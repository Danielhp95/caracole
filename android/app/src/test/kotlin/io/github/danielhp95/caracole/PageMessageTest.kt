package io.github.danielhp95.caracole

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** What the app says on the library page: one call of the page's `caracoleMessage.say`, its arguments JSON. */
class PageMessageTest {
    /** The arguments of the call to [name] in [script], parsed back as one JSON array. */
    private fun arguments(script: String, name: String): List<JsonElement> {
        val start = script.indexOf("$name(")
        assertTrue(start >= 0, "$name is called: $script")
        val open = start + name.length
        // The arguments end at the call's `);`, which no JSON string literal holds unescaped as `);` at its end.
        val end = script.indexOf(");", open)
        return Json.parseToJsonElement("[" + script.substring(open + 1, end) + "]").jsonArray
    }

    @Test
    fun `a message is one call whose arguments are JSON`() {
        val text = "Filed in \"Greensleeves\" </script>"
        val script = PageMessage(text, "Open", "#song=12").script()
        assertTrue(script.startsWith("window.caracoleMessage&&window.caracoleMessage.say("), script)
        assertEquals(listOf(JsonPrimitive(text), JsonPrimitive("Open"), JsonPrimitive("#song=12")),
                     arguments(script, "window.caracoleMessage.say"))
        assertFalse(script.contains("caracoleStart"), "no step marked")

        val plain = PageMessage("Up to date").script()
        assertTrue(plain.contains("null,null"), plain)
        assertEquals(listOf(JsonPrimitive("Up to date"), JsonNull, JsonNull), arguments(plain, "window.caracoleMessage.say"))
    }

    @Test
    fun `a step done is a second call`() {
        val script = PageMessage("Up to date", done = "computer").script()
        assertTrue(script.contains("window.caracoleStart&&window.caracoleStart.done("), script)
        assertEquals(listOf(JsonPrimitive("computer")), arguments(script, "window.caracoleStart.done"))
        assertTrue(script.indexOf("caracoleMessage") < script.indexOf("caracoleStart"), "the message first")
    }

    @Test
    fun `a job handed to the page is one quiet call of its follower, its view JSON`() {
        val view = JsonObject(mapOf("id" to JsonPrimitive(7), "display" to JsonPrimitive("The \"site\" </script>")))
        val script = PageJob.script(view)
        assertTrue(script.startsWith("window.caracoleLibrary&&window.caracoleLibrary.track("), script)
        val options = JsonObject(mapOf("quiet" to JsonPrimitive(true)))
        assertEquals(listOf<JsonElement>(view, options), arguments(script, "window.caracoleLibrary.track"))
    }

    @Test
    fun `a message is offered to whatever takes it, else to none`() {
        PageMessages.taker = null
        assertFalse(PageMessages.offer(PageMessage("x")), "no library screen in front")
        val said = mutableListOf<PageMessage>()
        PageMessages.taker = { said += it; true }
        assertTrue(PageMessages.offer(PageMessage("y")))
        assertEquals(listOf(PageMessage("y")), said)
        PageMessages.taker = { false }
        assertFalse(PageMessages.offer(PageMessage("z")), "a screen showing another page")
        PageMessages.taker = null
    }
}
