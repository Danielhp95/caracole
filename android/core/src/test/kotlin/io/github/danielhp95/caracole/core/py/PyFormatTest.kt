package io.github.danielhp95.caracole.core.py

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.replays.PyFormatRecords
import org.junit.Test
import java.util.Locale
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

/** PyFormat and PyUnicode.eastAsianWidth against vectors/py/format_numbers.jsonl and format_width.jsonl: Python's
 * `f` and `%` specs, round() and unicodedata.east_asian_width. */
class PyFormatTest {
    @Test fun everyFormatAndRoundRecordAnswersAsPythonDid() {
        val misses = Misses("py/format_numbers.jsonl")
        PyFormatRecords.numbers(misses)
        misses.assertNone()
    }

    @Test fun everyCodePointIsAsWideAsPythonSays() {
        val misses = Misses("py/format_width.jsonl")
        PyFormatRecords.widths(misses)
        assertEquals(0x110000, misses.checked)
        misses.assertNone()
    }

    @Test fun gIsSixSignificantDigitsWithAnExponentOutsideMinusFourToSix() {
        // Each Python's own `format(x, "g")`, computed by CPython 3.14.
        val said = listOf(4.8 to "4.8", 4.835 to "4.835", 0.0 to "0", -0.0 to "-0", 1e6 to "1e+06",
                          999999.5 to "1e+06", 123456.7 to "123457", 1e-5 to "1e-05", 0.0001 to "0.0001",
                          0.00012345678 to "0.000123457", 5.0 to "5", 3.14159265 to "3.14159", 2.5e-7 to "2.5e-07",
                          1e16 to "1e+16", -4.75 to "-4.75", 4.999995 to "5", 4.9999949 to "4.99999",
                          Double.POSITIVE_INFINITY to "inf", Double.NaN to "nan")
        for ((x, g) in said) assertEquals(g, PyFormat.general(x), "format($x, 'g')")
    }

    @Test fun theDefaultLocaleChangesNothing() {
        val before = Locale.getDefault()
        try {
            Locale.setDefault(Locale.GERMANY)
            assertEquals("1234.50", PyFormat.fixed(1234.5, 2))
            assertEquals("12.5%", PyFormat.percent(0.125, 1))
        } finally {
            Locale.setDefault(before)
        }
    }

    @Test fun roundRefusesNanInfinitiesAndWholeNumbersPastALong() {
        assertFailsWith<IllegalArgumentException> { PyFormat.roundHalfEven(Double.NaN) }  // ValueError
        assertFailsWith<ArithmeticException> { PyFormat.roundHalfEven(Double.POSITIVE_INFINITY) }  // OverflowError
        assertFailsWith<ArithmeticException> { PyFormat.roundHalfEven(9.223372036854775808e18) }  // Python: an int
        assertFailsWith<ArithmeticException> { PyFormat.roundHalfEven(-1e19) }
    }
}
