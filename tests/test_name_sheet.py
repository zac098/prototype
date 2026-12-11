"""Planilha dos nomes identificados no renomeador (rdf.core.name_sheet), sem interface."""

import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import _source  # coloca a raiz do projeto no sys.path
from rdf.core.batch import Batch
from rdf.core.name_sheet import HEADER, has_identified_names, identified_rows, write_name_sheet, write_xlsx

NS = {'x': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def read_cells(path):
    """As linhas da planilha como listas de texto, lidas direto do XML (todas as células são texto em linha)."""
    with zipfile.ZipFile(path) as archive:
        self_check = archive.testzip()
        assert self_check is None, self_check
        sheet = ElementTree.fromstring(archive.read('xl/worksheets/sheet1.xml'))
    rows = []
    for row in sheet.find('x:sheetData', NS):
        cells = []
        for cell in row:
            assert cell.get('t') == 'inlineStr', cell.attrib
            cells.append(''.join(part.text or '' for part in cell.iter(f'{{{NS["x"]}}}t')))
        rows.append(cells)
    return rows


def make_batch():
    batch = Batch()
    batch.files = ['/lote/b.pdf', '/lote/a.pdf', '/lote/atestado.pdf', '/lote/ilegivel.pdf', '/lote/pendente.pdf']
    batch.rows = {
        '/lote/b.pdf': {'chapa': '00123', 'nome': 'Ícaro Souza', 'mes': 'OUTUBRO', 'status': 'OK', 'new': 'b-novo.pdf'},
        '/lote/a.pdf': {'chapa': '777', 'nome': 'Ana Lima', 'mes': 'MARÇO', 'status': 'REVISAR', 'new': ''},
        '/lote/atestado.pdf': {'category': 'Atestados', 'nome': None, 'status': 'OK'},
        '/lote/ilegivel.pdf': {'chapa': None, 'nome': None, 'status': 'NAO RECONHECIDO'},
    }
    return batch


class IdentifiedRowsTests(unittest.TestCase):
    def test_only_timesheets_with_a_name_enter_sorted_by_name(self):
        rows = identified_rows(make_batch())
        self.assertEqual(
            rows,
            [
                ('777', 'Ana Lima', 'MARÇO', 'REVISAR', 'a.pdf', ''),
                ('00123', 'Ícaro Souza', 'OUTUBRO', 'OK', 'b.pdf', 'b-novo.pdf'),
            ],
        )

    def test_a_manual_correction_is_what_goes_to_the_sheet(self):
        batch = make_batch()
        batch.correct('/lote/ilegivel.pdf', {'chapa': '555', 'nome': 'Bruno Reis', 'mes': 'MAIO'})
        names = [row[1] for row in identified_rows(batch)]
        self.assertEqual(names, ['Ana Lima', 'Bruno Reis', 'Ícaro Souza'])

    def test_nothing_identified(self):
        batch = Batch()
        self.assertFalse(has_identified_names(batch))
        batch.files = ['/lote/atestado.pdf']
        batch.rows = {'/lote/atestado.pdf': {'category': 'Atestados', 'nome': None}}
        self.assertFalse(has_identified_names(batch))
        self.assertTrue(has_identified_names(make_batch()))


class WriteTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def test_the_sheet_keeps_every_value_as_text(self):
        """Matrícula com zero à esquerda, acentos, sinais de XML e um nome que parece fórmula: tudo volta igual."""
        target = self.tmp / 'nomes.xlsx'
        rows = [('00123', '=SOMA(1;2) & <b>"x"</b>', 'MARÇO', 'OK', 'ç.pdf', ' espaço ')]
        write_xlsx(target, HEADER, rows)
        self.assertEqual(read_cells(target), [list(HEADER), list(rows[0])])

    def test_the_header_is_bold_frozen_and_filtered(self):
        target = self.tmp / 'nomes.xlsx'
        self.assertEqual(write_name_sheet(make_batch(), target), 2)
        with zipfile.ZipFile(target) as archive:
            sheet = archive.read('xl/worksheets/sheet1.xml').decode('utf-8')
            names = set(archive.namelist())
        self.assertIn('<autoFilter ref="A1:F3"/>', sheet)
        self.assertIn('state="frozen"', sheet)
        self.assertIn('s="1"', sheet.split('<row r="2">')[0])  # só o cabeçalho usa o estilo em negrito
        self.assertNotIn('s="1"', sheet.split('<row r="2">')[1])
        self.assertTrue({'[Content_Types].xml', 'xl/workbook.xml', 'xl/styles.xml'} <= names)

    def test_saving_over_an_existing_sheet_replaces_it_and_leaves_no_temporary_file(self):
        target = self.tmp / 'nomes.xlsx'
        target.write_text('planilha antiga', encoding='utf-8')
        write_name_sheet(make_batch(), target)
        self.assertEqual(len(read_cells(target)), 3)
        self.assertEqual([p.name for p in self.tmp.iterdir()], ['nomes.xlsx'])

    def test_a_failed_write_keeps_the_old_file(self):
        target = self.tmp / 'nomes.xlsx'
        target.write_text('planilha antiga', encoding='utf-8')
        with self.assertRaises(TypeError):
            write_xlsx(target, HEADER, [object()])  # uma linha que não é sequência quebra no meio da gravação
        self.assertEqual(target.read_text(encoding='utf-8'), 'planilha antiga')
        self.assertEqual([p.name for p in self.tmp.iterdir()], ['nomes.xlsx'])


if __name__ == '__main__':
    unittest.main()
