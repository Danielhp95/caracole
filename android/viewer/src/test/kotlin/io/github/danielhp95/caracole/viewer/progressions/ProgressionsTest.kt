package io.github.danielhp95.caracole.viewer.progressions

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.viewer.testing.replays.VersionReplay
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** viewer.progressions answers as progressions.py does: every record of vectors/viewer/progressions.jsonl
 * (VersionReplay), and tests/test_progressions.py's cases, by hand. */
class ProgressionsTest {
    @get:Rule val folder = TemporaryFolder()

    @Test fun everyRecordIsProgressionsPys() {
        val misses = Misses("progressions")
        VersionReplay.progressions(misses)
        misses.assertNone()
        assertTrue(misses.checked > 150, "only ${misses.checked} answers checked")
    }

    private fun <T> db(block: (Db) -> T): T = TestDb.fresh(folder.newFolder()).use { it.writeBlocking(block) }

    private fun sections(cho: String, key: String? = null): List<JsonObject> =
        Progressions.sheetProgressions(cho, key)!!.getValue("sections").jsonArray.map { it.jsonObject }

    private fun strings(xs: List<String>) = JsonArray(xs.map(::JsonPrimitive))

    @Test fun aSheetsSectionsAreReadAsNumeralsInTheKeyOfItsViewer() {
        val found = Progressions.sheetProgressions(CHO, null)!!
        assertEquals(JsonPrimitive("C major"), found["key"])
        val (verse, chorus, outro) = sections(CHO)
        assertEquals(JsonObject(linkedMapOf(
            "section" to JsonPrimitive("Verse"), "at" to JsonPrimitive(0), "part" to JsonPrimitive("Verse"),
            "numerals" to strings(listOf("vi", "IV", "I", "V")),
            "repeats" to JsonPrimitive(2), "name" to JsonPrimitive("the pop progression"),
            "ending" to JsonPrimitive("half"), "key" to JsonPrimitive(POP), "contains" to JsonArray(emptyList()),
            "kind" to JsonPrimitive("verse"), "steps" to JsonPrimitive("2m 8M 7M 7M"),
            "tonic" to strings(listOf("I", "V", "vi", "IV")), "colours" to strings(listOf("axis")))), verse)
        assertEquals(JsonPrimitive(POP), chorus["key"])
        assertEquals(JsonPrimitive("I"), outro["key"])
        // its members in Python's order, as kv_set_json writes them
        assertTrue(PyJson.dumps(found).startsWith("{\"key\": \"C major\", \"sections\": [{\"section\": \"Verse\", \"at\": 0, \"part\": \"Verse\", \"numerals\""))
    }

    @Test fun eachSectionKeepsItsPartAndThatPartsName() {
        val axis = "{title: T}\n{key: C}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n[Am]a [F]b [C]c [G]d\n" +
            "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n[C]a [G]b [Am]c [F]d\n{comment: Chorus}\n[C]a [F]b [C]c [F]d\n" +
            "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n[C]a [G]b [Am]c [F]d\n"
        val found = Progressions.sheetProgressions(axis, "C major", "chords")!!.getValue("sections").jsonArray.map { it.jsonObject }
        assertEquals(listOf(0 to "Verse", 1 to "Chorus 1", 2 to "Chorus 2", 3 to "Chorus 3"),
                     found.map { it.getValue("at").jsonPrimitive.content.toInt() to it.getValue("part").jsonPrimitive.content })
        assertEquals(listOf("section", "at", "part"), found[0].keys.take(3))
    }

    @Test fun aChordlessSectionPlaysTheOneItsLabelNamesAndAFormIsKept() {
        val filled = sections(CHO + "{comment: Verse 2}\nwords alone\n{comment: ODYSSEUS}\nwords\n").last()
        assertEquals(listOf(JsonPrimitive("Verse 2"), JsonPrimitive("verse"), JsonPrimitive(true)),
                     listOf(filled["section"], filled["kind"], filled["filled"]))
        assertEquals(strings(listOf("vi", "IV", "I", "V")), filled["numerals"])
        val chart = "{title: X}\n{comment: A}\n[C]a [Am]b\n{comment: B}\n[F]a [G]b\n{comment: A}\n[C]a [Am]b\n" +
            "{comment: C}\n[Dm]a [G]b\n"
        assertEquals(JsonPrimitive("ABAC"), Progressions.sheetProgressions(chart, null, provider = "ireal")!!["form"])
        assertNull(Progressions.sheetProgressions(CHO, null)!!["form"])
    }

