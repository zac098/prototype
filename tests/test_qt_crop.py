"""Cortar margens com o mouse (rdf/qt/crop_picker.py): o retângulo sobre a página e os campos em milímetros."""

import importlib.util
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import _source  # noqa: F401  (coloca a raiz do projeto no sys.path)

HAS_QT = importlib.util.find_spec('PySide6') is not None

if HAS_QT:
    import fitz
    from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
    from PySide6.QtGui import QImage, QMouseEvent

    from rdf.core import settings
    from rdf.qt import motion
    from rdf.qt.__main__ import create_app
    from rdf.qt.crop_picker import CropCanvas, first_page_size_mm
    from rdf.qt.window import MainWindow

A4_MM = (210.0, 297.0)


def drag(widget, start, end):
    def event(kind, point, buttons):
        return QMouseEvent(
            kind, QPointF(point), QPointF(widget.mapToGlobal(point)), Qt.LeftButton, buttons, Qt.NoModifier
        )

    widget.mousePressEvent(event(QEvent.MouseButtonPress, start, Qt.LeftButton))
    widget.mouseMoveEvent(event(QEvent.MouseMove, end, Qt.LeftButton))
    widget.mouseReleaseEvent(event(QEvent.MouseButtonRelease, end, Qt.NoButton))


@unittest.skipUnless(HAS_QT, 'PySide6 não instalado')
class CanvasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app([])

    def setUp(self):
        self.canvas = CropCanvas()
        self.addCleanup(self.canvas.deleteLater)
        self.canvas.resize(500, 700)
        image = QImage(420, 594, QImage.Format_RGB32)
        image.fill(Qt.white)
        self.canvas.set_page(image, *A4_MM)
        self.canvas.set_margins(10, 10, 10, 10)
        self.seen = []
        self.canvas.changed.connect(lambda *values: self.seen.append(values))

    def test_dragging_a_corner_moves_two_edges(self):
        keep = self.canvas.keep_rect()
        start = keep.topLeft().toPoint()
        drag(self.canvas, start, start + QPoint(40, 60))
        top, bottom, left, right = self.seen[-1]
        self.assertGreater(top, 10)
        self.assertGreater(left, 10)
        self.assertEqual((bottom, right), (10, 10))  # os outros lados não mexem

    def test_dragging_an_edge_moves_only_that_edge(self):
        keep = self.canvas.keep_rect()
        start = QPointF(keep.right(), keep.center().y()).toPoint()
        drag(self.canvas, start, start - QPoint(50, 0))
        top, bottom, left, right = self.seen[-1]
        self.assertGreater(right, 10)
        self.assertEqual((top, bottom, left), (10, 10, 10))

    def test_dragging_the_middle_moves_the_whole_box(self):
        keep = self.canvas.keep_rect()
        start = keep.center().toPoint()
        drag(self.canvas, start, start + QPoint(30, 0))
        top, bottom, left, right = self.seen[-1]
        self.assertGreater(left, 10)
        self.assertLess(right, 10)
        self.assertEqual(left + right, 20)  # o tamanho do que fica não muda
        self.assertEqual((top, bottom), (10, 10))

    def test_the_box_never_leaves_less_than_a_sliver_of_page(self):
        keep = self.canvas.keep_rect()
        start = keep.topLeft().toPoint()
        drag(self.canvas, start, start + QPoint(2000, 3000))  # arrastou para além do outro canto
        top, bottom, left, right = self.seen[-1]
        self.assertLess(left + right, A4_MM[0])
        self.assertLess(top + bottom, A4_MM[1])
        self.assertGreaterEqual(min(top, bottom, left, right), 0)

    def test_typed_values_move_the_box_without_echo(self):
        self.canvas.set_margins(30, 0, 0, 50)
        self.assertEqual(self.canvas.rounded(), (30, 0, 0, 50))
        self.assertEqual(self.seen, [])  # quem digitou já sabe: nada volta para os campos

    def test_without_a_page_there_is_nothing_to_grab(self):
        empty = CropCanvas()
        self.addCleanup(empty.deleteLater)
        self.assertEqual(empty.handles_at(QPointF(10, 10)), ())


@unittest.skipUnless(HAS_QT, 'PySide6 não instalado')
class WindowCase(unittest.TestCase):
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
        self.window.resize(1400, 900)
        self.window.show()
        self.addCleanup(self.close_window)
        self.pdf = self.tmp / 'folha.pdf'
        with fitz.open() as document:
            document.new_page(width=595, height=842).insert_text((60, 80), 'Folha')
            document.save(self.pdf)

    def close_window(self):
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


