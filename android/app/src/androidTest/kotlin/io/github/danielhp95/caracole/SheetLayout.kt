package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.mirror.Manifest
import io.github.danielhp95.caracole.mirror.Mirror

/**
 * A sheet viewer's layout, as PagesOnDeviceTest checks it: [LAID_OUT], what went wrong
 * with its chords; a Chinese sheet's readings and words.
 */
internal object SheetLayout {
    /** The words of the scenario's Chinese sheet (tests/helpers/e2e_library.py's `words`) as written, in Simplified
     * characters, and in Traditional ones. */
    const val SIMPLIFIED = "这是为测试编的歌词"
    const val TRADITIONAL = "這是為測試編的歌詞"

    /** How many of the sheet's characters show their reading (Pinyin on), each a ruby with a reading. */
    const val READINGS = """Array.from(document.querySelectorAll('#sheet ruby.py'))
        .filter((r) => (r.querySelector('rt') || {}).textContent).length"""

    /** The words the sheet's lines show, a line each, their chords and readings left out. */
    const val WORDS = """Array.from(document.querySelectorAll('#sheet section.sec > p.l')).map((line) => {
        const copy = line.cloneNode(true); copy.querySelectorAll('.c, rt').forEach((e) => e.remove());
        return copy.textContent;
      }).join('\n')"""

    /**
     * What went wrong with the sheet's chords (`wrong`, the first few, and `count`), the widths the viewer gave
     * its columns (`widths`), the text size the viewer sets (`fs`, its `--fs`) and its first chord's width.
     */
    const val LAID_OUT = """(() => {
        const wrong = [];
        const glyph = (node) => { const r = document.createRange(); r.selectNodeContents(node); return r.getBoundingClientRect(); };
        document.querySelectorAll('#sheet section.sec > p.l').forEach((line, n) => {
          const rows = new Map();
          let before = null;
          for (const col of line.querySelectorAll(':scope > .s')) {
            const c = col.querySelector(':scope > .c'), y = col.querySelector(':scope > .y');
            if (!c || !y) continue;
            const name = c.textContent, cr = c.getBoundingClientRect(), yr = y.getBoundingClientRect();
            if (Math.abs(cr.left - yr.left) > 1) wrong.push(name + ' is not over its syllable');
            if (cr.bottom > yr.top + 1) wrong.push(name + ' is over its line');
            const ruby = y.querySelector('ruby.py');
            if (ruby) {
              const rt = ruby.querySelector('rt').getBoundingClientRect();
              if (cr.bottom > rt.top + 1) wrong.push(name + ' is over its reading');
              if (rt.bottom > glyph(ruby.firstChild).top + 1) wrong.push(name + "'s reading is over its character");
            }
            if (before && Math.abs(before.top - cr.top) < 2 && before.right > cr.left + 0.5) wrong.push(before.name + ' runs into ' + name);
            before = {top: cr.top, right: cr.right, name: name};
            const row = Math.round(yr.bottom);
            rows.set(row, (rows.get(row) || []).concat([cr.top]));
          }
          for (const tops of rows.values()) if (Math.max(...tops) - Math.min(...tops) > 1) wrong.push('line ' + n + ': chords at several heights');
        });
        return JSON.stringify({wrong: wrong.slice(0, 5), count: wrong.length,
          widths: Array.from(document.querySelectorAll('#sheet .s > .y')).map((y) => y.style.minWidth).join(','),
          fs: getComputedStyle(document.documentElement).getPropertyValue('--fs').trim(),
          chord: document.querySelector('#sheet .c').getBoundingClientRect().width});
      })()"""

    /** The path of the copy's Chinese sheet whose page carries readings (the data's `pinyin`, which a sheet whose
     * words hold no Chinese has none of, whatever its title); a library without one fails. */
    fun chineseSheet(mirror: Mirror, manifest: Manifest): String =
        manifest.entries
            .filter { e -> e.path.endsWith("/sheet.html") && e.path.any { it.code in 0x4E00..0x9FFF } }
            .firstOrNull { e -> "\"pinyin\":" in mirror.blob(e.sha256).readText() }?.path
            ?: throw AssertionError("no Chinese sheet of this library carries readings: the scenario's computer " +
                                    "(tests/helpers/e2e_library.py) has one, 茉莉花")
}
