package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals

class BarTitleTest {
    private val origin = "http://127.0.0.1:8739"

    @Test
    fun `on the library page the bar says the library's name alone`() {
        assertEquals("Tour D'Ær", BarTitle.of("Phone · caracole · Tour D'Ær", "$origin/", origin, "caracole"))
        assertEquals("Tour D'Ær", BarTitle.of("Phone · caracole · Tour D'Ær", "$origin/#tab=songbooks", origin, "caracole"))
        assertEquals("Tour D'Ær", BarTitle.of("Phone · caracole · Tour D'Ær", "$origin/index.html?x=1", origin, "caracole"))
        assertEquals("A · B", BarTitle.of("Phone · caracole · A · B", "$origin/", origin, "caracole"))  // a name with a dot
        assertEquals("Tabs", BarTitle.of("caracole · Tabs", "$origin/", origin, "caracole"))  // a page with no badge
    }

    @Test
    fun `a library with no name yet says the app's name`() {
        assertEquals("Debug caracole", BarTitle.of("Phone · caracole", "$origin/", origin, "Debug caracole"))
        assertEquals("caracole", BarTitle.of(null, "$origin/", origin, "caracole"))
        assertEquals("caracole", BarTitle.of("  ", null, origin, "caracole"))
    }

    @Test
    fun `any other page keeps its own title`() {
        val guitar = "Phone · Synthetic Étude · Guitar Pro 1 · caracole · Tour D'Ær"
        assertEquals(guitar, BarTitle.of(guitar, "$origin/guitar?file=a%2Fb.gp", origin, "caracole"))
        assertEquals("Greensleeves", BarTitle.of("Greensleeves", "$origin/Traditional/Greensleeves/sheet.html", origin, "c"))
        assertEquals("Look up · caracole", BarTitle.of("Look up · caracole", "$origin/lookup?q=x", origin, "caracole"))
    }
}
