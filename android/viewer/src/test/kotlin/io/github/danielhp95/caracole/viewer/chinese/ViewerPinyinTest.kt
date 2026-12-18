package io.github.danielhp95.caracole.viewer.chinese

import io.github.danielhp95.caracole.viewer.testing.replays.ChineseReplay
import org.junit.Test

/** viewer.chinese.ViewerPinyin is viewer/pinyin.py: every record of vectors/viewer/pinyin_page.jsonl (ChineseReplay),
 * whose records are test_viewer_pinyin.py's readings. */
class ViewerPinyinTest {
    @Test fun everyRecordIsPinyinPys() = ChineseReplay.everyPinyinPageRecordIsPinyinPys()
}
