package io.github.danielhp95.caracole.viewer.chinese

import io.github.danielhp95.caracole.viewer.chinese.OpenCC.Config
import io.github.danielhp95.caracole.viewer.testing.replays.ChineseReplay
import org.junit.Test
import kotlin.test.assertEquals

/** viewer.chinese.Hanzi is viewer/hanzi.py: every record of vectors/viewer/hanzi.jsonl (ChineseReplay), and here
 * that a text keeps its length in UTF-16, NULs, compatibility and astral characters among it. */
class HanziTest {
    @Test fun everyRecordIsHanziPys() = ChineseReplay.everyHanziRecordIsHanziPys()

    @Test fun onlyChineseCharactersChangeAndATextKeepsItsLength() {
        assertEquals("Hello 頭髮，ok 2! [x]", Hanzi.converted(Config.S2TW, "Hello 头发，ok 2! [x]"))
        // OpenCC's answer of another length (a NUL ends a segment) is made again a character at a time.
        assertEquals("頭發\u0000頭發", Hanzi.converted(Config.S2TW, "头发\u0000头发"))
        assertEquals("岂", Hanzi.converted(Config.T2S, "\uF900"))
        assertEquals("𠀀頭髮", Hanzi.converted(Config.S2TW, "𠀀头发"))
    }
}