class CropToolTests(WindowCase):
    def test_the_page_shows_big_and_the_box_follows_the_fields(self):
        page = self.window.open_tool('crop')
        page.add_paths([str(self.pdf)])
        canvas = page.crop.canvas
        self.wait_until(lambda: canvas.image is not None)
        self.assertTrue(page.preview_side.isHidden())  # a prévia pequena dá lugar à página grande
        self.assertEqual(canvas.rounded(), (10, 10, 10, 10))  # os valores padrão dos campos
        page.widgets['top'].setValue(40)
        self.assertEqual(canvas.rounded()[0], 40)

    def test_dragging_fills_the_fields_and_the_tool_cuts_that(self):
        page = self.window.open_tool('crop')
        page.add_paths([str(self.pdf)])
        canvas = page.crop.canvas
        self.wait_until(lambda: canvas.image is not None)
        keep = canvas.keep_rect()
        start = keep.topLeft().toPoint()
        drag(canvas, start, start + QPoint(50, 50))
        values = [page.widgets[key].value() for key in ('top', 'bottom', 'left', 'right')]
        self.assertEqual(tuple(values), canvas.rounded())
        self.assertGreater(values[0], 10)
        target = self.tmp / 'cortado.pdf'
        with mock.patch('rdf.qt.tool_page.QFileDialog.getSaveFileName', return_value=(str(target), '')):
            page.run()
        self.wait_until(lambda: not page.running)
        width_mm, height_mm = first_page_size_mm(target)
        self.assertAlmostEqual(width_mm, 210 - values[2] - values[3], delta=1.5)
        self.assertAlmostEqual(height_mm, 297 - values[0] - values[1], delta=1.5)

    def test_the_preview_does_not_come_back_after_narrowing_the_window(self):
        """Antes, estreitar e alargar a janela trazia de volta a prévia pequena nas telas de miniaturas."""
        for tool_id in ('crop', 'remove'):
            page = self.window.open_tool(tool_id)
            self.window.resize(800, 700)
            self.app.processEvents()
            self.window.resize(1400, 900)
            self.app.processEvents()
            self.assertTrue(page.preview_side.isHidden(), tool_id)
            self.window.show_home()


if __name__ == '__main__':
    unittest.main()


@unittest.skipUnless(HAS_QT, 'PySide6 não instalado')
class AreaToolTests(WindowCase):
    """Tarjar dados: áreas desenhadas com o mouse sobre a página."""

    def open_redact(self):
        page = self.window.open_tool('redact')
        page.add_paths([str(self.pdf)])
        canvas = page.areas.canvas
        self.wait_until(lambda: canvas.image is not None)
        return page, canvas

    def draw(self, canvas, fx0, fy0, fx1, fy1):
        page_rect = canvas.page_rect()

        def point(fx, fy):
            return QPoint(
                int(page_rect.left() + fx * page_rect.width()), int(page_rect.top() + fy * page_rect.height())
            )

        drag(canvas, point(fx0, fy0), point(fx1, fy1))

    def test_dragging_on_the_page_draws_an_area_and_the_x_removes_it(self):
        page, canvas = self.open_redact()
        self.assertTrue(page.preview_side.isHidden())
        self.draw(canvas, 0.1, 0.1, 0.5, 0.2)
        areas = page.areas.areas()
        self.assertEqual(len(areas), 1)
        index, x0, y0, x1, y1 = areas[0]
        self.assertEqual(index, 0)
        self.assertAlmostEqual(x0, 0.1, delta=0.02)
        self.assertAlmostEqual(y1, 0.2, delta=0.02)
        self.assertEqual(page.extra_values({})['areas'], areas)  # vão para a operação
        close = canvas.close_rect(canvas.to_screen(list(areas[0]))).center().toPoint()
        drag(canvas, close, close)  # clique no X
        self.assertEqual(page.areas.areas(), [])

    def test_a_click_without_dragging_draws_nothing(self):
        page, canvas = self.open_redact()
        self.draw(canvas, 0.3, 0.3, 0.3, 0.3)
        self.assertEqual(page.areas.areas(), [])

    def test_dragging_an_area_moves_it(self):
        page, canvas = self.open_redact()
        self.draw(canvas, 0.1, 0.1, 0.3, 0.2)
        before = page.areas.areas()[0]
        self.draw(canvas, 0.2, 0.15, 0.4, 0.35)  # arrasta pelo meio da área
        after = page.areas.areas()
        self.assertEqual(len(after), 1)
        self.assertGreater(after[0][1], before[1])
        self.assertAlmostEqual(after[0][3] - after[0][1], before[3] - before[1], delta=0.01)  # mesmo tamanho

    def test_the_tool_blacks_out_what_was_drawn(self):
        page, canvas = self.open_redact()
        self.draw(canvas, 0.05, 0.05, 0.6, 0.15)  # sobre o texto "Folha"
        page.widgets['cpf'].setChecked(False)
        target = self.tmp / 'tarjado.pdf'
        with mock.patch('rdf.qt.tool_page.QFileDialog.getSaveFileName', return_value=(str(target), '')):
            page.run()
        self.wait_until(lambda: not page.running)
        self.assertEqual(page.message.property('tone'), 'ok', page.message.text())
        with fitz.open(target) as document:
            self.assertNotIn('Folha', document[0].get_text())
