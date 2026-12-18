package io.github.danielhp95.caracole.viewer.harpfit

import io.github.danielhp95.caracole.viewer.testing.replays.HarmonicaPageReplay
import org.junit.Test

/** viewer.harpfit chooses a harmonica tab's harp as viewer/harpfit.py does: every record of vectors/viewer/harpfit.jsonl
 * (HarmonicaPageReplay), whose records are test_viewer_harpfit.py's cases. */
class HarpFitTest {
    @Test fun everyHarpfitRecordIsHarpfitPys() = HarmonicaPageReplay.harpfit()
}
