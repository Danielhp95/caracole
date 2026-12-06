package io.github.danielhp95.caracole.core.ireal

import io.github.danielhp95.caracole.core.http.IRealParseError
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.replays.IRealReplay
import org.junit.Test
import kotlin.random.Random
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

/**
 * iReal Pro's forum on the phone: IRealReplay (vectors/ireal/) on the JVM, and the decoder's one error on input no
 * Python record can hold (a lone surrogate, which a corpus never writes).
 */
class IRealTest {
    @Test fun theCorpusIsAnsweredAsPythonAnswersIt() {
        val misses = Misses("ireal")
        IRealReplay.replay(misses)
        misses.assertNone()
    }

    @Test fun theDecoderRaisesItsOwnErrorAloneOnAnyText() {
        val random = Random(1460)
        val alphabet = "C7^-|[]{}Z*ATNxrnQS<>()WXyQLZKcl 𝄞𐀀é"
        repeat(2000) {
            val music = buildString { repeat(random.nextInt(0, 120)) { append(alphabet[random.nextInt(alphabet.length)]) } }
            for (scheme in listOf("irealb", "irealbook")) {
                val tune = IRealTune("X", "Y Z", "Swing", "C", if (scheme == "irealb") IReal.MAGIC + music else music, scheme)
                try {
                    tune.chart()
                    tune.time
                } catch (e: IRealParseError) {
                    // its own error: an answer
                }
            }
            IReal.parseLink("irealb://$music")
            IReal.unscramble(music)
        }
    }

    @Test fun aTuneWithNoChordIsAParseErrorInPythonsWords() {
        val e = assertFailsWith<IRealParseError> { IRealTune("Silence", "", "", "C", "n   |n   Z", "irealbook").chart() }
        assertEquals("ireal: no chord in the chart of “Silence”", e.message)
    }
}
