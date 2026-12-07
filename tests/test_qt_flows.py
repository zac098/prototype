"""Fluxos visuais da 4.5.0: Marca d'água e Números de página com prévia ao vivo, Girar e Dividir pelas miniaturas.

Roda sem janela de verdade (plataforma "offscreen") e é ignorado se o PySide6 não estiver instalado.
"""

import importlib.util
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import fitz

import _source  # noqa: F401  (coloca a raiz do projeto no sys.path)
from rdf.pdftools import ops, registry

HAS_QT = importlib.util.find_spec('PySide6') is not None

if HAS_QT:
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    from rdf.core import settings
    from rdf.qt import motion
    from rdf.qt.__main__ import create_app
    from rdf.qt.window import MainWindow


def make_pdf(path, pages=1):
    with fitz.open() as document:
        for number in range(pages):
            document.new_page(width=595, height=842).insert_text((60, 80), f'Folha {number + 1}')
        document.save(path)
    return str(path)


class OperationTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def test_the_watermark_preview_is_drawn_like_the_saved_pdf(self):
        pdf = make_pdf(self.tmp / 'a.pdf')
        values = {'text': 'SIGILO', 'size': 60, 'opacity': 100, 'angle': 'Horizontal', 'color': 'Preto'}
        width, height, stride, samples, index, size = ops.preview_stamp(pdf, 'watermark', values, 400)
        self.assertEqual((width, index), (400, 0))
        self.assertAlmostEqual(height / width, 842 / 595, delta=0.01)
        self.assertEqual(len(samples), stride * height)
        blank = ops.preview_stamp(pdf, 'watermark', {**values, 'text': ''}, 400)[3]
        self.assertNotEqual(samples, blank)  # com texto, a página muda; sem texto, aparece limpa (sem erro)

    def test_the_numbers_preview_shows_the_first_numbered_page(self):
        pdf = make_pdf(self.tmp / 'a.pdf', pages=4)
        values = {'position': 'Inferior direita', 'style': '1', 'first': 1, 'start': 3, 'size': 12}
        self.assertEqual(ops.preview_stamp(pdf, 'numbers', values, 300)[4], 2)
        self.assertEqual(ops.preview_stamp(pdf, 'numbers', {**values, 'start': 99}, 300)[4], 3)  # fica no PDF

    def test_each_page_can_get_its_own_turn(self):
        pdf = make_pdf(self.tmp / 'a.pdf', pages=3)
        target = self.tmp / 'girado.pdf'
        ops.rotate_pdf(pdf, target, turns={0: 90, 2: 270, 7: 90})  # a página 8 não existe: ignorada
        with fitz.open(target) as document:
            self.assertEqual([page.rotation for page in document], [90, 0, 270])

    def test_turning_nothing_is_reported(self):
        pdf = make_pdf(self.tmp / 'a.pdf')
        with self.assertRaises(ops.PdfToolError):
            ops.rotate_pdf(pdf, self.tmp / 'b.pdf', turns={0: 360})

    def test_some_pages_without_pages_no_longer_rotates_everything(self):
        pdf = make_pdf(self.tmp / 'a.pdf', pages=2)
        tool = registry.TOOLS_BY_ID['rotate']
        values = {'angle': '90° para a direita', 'scope': 'Só algumas páginas', 'pages': ''}
        with self.assertRaises(ops.PdfToolError):
            tool.run(pdf, self.tmp / 'b.pdf', values, lambda *_: None)


@unittest.skipUnless(HAS_QT, 'PySide6 não instalado')
class FlowCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app([])

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        settings.reset()
        self.addCleanup(settings.reset)
        patch = mock.patch.object(motion, '_enabled', False)
        patch.start()
        self.addCleanup(patch.stop)
        self.window = MainWindow()
        self.window.resize(1300, 860)
        self.window.show()
        self.addCleanup(self.close_window)

    def close_window(self):
        for page in self.window.pages.values():
            live = getattr(page, 'live', None)
            if live is not None:
                live.wait()
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self.app.sendPostedEvents(None, QEvent.DeferredDelete)

    def wait_until(self, condition, timeout=10.0):
        deadline = time.monotonic() + timeout
        while not condition():
            if time.monotonic() > deadline:
                self.fail('tempo esgotado')
            self.app.processEvents()
            time.sleep(0.02)

    def run_tool(self, page, target):
        name = 'getExistingDirectory' if Path(target).suffix == '' else 'getSaveFileName'
        answer = str(target) if name == 'getExistingDirectory' else (str(target), '')
        with mock.patch(f'rdf.qt.tool_page.QFileDialog.{name}', return_value=answer):
            page.run()
        self.wait_until(lambda: not page.running)
        self.assertEqual(page.message.property('tone'), 'ok', page.message.text())


