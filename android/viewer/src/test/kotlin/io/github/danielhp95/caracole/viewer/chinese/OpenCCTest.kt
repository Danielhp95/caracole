package io.github.danielhp95.caracole.viewer.chinese

import io.github.danielhp95.caracole.viewer.chinese.OpenCC.Config
import io.github.danielhp95.caracole.viewer.testing.replays.ChineseReplay
import org.junit.Test
import kotlin.test.assertEquals

/** viewer.chinese.OpenCC converts as OpenCC 1.4 does for hanzi.py: every record of vectors/viewer/opencc.jsonl
 * (ChineseReplay); here the version its data is of, and that what holds no Chinese, astral characters among it, stays. */
class OpenCCTest {
    @Test fun theDataIsOfTheOpenCCThisPorts() {
        // OpenCC.kt ports OpenCC 1.4's config, segmentation and conversion: read a new version's before changing this.
        assertEquals("1.4.0", OpenCC.VERSION)
        assertEquals("1.4.1", OpenCC.PACKAGE)
    }

    @Test fun everyRecordIsOpenCCs() = ChineseReplay.everyOpenCCRecordIsOpenCCs()

    @Test fun whateverElseATextHoldsStaysAsItIs() {
        for (config in Config.entries) {
            assertEquals("", OpenCC.convert(config, ""))
            assertEquals("Hello, world! 😀 가 か", OpenCC.convert(config, "Hello, world! 😀 가 か"))
        }
    }
}
