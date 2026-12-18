package io.github.danielhp95.caracole.core.html

import io.github.danielhp95.caracole.core.html.internal.token.Attribute
import io.github.danielhp95.caracole.core.html.internal.token.Preprocess
import io.github.danielhp95.caracole.core.html.internal.token.Token
import io.github.danielhp95.caracole.core.html.internal.token.Tokenizer
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.replays.HtmlReplay
import io.github.danielhp95.caracole.core.testing.replays.TokensTree
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** core.html's preprocessing and tokenizer: lexbor's tokens (docs/superpowers/specs/2026-11-03-html-parsing.md). */
class TokenizerTest {
    /** Every token as a short text: the characters joined between two other tokens. */
    private fun tokens(html: String, foreign: Boolean = false): List<String> {
        val tokenizer = Tokenizer(html)
        tokenizer.foreignContent = { foreign }
        val out = ArrayList<String>()
        val text = StringBuilder()
        while (true) {
            val token = tokenizer.next()
            if (token is Token.Characters) { text.append(token.data); continue }
            if (text.isNotEmpty()) { out += "#" + text; text.setLength(0) }
            when (token) {
                is Token.StartTag -> {
                    out += "<" + token.name + token.attributes.joinToString("") { " ${it.name}=${it.value}" } +
                        (if (token.selfClosing) " /" else "") + ">"
                    Tokenizer.contentFor(token.name)?.let { if (!foreign) tokenizer.switchTo(it) }
                }
                is Token.EndTag -> out += "</" + token.name + ">"
                is Token.Comment -> out += "!" + token.data
                is Token.ProcessingInstruction -> out += "?" + token.target + "|" + token.data
                is Token.Doctype -> out += "D" + token.name + "|" + token.publicId + "|" + token.systemId +
                    (if (token.forceQuirks) "|quirks" else "")
                else -> { out += "EOF"; return out }
            }
        }
    }

    @Test fun newlinesAreLineFeedsBeforeTokenizing() {
        assertEquals("a\nb\nc\n\nd", Preprocess.text("a\r\nb\rc\r\r\nd"))
        assertEquals("x", Preprocess.text("x"))
        assertEquals("�b", Preprocess.bytes(byteArrayOf(0xFF.toByte(), 'b'.code.toByte())))
        assertEquals(listOf("<pre>", "#\nA\nB\nC", "</pre>", "EOF"), tokens("<pre>\nA\r\nB\rC</pre>"))
    }

    @Test fun numericReferencesFollowTheSpecsTable() {
        assertEquals(listOf("#€‚ƒ\u0081Ÿ���﷐\r\u001F", "EOF"),
                     tokens("&#x80;&#x82;&#x83;&#x81;&#x9F;&#xD800;&#x110000;&#99999999999;&#xFDD0;&#13;&#x1F;"))
        assertEquals(listOf("#𝄞", "EOF"), tokens("&#x1D11E;"))
    }

    @Test fun attributesKeepTheFirstOfDuplicatesAndANullForNoValue() {
        val tag = Tokenizer("<a HREF=X Href=y href title='' b= c=>").next() as Token.StartTag
        assertEquals(listOf(Attribute("href", "X"), Attribute("title", ""), Attribute("b", "c=")), tag.attributes)
        val bare = Tokenizer("<a b c=>").next() as Token.StartTag
        assertEquals(listOf(Attribute("b", null), Attribute("c", null)), bare.attributes)
        assertEquals(listOf("<a \"x\"=1 'y'=2 <z=3 =w=null>", "EOF"), tokens("<a \"x\"=1 'y'=2 <z=3 =w>"))
        assertEquals(listOf("<a b=null c=d />", "EOF"), tokens("<a/b/c=d />"))
        assertEquals(listOf("<br />", "<p>", "</p>", "EOF"), tokens("<br/><p></p x=y>"))
    }

    @Test fun theTokensTreeReadsTheProbesPages() {
        val pre = TokensTree.read("<div id=t_body><pre>\nA\r\nB\rC</pre></div>")
        assertEquals("A\nB\nC", pre.text)
        assertTrue(pre.quirks)
        val script = TokensTree.read("<pre><script>var x='<b>';</script>T<br>U<!--c-->V</pre>")
        assertEquals("var x='<b>';TUV", script.text)
        assertEquals(listOf("c"), script.comments)
        val body = TokensTree.read("<!doctype html><html a=1><body b=2><html a=3 c=4><body b=5 d=6><p>x")
        assertEquals(listOf("html" to listOf(Attribute("a", "1"), Attribute("c", "4")),
                            "body" to listOf(Attribute("b", "2"), Attribute("d", "6"))), body.attrs)
        assertEquals(false, body.quirks)
    }

    @Test fun everyRecordOfTheTokensVectorsIsLexbors() {
        HtmlReplay.tokens(Misses("html"))
    }
}
