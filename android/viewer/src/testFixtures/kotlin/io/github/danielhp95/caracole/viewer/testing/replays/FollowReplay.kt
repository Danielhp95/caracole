package io.github.danielhp95.caracole.viewer.testing.replays

import io.github.danielhp95.caracole.core.testing.AreaReplay
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.autochords.Heard
import io.github.danielhp95.caracole.viewer.follow.Follow
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals

/** web/follow.py (vectors/viewer/follow.jsonl), every page's `following` answered by :viewer's Follow as Python
 * answered it; tests/test_conformance_follow.py's docstring says a record's shape. */
object FollowReplay : AreaReplay {
    override val area = "follow"

    override fun replay(misses: Misses) {
        for (record in Corpus.records("viewer/follow.jsonl")) {
            assertEquals("test_conformance_follow.following_of", record.fn)
            val (page, heard, timed, shift, auto) = record.args
            val drawn = Follow.drawnOf(page.jsonPrimitive.content.toByteArray())
            val got = drawn?.let {
                JsonObject(Follow.following(
                    it, if (heard is JsonNull) null else Heard.of(heard),
                    timed.jsonArray.map { it.jsonArray }.map { (at, text) -> at.jsonPrimitive.double to text.jsonPrimitive.content },
                    if (shift is JsonNull) null else shift.jsonPrimitive.double, auto.jsonPrimitive.boolean))
            } ?: JsonNull
            misses.check(got == record.out) { "following: $got, Python's ${record.out}, of ${page.jsonPrimitive.content}" }
        }
    }
}