    @Test fun theKeyGivenWinsAndASheetWithNoKeyHasOneEstimated() {
        assertEquals(JsonPrimitive("A minor"), Progressions.sheetProgressions(CHO, "Am")!!["key"])
        assertEquals(strings(listOf("i", "♭VI", "♭III", "♭VII")), sections(CHO, "Am")[0]["numerals"])
        val estimated = Progressions.sheetProgressions(CHO.replace("{key: C}\n", ""), null)!!["key"]!!.jsonPrimitive.content
        assertTrue(estimated in setOf("C major", "A minor"))
    }

    @Test fun aSheetWithNoHeadingsNoChordsItCanReadOrOnlyAChordLegend() {
        val only = sections("{title: X}\n[G]one [D]two\n[Em]three [C]four\n", "G").single()
        assertEquals(JsonNull, only["section"])
        assertEquals(JsonPrimitive(POP), only["key"])
        val verse = sections("{title: X}\nCadd9 (x32033)\n{comment: Verse}\n[N.C.]hey [G]one [N.C.]two [D]three\n", "G").single()
        assertEquals(strings(listOf("I", "V")), verse["numerals"])
        assertNull(Progressions.sheetProgressions("{title: X}\nwords alone\n", null))
        assertNull(Progressions.sheetProgressions("{title: X}\n{comment: Intro}\n[N.C.]hey\n", "G"))
    }

    @Test fun aProgressionTypedAsNumeralsInAnyRotationOrSpelling() {
        for (typed in listOf("vi IV I V", "vi–IV–I–V", "I V vi IV", "vi, IV, I, V", "  IV I V vi ")) {
            val wanted = Progressions.read(typed)!!
            assertEquals(POP, wanted.key, typed)
            assertEquals("the pop progression", wanted.name)
            assertEquals(setOf(POP, POP_MINOR), wanted.keys)
            assertEquals("I–V–vi–IV", wanted.label)
        }
        assertEquals("the double-plagal progression", Progressions.read("I bVII IV")!!.name)
        val unnamed = Progressions.read("I ii iii")!!
        assertEquals(Triple(setOf("I ii iii"), null, "I–ii–iii"), Triple(unnamed.keys, unnamed.name, unnamed.label))
        val twoFive = Progressions.read("ii V I")!!
        assertEquals(Triple("I ii V", "ii–V–I", "ii–V–I"), Triple(twoFive.key, twoFive.name, twoFive.label))
        assertEquals("the ragtime progression", Progressions.read("III7 VI7 II7 V7")!!.name)
        assertNull(Progressions.read("i bIII bVII IV")!!.name)
        assertEquals("the Aeolian shuttle", Progressions.read("i VII VI VII")!!.name)
    }

    @Test fun aProgressionNamedFromTheCatalogue() {
        val andalusian = Progressions.read("andalusian")!!
        assertEquals("the Andalusian cadence", andalusian.name)
        assertEquals(setOf(ANDALUSIAN, "IV V/vi vi V"), andalusian.keys)
        assertEquals(andalusian.keys, Progressions.read("Andalusian Cadence")!!.keys)
        val blues = Progressions.read("blues")!!
        assertEquals(Triple(5, "the 12-bar blues", "the 12-bar blues or the 8-bar blues"),
                     Triple(blues.keys.size, blues.name, blues.label))
        assertEquals("the minor ii–V–i", Progressions.read("minor ii V i")!!.name)
        assertEquals("the pop progression", Progressions.read("pop progression")!!.name)
    }

    @Test fun wordsThatAreNoProgression() {
        for (text in listOf("", "hello world", "I", "I I I", "V", "vi IV hello", "pop", "progression", "the cadence",
                            "Wonderwall", "via", "The Road", "the bar", "a road", "minor", "Minor", "the minor", "creep",
                            "Creep")) {
            assertNull(Progressions.read(text), text)
        }
    }

    @Test fun theCatalogueByKeyAndAKeysLabel() {
        val names = Progressions.catalogue()
        assertEquals("the pop progression", names[POP])
        assertEquals("the pop progression", names[POP_MINOR])
        assertEquals("the Andalusian cadence", names[ANDALUSIAN])
        assertEquals("I–V–vi–IV", Progressions.label("I V vi IV"))
    }

