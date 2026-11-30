"""Arquivos soltos na tela inicial (rdf/pdftools/suggest.py): quais ferramentas aparecem, e em que ordem."""

import tempfile
import unittest
from pathlib import Path

import _source  # noqa: F401  (coloca a raiz do projeto no sys.path)
from rdf.pdftools import suggest
from rdf.pdftools.registry import TOOLS_BY_ID


class SuggestTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def touch(self, *names):
        paths = []
        for name in names:
            path = self.tmp / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'x')
            paths.append(str(path))
        return paths

    def test_several_pdfs_suggest_merging_and_printing_first(self):
        found = suggest.suggest(self.touch('a.pdf', 'b.pdf', 'c.pdf'))
        self.assertEqual(found.suggested[:3], ('merge', suggest.PRINT, 'renamer'))
        self.assertEqual(len(found.files), 3)
        self.assertNotIn('split', found.suggested + found.others)  # trabalha com um arquivo por vez
        self.assertIn('rotate', found.others)

    def test_a_single_pdf_suggests_printing_and_the_one_file_tools(self):
        found = suggest.suggest(self.touch('contrato.pdf'))
        self.assertEqual(found.suggested, (suggest.PRINT, 'compress', 'split', 'remove', 'rotate'))
        self.assertNotIn('merge', found.others)  # unir precisa de pelo menos dois
        self.assertIn('metadata', found.others)

    def test_photos_suggest_turning_them_into_a_pdf(self):
        found = suggest.suggest(self.touch('folha1.jpg', 'folha2.png'))
        self.assertEqual(found.suggested[:2], ('images-to-pdf', 'renamer'))
        self.assertIn('merge', found.suggested)

    def test_office_documents_never_go_to_the_renamer_or_to_pdf_only_tools(self):
        found = suggest.suggest(self.touch('relatorio.docx'))
        self.assertEqual(found.suggested[0], suggest.PRINT)
        everything = found.suggested + found.others
        for left_out in ('renamer', 'repair', 'unlock', 'images-to-pdf'):
            self.assertNotIn(left_out, everything)

    def test_mixed_files_suggest_putting_them_together(self):
        found = suggest.suggest(self.touch('a.pdf', 'foto.jpg', 'notas.txt'))
        self.assertEqual(found.suggested[:2], ('merge', suggest.PRINT))
        self.assertNotIn('renamer', found.suggested + found.others)  # o .txt o renomeador não lê

    def test_folders_bring_their_files_and_unknown_files_are_ignored(self):
        self.touch('lote/b.pdf', 'lote/A.pdf', 'lote/sub/c.pdf', 'lote/programa.exe')
        found = suggest.suggest([str(self.tmp / 'lote'), *self.touch('extra.zip')])
        self.assertEqual([Path(path).name for path in found.files], ['A.pdf', 'b.pdf'])  # sem subpastas

    def test_nothing_usable_suggests_nothing(self):
        found = suggest.suggest(self.touch('programa.exe', 'planilha.zip'))
        self.assertEqual((found.files, found.suggested, found.others), ((), (), ()))
        self.assertEqual(suggest.suggest([]).suggested, ())

    def test_the_same_file_twice_counts_once(self):
        path = self.touch('a.pdf')[0]
        self.assertEqual(len(suggest.suggest([path, path]).files), 1)

    def test_every_suggestion_is_a_real_tool_and_appears_once(self):
        for names in (('a.pdf',), ('a.pdf', 'b.pdf'), ('a.png',), ('a.docx',), ('a.pdf', 'b.jpg')):
            with self.subTest(names=names):
                found = suggest.suggest(self.touch(*names))
                everything = found.suggested + found.others
                self.assertEqual(len(everything), len(set(everything)))
                self.assertLessEqual(len(found.suggested), suggest.MAX_SUGGESTED)
                self.assertTrue(all(item == suggest.PRINT or item in TOOLS_BY_ID for item in everything))

    def test_the_renamer_reads_the_same_formats_as_its_screen(self):
        from rdf.core.io_files import INPUT_EXTENSIONS

        self.assertEqual(suggest.RENAMER_EXTENSIONS, frozenset(INPUT_EXTENSIONS))

    def test_describe(self):
        self.assertEqual(suggest.describe(['a.pdf']), '1 PDF')
        self.assertEqual(suggest.describe(['a.pdf', 'b.PDF']), '2 PDFs')
        self.assertEqual(suggest.describe(['a.jpg', 'b.png']), '2 imagens')
        self.assertEqual(suggest.describe(['a.docx']), '1 documento')
        self.assertEqual(suggest.describe(['a.pdf', 'b.jpg', 'c.txt']), '3 arquivos')


if __name__ == '__main__':
    unittest.main()
