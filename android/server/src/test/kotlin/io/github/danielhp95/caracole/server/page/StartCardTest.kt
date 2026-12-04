package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.testing.Corpus
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import kotlin.test.assertEquals

/** The phone's Getting started card's data (`server.start`, library.js `startCard`): stage 4's shape with the phone's
 * three steps, as the vector states it (tests/conformance/vectors/web/library_page.json's `start`). */
class StartCardTest {
    private fun obj(vararg pairs: Pair<String, Any?>): JsonObject = JsonObject(pairs.associate { (k, v) ->
        k to when (v) {
            null -> JsonNull
            is Boolean -> JsonPrimitive(v)
            is String -> JsonPrimitive(v)
            is JsonObject -> v
            is List<*> -> JsonArray(v.map { JsonPrimitive(it as String) })
            else -> throw IllegalArgumentException("$v")
        }
    })

    private val go = obj("catalogues" to "/app/catalogues", "computer" to "/app/settings?card=computer")

    @Test
    fun `a new phone's card has three steps, none done`() {
        assertEquals(obj("steps" to listOf("catalogues", "song", "computer"),
                         "done" to obj("catalogues" to false, "computer" to false), "size" to null, "go" to go),
                     StartCard.of(hasIndex = false, synced = false))
        assertEquals(listOf("steps", "done", "size", "go"), StartCard.of(false, false).keys.toList())
    }

    @Test
    fun `an index fills the first, a sync the third`() {
        assertEquals(obj("catalogues" to true, "computer" to false), StartCard.of(true, false).getValue("done"))
        assertEquals(obj("catalogues" to true, "computer" to true), StartCard.of(true, true).getValue("done"))
    }

    @Test
    fun `each card is the one the vector states`() {
        val cases = Corpus.json("web/library_page.json").getValue("start").jsonArray
        assertEquals(4, cases.size)
        for (case in cases.map { it.jsonObject }) {
            val made = StartCard.of(case.getValue("catalogues").jsonPrimitive.boolean,
                                    case.getValue("computer").jsonPrimitive.boolean)
            assertEquals(case.getValue("start"), made, case.toString())
        }
    }
}