    @Test fun aRecordIsWrittenOnlyWhenItChangedAndASheetThatPlaysNothingLeavesNone() = db { db ->
        val key = "${Progressions.KV}5"
        assertFalse(Progressions.anyRecorded(db))
        Progressions.record(db, 5, CHO, null)
        val text = db.kvGet(key)!!
        assertEquals(PyJson.dumps(Progressions.sheetProgressions(CHO, null)!!), text)
        assertTrue(Progressions.anyRecorded(db))
        // the same record, written otherwise (as json.loads reads it, it is the same): left as it is
        val spaced = text.replace(", ", ",  ")
        db.kvSet(key, spaced)
        Progressions.record(db, 5, CHO, null)
        assertEquals(spaced, db.kvGet(key))
        Progressions.record(db, 5, CHO, "Am")
        assertEquals(PyJson.dumps(Progressions.sheetProgressions(CHO, "Am")!!), db.kvGet(key))
        Progressions.record(db, 5, "{title: X}\nwords alone\n", null)
        assertNull(db.kvGet(key))
        // a record there that is no JSON is kv_get_json's error
        db.kvSet(key, "not json")
        assertFailsWith<PyJson.DecodeError> { Progressions.record(db, 5, CHO, null) }
        Progressions.forget(db, 5)
        assertNull(db.kvGet(key))
    }

    @Test fun onlyASectionOfTwoChordsOrMoreIsAProgressionForTheLibrary() = db { db ->
        db.kvSet("${Progressions.KV}3", PyJson.dumps(Progressions.sheetProgressions(CHO, null)!!))
        val plays = Progressions.library(db)
        assertEquals(setOf(3L), plays.keys)
        assertEquals(JsonArray(listOf(JsonObject(mapOf("key" to JsonPrimitive(POP), "plays" to JsonPrimitive("vi–IV–I–V"),
                                                        "steps" to JsonPrimitive("2m 8M 7M 7M"),
                                                        "parts" to PyJson.loads("[[0, \"Verse\"], [1, \"Chorus\"]]"),
                                                        "colours" to strings(listOf("axis")))))),
                     plays[3L])
    }

    @Test fun eachProgressionSaysThePartsThatPlayItAndTheirColours() = db { db ->
        db.kvSet("${Progressions.KV}3", PyJson.dumps(Progressions.sheetProgressions(AXIS, "C major", "chords")!!))
        val items = Progressions.library(db).getValue(3L).associate { it.jsonObject.getValue("key").jsonPrimitive.content to it.jsonObject }
        assertEquals(listOf(POP, "I IV"), items.keys.toList())
        assertEquals(PyJson.loads("[[0, \"Verse\"], [1, \"Chorus 1\"], [3, \"Chorus 3\"]]"), items.getValue(POP)["parts"])
        assertEquals(strings(listOf("axis")), items.getValue(POP)["colours"])
        assertEquals(listOf("key", "plays", "steps", "parts", "colours"), items.getValue(POP).keys.toList())
        assertEquals(PyJson.loads("[[2, \"Chorus 2\"]]"), items.getValue("I IV")["parts"])
        assertNull(items.getValue("I IV")["colours"])
    }

    @Test fun eachSongSaysWhereEachColourIsAndHowManyPartsItHas() = db { db ->
        db.kvSet("${Progressions.KV}3", PyJson.dumps(Progressions.sheetProgressions(AXIS, "C major", "chords")!!))
        assertEquals(mapOf(3L to PyJson.loads("{\"colourParts\": {\"axis\": [[0, \"Verse\", \"I V vi IV\"], " +
                                              "[1, \"Chorus 1\", \"I V vi IV\"], [3, \"Chorus 3\", \"I V vi IV\"]]}, " +
                                              "\"partCount\": 4}")),
                     Progressions.libraryParts(db))
    }

    @Test fun everyPartWithAProgressionPlaysItWhenAOneChordOutroEndsTheSong() = db { db ->
        // the verse and chorus on the pop progression, then an outro on one chord: no part with a progression
        db.kvSet("${Progressions.KV}3", PyJson.dumps(Progressions.sheetProgressions(CHO, null)!!))
        val pop = Progressions.library(db).getValue(3L).map { it.jsonObject }.single { it["key"] == JsonPrimitive(POP) }
        assertEquals(PyJson.loads("[[0, \"Verse\"], [1, \"Chorus\"]]"), pop["parts"])
        assertEquals(JsonPrimitive(2), Progressions.libraryParts(db).getValue(3L)["partCount"])
        // a song whose parts are all held on one chord: none
        db.kvSet("${Progressions.KV}4", "{\"sections\": [{\"at\": 0, \"part\": \"Verse\", \"key\": \"I\", " +
                                        "\"numerals\": [\"I\"], \"colours\": [\"axis\"]}]}")
        assertEquals(setOf(3L), Progressions.libraryParts(db).keys)
    }

