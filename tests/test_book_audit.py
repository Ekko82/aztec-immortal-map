"""Synthetic EPUBs only. Run with python -IBS tests/test_book_audit.py."""
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'tools'))
import book_audit as audit


def fixture(path, extra='', href='a%20b.xhtml', doctype='', encrypted=False):
    def xhtml(title, inner):
        return ('<html xmlns="http://www.w3.org/1999/xhtml">'
                f'<head><title>{title}</title></head><body>{inner}</body></html>')

    with ZipFile(path, 'w') as z:
        z.writestr('mimetype', 'application/epub+zip')
        z.writestr('META-INF/container.xml', '''<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
          <rootfiles><rootfile full-path="OPS/book.opf"/></rootfiles></container>''')
        if encrypted:
            z.writestr('META-INF/encryption.xml', '<encryption/>')
        z.writestr('OPS/book.opf', f'''<opf:package xmlns:opf="http://www.idpf.org/2007/opf">
          <opf:metadata>PRIVATE_AUTHOR</opf:metadata>
          <opf:manifest>
            <opf:item id="front" href="front.xhtml" media-type="application/xhtml+xml"/>
            <opf:item id="c" href="c.xhtml" media-type="application/xhtml+xml"/>
            <opf:item id="b" href="b.xhtml" media-type="application/xhtml+xml"/>
            <opf:item id="a" href="{href}" media-type="application/xhtml+xml"/>
          </opf:manifest>
          <opf:spine>
            <opf:itemref idref="front"/><opf:itemref idref="a"/>
            <opf:itemref idref="b"/><opf:itemref idref="c"/>
            <opf:itemref idref="a" linear="no"/>
          </opf:spine>
          <opf:guide><opf:reference type="cover" href="front.xhtml#top"/></opf:guide>
          </opf:package>''')
        z.writestr('OPS/front.xhtml', xhtml('第九章', '<p>PRIVATE_BOOK</p>'))
        z.writestr('OPS/c.xhtml', xhtml('第三章', '<p>短</p>'))
        z.writestr('OPS/b.xhtml', xhtml('PRIVATE_BOOK', '<h2>第３章</h2><p>松花江<br/>PRIVATE_BODY</p>'))
        z.writestr('OPS/a b.xhtml', doctype + xhtml('第一章', '<h2>第一章</h2><script>隐藏</script>'
                                                    '<p>松<span>花</span>江</p><p>PRIVATE_BODY</p>' + extra))


class BookAudit(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.book = Path(work.name) / 'PRIVATE_NAME.epub'

    def cli(self, *args):
        out = io.StringIO()
        with patch.object(sys, 'argv', ['book_audit.py', *map(str, args)]), redirect_stdout(out), redirect_stderr(out):
            try:
                audit.main()
            except SystemExit as exc:
                return exc.code, out.getvalue()
        return 0, out.getvalue()

    def test_order_content_and_privacy(self):
        fixture(self.book, doctype='<!DOCTYPE html PUBLIC "XHTML" "https://invalid.local/test.dtd">')
        r = audit.audit(self.book, '松花江', short=2)
        self.assertEqual((r['count'], r['distinct'], r['gaps']), (3, 2, [2]))
        self.assertEqual(r['repeats'], {3: [(2, 3), (3, 4)]})
        self.assertEqual(r['duplicates'], [[1, 3]])
        self.assertEqual(r['short'], [3])
        self.assertEqual(r['hits'], [1, 3])
        self.assertEqual(audit.audit(self.book, '隐藏')['hits'], [])
        code, out = self.cli(self.book, '--term', 'PRIVATE_BODY')
        self.assertEqual(code, 0)
        self.assertNotIn('PRIVATE', out)
        self.assertNotIn(str(self.book.parent), out)

    def test_chinese_numbers(self):
        self.assertEqual([audit.number(t) for t in ('第十章', '两百零五章', '第一千七百六十章', '第〇九章', '预告')],
                         [10, 205, 1760, 9, None])

    def test_reject_unsafe_sources(self):
        for kwargs in ({'encrypted': True}, {'href': 'https://invalid.local/file'},
                       {'href': '%2e%2e/%2e%2e/x'}, {'doctype': '<!DOCTYPE html [<!ENTITY x "hidden">]>'},
                       {'doctype': '<!DOCTYPE html [<!ENTITY x SYSTEM "file:///PRIVATE">]>', 'extra': '&x;'}):
            with self.subTest(kwargs=kwargs):
                fixture(self.book, **kwargs)
                code, out = self.cli(self.book)
                self.assertEqual(code, 1)
                self.assertNotIn('PRIVATE', out)

    def test_missing_path_and_errors_do_not_echo_inputs(self):
        for args, expected in (([], 2), ([self.book], 1), (['--PRIVATE', self.book], 2),
                               ([self.book, '--short', 'PRIVATE'], 2), ([self.book, '--term', 'x' * 25], 2)):
            code, out = self.cli(*args)
            self.assertEqual(code, expected)
            self.assertNotIn('PRIVATE', out)


if __name__ == '__main__':
    unittest.main()