class LivePreviewTests(FlowCase):
    def test_the_watermark_shows_on_the_page_and_follows_the_options(self):
        page = self.window.open_tool('watermark')
        page.add_paths([make_pdf(self.tmp / 'a.pdf')])
        canvas = page.live.canvas
        self.wait_until(lambda: canvas.image is not None)
        self.assertTrue(page.preview_side.isHidden())  # a página grande no lugar da prévia pequena
        before = canvas.image.copy()
        page.widgets['color'].setCurrentText('Vermelho')
        page.widgets['opacity'].setValue(100)
        self.wait_until(lambda: canvas.image is not None and canvas.image != before)

    def test_clicking_a_point_chooses_where_the_number_goes(self):
        page = self.window.open_tool('page-numbers')
        page.add_paths([make_pdf(self.tmp / 'a.pdf', pages=2)])
        canvas = page.live.canvas
        self.wait_until(lambda: canvas.image is not None)
        spots = dict(canvas.hotspots())
        self.assertEqual(len(spots), 6)
        point = spots['Superior esquerda']
        canvas.mousePressEvent(
            QMouseEvent(
                QEvent.MouseButtonPress,
                point,
                QPointF(canvas.mapToGlobal(point.toPoint())),
                Qt.LeftButton,
                Qt.LeftButton,
                Qt.NoModifier,
            )
        )
        self.assertEqual(page.widgets['position'].currentText(), 'Superior esquerda')
        self.assertEqual(canvas.position, 'Superior esquerda')
        page.widgets['position'].setCurrentText('Inferior direita')
        self.assertEqual(canvas.position, 'Inferior direita')  # o campo também move o ponto escolhido
        for spot in spots.values():  # os pontos ficam fora da página: não cobrem o número
            self.assertFalse(canvas.page_rect().contains(spot))

    def test_a_missing_text_shows_the_clean_page_without_errors(self):
        page = self.window.open_tool('watermark')
        page.add_paths([make_pdf(self.tmp / 'a.pdf')])
        page.widgets['text'].setText('')
        self.wait_until(lambda: page.live.canvas.image is not None)
        self.assertEqual(page.live.canvas.message, '')


class RotateTests(FlowCase):
    def open_rotate(self, pages=4):
        page = self.window.open_tool('rotate')
        page.add_paths([make_pdf(self.tmp / 'a.pdf', pages=pages)])
        self.wait_until(lambda: page.picker.total == pages)
        return page, page.picker

    def test_the_thumbnails_show_what_the_options_will_do(self):
        page, picker = self.open_rotate()
        self.assertEqual(picker.turns, dict.fromkeys(range(4), 90))  # padrão: todas, 90° para a direita
        page.widgets['scope'].setCurrentText('Só algumas páginas')
        page.widgets['pages'].setText('2')
        self.assertEqual(picker.turns, {1: 90})
        page.widgets['angle'].setCurrentText('180°')
        self.assertEqual(picker.turns, {1: 180})

    def test_turning_some_thumbnails_fills_the_options(self):
        page, picker = self.open_rotate()
        picker.act('reset')
        self.assertEqual(picker.turns, {})
        picker.grid.item(0).setSelected(True)
        picker.grid.item(2).setSelected(True)
        picker.act('turn_left')
        self.assertEqual(picker.turns, {0: 270, 2: 270})
        self.assertEqual(page.widgets['angle'].currentText(), '90° para a esquerda')
        self.assertEqual(page.widgets['scope'].currentText(), 'Só algumas páginas')
        self.assertEqual(page.widgets['pages'].text(), '1, 3')
        self.assertIsNone(page.mixed_turns)

    def test_different_turns_per_page_go_to_the_pdf(self):
        page, picker = self.open_rotate(pages=3)
        picker.act('reset')
        picker.turn([0], 90)
        picker.turn([2], 180)
        self.assertEqual(page.mixed_turns, {0: 90, 2: 180})
        self.assertIn('diferentes', picker.message.text())
        target = self.tmp / 'girado.pdf'
        self.run_tool(page, target)
        with fitz.open(target) as document:
            self.assertEqual([p.rotation for p in document], [90, 0, 180])

    def test_double_click_turns_one_page(self):
        _page, picker = self.open_rotate(pages=2)
        picker.act('reset')
        picker.grid.itemDoubleClicked.emit(picker.grid.item(1))
        self.assertEqual(picker.turns, {1: 90})


class SplitTests(FlowCase):
    def open_split(self, pages=9):
        page = self.window.open_tool('split')
        page.add_paths([make_pdf(self.tmp / 'a.pdf', pages=pages)])
        self.wait_until(lambda: page.picker.total == pages)
        return page, page.picker

    def test_clicking_pages_cuts_the_pdf_into_parts(self):
        page, picker = self.open_split()
        picker.act('reset')
        self.assertEqual(page.widgets['ranges'].text(), '1-9')
        picker.toggle_cut(3)
        picker.toggle_cut(7)
        self.assertEqual(page.widgets['ranges'].text(), '1-3, 4-7, 8-9')
        self.assertEqual(picker.starts(), [3, 7])
        picker.toggle_cut(3)  # clicar de novo junta com a parte anterior
        self.assertEqual(page.widgets['ranges'].text(), '1-7, 8-9')
        out = self.tmp / 'partes'
        out.mkdir()
        self.run_tool(page, out)
        self.assertEqual(len(list(out.rglob('*.pdf'))), 2)  # numa pasta com o nome do PDF

    def test_the_other_modes_show_their_parts_and_a_click_switches_to_ranges(self):
        page, picker = self.open_split(pages=6)
        page.widgets['mode'].setCurrentText('A cada N páginas')
        page.widgets['every'].setValue(2)
        self.assertEqual(picker.parts(), [[0, 1], [2, 3], [4, 5]])
        picker.toggle_cut(1)
        self.assertEqual(page.widgets['mode'].currentText(), 'Por intervalos')
        self.assertEqual(page.widgets['ranges'].text(), '1, 2, 3-4, 5-6')

    def test_typing_ranges_colors_the_thumbnails(self):
        page, picker = self.open_split(pages=6)
        page.widgets['ranges'].setText('1-2, 5-6')
        self.assertEqual(picker.parts(), [[0, 1], [4, 5]])  # 3 e 4 ficam de fora (sem cor de parte)
        picker.act('each')
        self.assertEqual(page.widgets['ranges'].text(), '1, 2, 3, 4, 5, 6')


if __name__ == '__main__':
    unittest.main()