    @Test fun aRecordWithNoPartsGivesNone() = db { db ->
        // an older caracole's (no "at") and odd types ("at": "1", -1, true, 1.5; "part": 3)
        val axis = PyJson.dumps(Progressions.sheetProgressions(AXIS, "C major", "chords")!!)
        for ((from, to) in listOf("\"at\": 0, " to "", "\"at\": 0," to "\"at\": \"1\",", "\"at\": 0," to "\"at\": -1,",
                                  "\"at\": 0," to "\"at\": true,", "\"at\": 0," to "\"at\": 1.5,",
                                  "\"part\": \"Verse\"" to "\"part\": 3")) {
            val odd = PyJson.dumps(Progressions.sheetProgressions(VERSE, "C major", "chords")!!).replace(from, to)
            assertTrue(odd != PyJson.dumps(Progressions.sheetProgressions(VERSE, "C major", "chords")!!), from)
            db.kvSet("${Progressions.KV}5", odd)
            assertTrue(Progressions.library(db).getValue(5L).all { it.jsonObject["parts"] == JsonArray(emptyList()) }, odd)
            assertEquals(emptyMap(), Progressions.libraryParts(db), odd)
        }
        db.kvSet("${Progressions.KV}3", axis)
        assertEquals(setOf(3L), Progressions.libraryParts(db).keys)
    }

    @Test fun stepsNeedNoKeyAndAreTheSmallestTurnAsTextAndTheLoopIsTurnedToItsTonic() {
        assertEquals("2m 8M 7M 7M", Progressions.sectionSteps(listOf("vi", "IV", "I", "V")))
        assertEquals("2m 8M 7M 7M", Progressions.sectionSteps(listOf("I", "V", "vi", "IV")))
        // text, not numbers: "10M 2M" before "2M 10M"
        assertEquals("10M 2M", Progressions.sectionSteps(listOf("I", "♭VII")))
        assertEquals("0M", Progressions.sectionSteps(listOf("I", "I")))
        // a slash chord's root is the chord's, never the bass; a sus chord's third "?"; a held chord's its first written
        assertEquals("5M 7M", Progressions.sectionSteps(listOf("I/3", "IV")))
        assertEquals("5? 7M", Progressions.sectionSteps(listOf("I", "IVsus4", "IV")))
        assertEquals("", Progressions.sectionSteps(listOf("I", "x")))
        assertEquals("", Progressions.sectionSteps(emptyList()))
        assertEquals(listOf("I", "V", "vi", "IV"), Progressions.sectionTonic(listOf("vi", "IV", "I", "V")))
        assertNull(Progressions.sectionTonic(listOf("I", "V")))
        assertNull(Progressions.sectionTonic(listOf("ii", "V")))
    }

    @Test fun anAutoSheetsRecordIsHeardAndGetsNoColourThatNeedsExtensions() {
        val sheet = "{title: X}\n{key: C}\n{comment: Verse}\n[Cmaj7]a [Am9]b [Fmaj7]c [Gsus4]d [Cmaj7]a [Am9]b [Fmaj7]c [Gsus4]d\n"
        val human = Progressions.sheetProgressions(sheet, null)!!
        val auto = Progressions.sheetProgressions(sheet, null, auto = true)!!
        assertNull(human["heard"])
        assertEquals(JsonPrimitive(true), auto["heard"])
        assertTrue("colour-chords" in human.getValue("sections").jsonArray[0].jsonObject.getValue("colours").jsonArray
            .map { it.jsonPrimitive.content })
        assertTrue(auto.getValue("sections").jsonArray[0].jsonObject["colours"]?.jsonArray.orEmpty()
            .none { it.jsonPrimitive.content == "colour-chords" })
    }

    @Test fun aSongsColoursThatAreChipsAndItsSongsByColour() = db { db ->
        db.kvSet("${Progressions.KV}3", PyJson.dumps(Progressions.sheetProgressions(CHO, null)!!))
        db.kvSet("${Progressions.KV}4", "{\"sections\": [{\"colours\": [\"flat-seven/borrowed\", \"neo-riemannian\"]}]}")
        assertEquals(mapOf(3L to strings(listOf("axis"))), Progressions.colours(db))
    }

    @Test fun aRecordADeviceOrAnOlderCaracoleLeftOddIsReadAsNone() = db { db ->
        for (odd in listOf("[]", "\"x\"", "{\"sections\": \"x\"}", "{\"sections\": [1, {\"key\": 2}, {\"numerals\": [\"I\"]}]}")) {
            db.kvSet("${Progressions.KV}1", odd)
            assertEquals(emptyMap(), Progressions.library(db), odd)
        }
    }

    @Test fun aRecordAnOlderCaracoleWroteWithNoKindFilledOrFormReadsAsANewOneAndGainsThemAtTheNextRecord() = db { db ->
        val sheet = CHO + "{comment: Verse 2}\nwords alone\n"
        val now = Progressions.sheetProgressions(sheet, null)!!
        val older = JsonObject(now.filterKeys { it != "form" } + ("sections" to JsonArray((now["sections"] as JsonArray).map { s ->
            JsonObject((s as JsonObject).filterKeys { it != "kind" && it != "filled" })
        })))
        db.kvSet("${Progressions.KV}4", PyJson.dumps(older))
        val read = Progressions.library(db)
        db.kvSet("${Progressions.KV}4", PyJson.dumps(now))
        assertEquals(Progressions.library(db), read)
        // odd types in the new members, as a device might write them: read as before
        val odd = PyJson.dumps(now).replace("\"kind\": \"verse\"", "\"kind\": 3").replace("\"filled\": true", "\"filled\": \"x\"")
        db.kvSet("${Progressions.KV}4", odd)
        assertEquals(read, Progressions.library(db))
        // the next record writes the new members over the older one
        db.kvSet("${Progressions.KV}4", PyJson.dumps(older))
        Progressions.record(db, 4, sheet, null)
        assertEquals(PyJson.dumps(now), db.kvGet("${Progressions.KV}4"))
    }

    @Test fun aRecordMilestone3sOr4sCodeWroteReadsAsANewOneAndGainsStepsColoursAndHeardAtTheNextRecord() = db { db ->
        val now = Progressions.sheetProgressions(CHO, null, auto = true)!!
        val lean = setOf("steps", "tonic", "colours")
        val older = JsonObject(now.filterKeys { it != "heard" } + ("sections" to JsonArray((now["sections"] as JsonArray).map { s ->
            JsonObject((s as JsonObject).filterKeys { it !in lean })
        })))
        db.kvSet("${Progressions.KV}4", PyJson.dumps(older))
        val read = Progressions.library(db)
        // an older record: its progressions as before, with no steps; no colours
        assertEquals(setOf(JsonPrimitive("")), read.getValue(4L).map { it.jsonObject.getValue("steps") }.toSet())
        assertEquals(emptyMap(), Progressions.colours(db))
        // odd types in the new members, as a device might write them: read as none
        val odd = PyJson.dumps(now).replace("\"steps\": \"2m 8M 7M 7M\"", "\"steps\": 7")
            .replace("\"colours\": [\"axis\"]", "\"colours\": [\"axis\", 3]").replace("\"heard\": true", "\"heard\": \"x\"")
        db.kvSet("${Progressions.KV}4", odd)
        assertEquals(read, Progressions.library(db))
        assertEquals(emptyMap(), Progressions.colours(db))
        // the next record writes the new members over the older one
        db.kvSet("${Progressions.KV}4", PyJson.dumps(older))
        Progressions.record(db, 4, CHO, null, auto = true)
        assertEquals(PyJson.dumps(now), db.kvGet("${Progressions.KV}4"))
        assertEquals(mapOf(4L to strings(listOf("axis"))), Progressions.colours(db))
        assertEquals("2m 8M 7M 7M", Progressions.library(db).getValue(4L)[0].jsonObject.getValue("steps").jsonPrimitive.content)
    }

    private companion object {
        const val POP = "I V vi IV"
        const val POP_MINOR = "i ♭VI ♭III ♭VII"
        const val ANDALUSIAN = "V i ♭VII ♭VI"
        const val AXIS = "{title: T}\n{key: C}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n[Am]a [F]b [C]c [G]d\n" +
            "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n[C]a [G]b [Am]c [F]d\n{comment: Chorus}\n[C]a [F]b [C]c [F]d\n" +
            "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n[C]a [G]b [Am]c [F]d\n"
        const val VERSE = "{title: T}\n{key: C}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n[Am]a [F]b [C]c [G]d\n"
        const val CHO = "{title: Synthetic Song}\n{artist: Placeholder Band}\n{key: C}\n{comment: Verse}\n" +
            "[Am]Words to [F]sing, [C]only for the [G]test\n[Am]more [F]words, [C]still a [G]test\n" +
            "{comment: Chorus}\n[C]la la [G]la, [Am]la la [F]la\n{comment: Outro}\n[C]end\n"
    }
}
