"""Zoom das páginas (rdf/qt/zoom.py) no Cortar margens e no Tarjar dados, e o tamanho das miniaturas das páginas.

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

import _source  # noqa: F401  (coloca a raiz do projeto no sys.path)

HAS_QT = importlib.util.find_spec('PySide6') is not None

if HAS_QT:
    import fitz
    from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
    from PySide6.QtGui import QMouseEvent, QWheelEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from rdf.core import settings
    from rdf.qt import motion, page_picker, zoom
    from rdf.qt.__main__ import create_app
    from rdf.qt.window import MainWindow


def drag(widget, start, end):
    def event(kind, point, buttons):
        return QMouseEvent(
            kind, QPointF(point), QPointF(widget.mapToGlobal(point)), Qt.LeftButton, buttons, Qt.NoModifier
        )

    widget.mousePressEvent(event(QEvent.MouseButtonPress, start, Qt.LeftButton))
    widget.mouseMoveEvent(event(QEvent.MouseMove, end, Qt.LeftButton))
    widget.mouseReleaseEvent(event(QEvent.MouseButtonRelease, end, Qt.NoButton))


def wheel(widget, position, clicks, modifiers=Qt.ControlModifier):
    """Roda do mouse sobre widget: o evento passa pelos filtros e sobe para os pais, como um de verdade."""
    position = QPointF(position)
    event = QWheelEvent(
        position,
        QPointF(widget.mapToGlobal(position.toPoint())),
        QPoint(0, 0),
        QPoint(0, 120 * clicks),
        Qt.NoButton,
        modifiers,
        Qt.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(widget, event)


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
        self.window.resize(1300, 860)
        self.window.show()
        self.addCleanup(self.close_window)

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

    def make_pdf(self, name='folha.pdf', pages=1):
        path = self.tmp / name
        with fitz.open() as document:
            for number in range(pages):
                document.new_page(width=595, height=842).insert_text((60, 80), f'Folha {number + 1}')
            document.save(path)
        return path


class CropZoomTests(WindowCase):
    def open_crop(self):
        page = self.window.open_tool('crop')
        page.add_paths([str(self.make_pdf())])
        self.wait_until(lambda: page.crop.canvas.image is not None)
        self.app.processEvents()
        return page, page.crop

    def test_the_whole_page_shows_until_you_zoom_in(self):
        _page, picker = self.open_crop()
        view = picker.view
        self.assertEqual(view.zoom, zoom.MIN_ZOOM)
        self.assertEqual(picker.canvas.size(), view.maximumViewportSize())  # cabe inteira, sem rolagem
        self.assertEqual(view.verticalScrollBar().maximum(), 0)
        self.assertEqual(picker.zoom_controls.label.text(), '100%')
        self.assertFalse(picker.zoom_controls.out_button.isEnabled())
        self.assertFalse(picker.zoom_controls.fit_button.isEnabled())

    def test_zooming_in_makes_the_page_bigger_and_scrollable(self):
        _page, picker = self.open_crop()
        before = picker.canvas.page_rect().width()
        picker.zoom_controls.in_button.click()
        picker.zoom_controls.in_button.click()
        self.app.processEvents()
        self.assertAlmostEqual(picker.view.zoom, zoom.STEP**2)
        self.assertGreater(picker.canvas.page_rect().width(), before * 1.4)
        self.assertGreater(picker.view.verticalScrollBar().maximum(), 0)
        self.assertEqual(picker.zoom_controls.label.text(), f'{zoom.STEP**2:.0%}')
        self.assertTrue(picker.zoom_controls.fit_button.isEnabled())
        picker.zoom_controls.fit_button.click()
        self.assertEqual(picker.view.zoom, zoom.MIN_ZOOM)
        self.assertEqual(picker.canvas.size(), picker.view.maximumViewportSize())

    def test_zoom_stops_at_the_limits(self):
        _page, picker = self.open_crop()
        picker.view.set_zoom(100)
        self.assertEqual(picker.view.zoom, zoom.MAX_ZOOM)
        self.assertFalse(picker.zoom_controls.in_button.isEnabled())
        picker.view.set_zoom(0.1)
        self.assertEqual(picker.view.zoom, zoom.MIN_ZOOM)

    def test_ctrl_wheel_zooms_around_the_pointer(self):
        """O ponto da página sob o mouse fica parado: dá para ampliar direto o canto que se quer acertar."""
        _page, picker = self.open_crop()
        canvas, view = picker.canvas, picker.view
        page = canvas.page_rect()
        point = QPointF(page.left() + page.width() * 0.8, page.top() + page.height() * 0.2)
        fraction = ((point.x() - page.left()) / page.width(), (point.y() - page.top()) / page.height())
        on_screen = canvas.mapToParent(point.toPoint())
        wheel(canvas, point, 3)
        self.app.processEvents()
        self.assertGreater(view.zoom, 1.4)
        page = canvas.page_rect()
        after = QPointF(page.left() + fraction[0] * page.width(), page.top() + fraction[1] * page.height())
        moved = canvas.mapToParent(after.toPoint()) - on_screen
        self.assertLessEqual(abs(moved.x()), 3)
        self.assertLessEqual(abs(moved.y()), 3)

    def test_the_wheel_alone_scrolls_instead_of_zooming(self):
        _page, picker = self.open_crop()
        picker.view.set_zoom(3)
        bar = picker.view.verticalScrollBar()
        bar.setValue(0)
        wheel(picker.canvas, QPointF(50, 50), -2, Qt.NoModifier)
        self.app.processEvents()
        self.assertEqual(picker.view.zoom, 3)
        self.assertGreater(bar.value(), 0)

    def test_the_middle_button_drags_the_page_around(self):
        _page, picker = self.open_crop()
        picker.view.set_zoom(3)
        bar = picker.view.horizontalScrollBar()
        bar.setValue(bar.maximum() // 2)
        start = bar.value()
        canvas = picker.canvas
        point = QPointF(canvas.width() / 2, canvas.height() / 2)

        def send(kind, position, button, buttons):
            global_position = QPointF(canvas.mapToGlobal(position.toPoint()))
            self.app.sendEvent(canvas, QMouseEvent(kind, position, global_position, button, buttons, Qt.NoModifier))

        send(QEvent.MouseButtonPress, point, Qt.MiddleButton, Qt.MiddleButton)
        send(QEvent.MouseMove, point + QPointF(-60, 0), Qt.NoButton, Qt.MiddleButton)
        send(QEvent.MouseButtonRelease, point + QPointF(-60, 0), Qt.MiddleButton, Qt.NoButton)
        self.assertEqual(bar.value(), start + 60)
        self.assertEqual(picker.view.zoom, 3)  # arrastar não muda o zoom

    def test_zooming_never_changes_the_measures_and_makes_the_drag_finer(self):
        page, picker = self.open_crop()
        canvas = picker.canvas
        self.assertEqual(canvas.rounded(), (10, 10, 10, 10))
        whole_page_scale = canvas.scale()  # pixels por milímetro com a página inteira à vista
        picker.view.set_zoom(4)
        self.app.processEvents()
        self.assertEqual(canvas.rounded(), (10, 10, 10, 10))
        keep = canvas.keep_rect()
        start = QPointF(keep.center().x(), keep.top()).toPoint()
        drag(canvas, start, start + QPoint(0, 40))  # 40 pixels com a página quatro vezes maior
        top = page.widgets['top'].value()
        self.assertGreater(top, 10)
        self.assertLess(top - 10, 40 / whole_page_scale / 2)  # o mesmo arraste vale bem menos milímetros

    def test_a_big_zoom_redraws_the_page_sharper(self):
        _page, picker = self.open_crop()
        first = picker.canvas.image.width()
        picker.view.set_zoom(zoom.MAX_ZOOM)
        self.app.processEvents()
        if picker.wanted_width() <= first * 1.05:
            self.skipTest('tela pequena demais para precisar de mais detalhe')
        self.wait_until(lambda: picker.canvas.image.width() > first)
        self.assertLessEqual(picker.canvas.image.width(), picker.render_width)

    def test_the_keyboard_shortcuts_zoom_and_fit(self):
        _page, picker = self.open_crop()
        # Quando um atalho consome a tecla, o QTest deixa o Ctrl marcado como pressionado no app, e o teste seguinte
        # receberia cliques "com Ctrl" (que desmarcam a seleção). Soltá-lo no fim deixa o estado limpo.
        self.addCleanup(QTest.keyRelease, picker.canvas, Qt.Key_Control)
        picker.canvas.setFocus()
        QTest.keyClick(picker.canvas, Qt.Key_Equal, Qt.ControlModifier)
        self.assertAlmostEqual(picker.view.zoom, zoom.STEP)
        QTest.keyClick(picker.canvas, Qt.Key_0, Qt.ControlModifier)
        self.assertEqual(picker.view.zoom, zoom.MIN_ZOOM)
        QTest.keyRelease(picker.canvas, Qt.Key_Control)
        self.assertEqual(QApplication.keyboardModifiers(), Qt.NoModifier)

    def test_another_file_starts_with_the_whole_page(self):
        page, picker = self.open_crop()
        picker.view.set_zoom(3)
        page.add_paths([str(self.make_pdf('outra.pdf'))])
        self.wait_until(lambda: page.crop.canvas.image is not None)
        page.tree.setCurrentItem(page.tree.topLevelItem(1))
        self.app.processEvents()
        self.assertEqual(picker.view.zoom, zoom.MIN_ZOOM)


class AreaZoomTests(WindowCase):
    def open_redact(self, pages=2):
        page = self.window.open_tool('redact')
        page.add_paths([str(self.make_pdf(pages=pages))])
        self.wait_until(lambda: page.areas.canvas.image is not None)
        self.app.processEvents()
        return page, page.areas

    def draw(self, canvas, fx0, fy0, fx1, fy1):
        rect = canvas.page_rect()

        def point(fx, fy):
            return QPoint(int(rect.left() + fx * rect.width()), int(rect.top() + fy * rect.height()))

        drag(canvas, point(fx0, fy0), point(fx1, fy1))

    def test_an_area_drawn_zoomed_in_is_saved_in_page_fractions(self):
        page, picker = self.open_redact()
        picker.view.set_zoom(3)
        self.app.processEvents()
        self.draw(picker.canvas, 0.1, 0.1, 0.3, 0.15)
        _page, x0, y0, x1, y1 = picker.areas()[0]
        self.assertAlmostEqual(x0, 0.1, delta=0.01)
        self.assertAlmostEqual(y1, 0.15, delta=0.01)
        picker.view.fit()  # o zoom não mexe na área: ela continua no mesmo lugar da página
        self.assertEqual(picker.areas()[0], (0, x0, y0, x1, y1))
        self.assertEqual(page.extra_values({})['areas'], picker.areas())

    def test_changing_the_page_keeps_the_zoom(self):
        """Formulários iguais: o campo a tarjar fica no mesmo lugar em todas as páginas, com o mesmo zoom."""
        _page, picker = self.open_redact(pages=3)
        picker.view.set_zoom(2.5)
        picker.next_button.click()
        self.wait_until(lambda: picker.canvas.image is not None and picker.canvas.page == 1)
        self.assertEqual(picker.view.zoom, 2.5)
        self.assertEqual(picker.page_label.text(), 'Página 2 de 3')

    def test_a_sharper_redraw_keeps_the_chosen_area(self):
        _page, picker = self.open_redact()
        self.draw(picker.canvas, 0.2, 0.2, 0.4, 0.3)
        self.assertEqual(picker.canvas.selected, 0)
        picker.render_width = 1  # finge que a imagem na tela é pequena: o zoom pede outra, maior
        picker.view.set_zoom(2)
        self.assertGreater(picker.render_width, 1)
        self.wait_until(lambda: picker.canvas.image.width() == picker.render_width)
        self.assertEqual(picker.canvas.selected, 0)  # a área escolhida continua escolhida
        self.assertEqual(len(picker.areas()), 1)

    def test_one_page_hides_the_page_arrows(self):
        page, picker = self.open_redact(pages=1)
        self.assertTrue(picker.pages.isHidden())
        page.clear_files()
        page.add_paths([str(self.make_pdf('duas.pdf', pages=2))])
        self.wait_until(lambda: picker.canvas.image is not None)
        self.assertFalse(picker.pages.isHidden())


class ThumbnailSizeTests(WindowCase):
    def open_remove(self, pages=6):
        page = self.window.open_tool('remove')
        page.add_paths([str(self.make_pdf(pages=pages))])
        picker = page.picker
        self.wait_until(lambda: len(picker.images) == pages)
        return page, picker

    def test_the_bigger_button_grows_the_thumbnails_and_remembers_it(self):
        _page, picker = self.open_remove()
        self.assertEqual(picker.grid.iconSize(), page_picker.THUMB_SIZES[0])
        self.assertFalse(picker.smaller_button.isEnabled())
        picker.bigger_button.click()
        picker.bigger_button.click()
        self.assertEqual(picker.level, 2)
        self.assertEqual(picker.grid.iconSize(), page_picker.THUMB_SIZES[2])
        icon_size = picker.grid.item(0).icon().availableSizes()[0]
        self.assertEqual(icon_size, page_picker.THUMB_SIZES[2])  # as miniaturas foram redesenhadas no tamanho novo
        self.assertEqual(settings.current().get('thumb_size'), 2)
        fresh = page_picker.PagePicker('select')
        self.addCleanup(fresh.deleteLater)
        self.assertEqual(fresh.level, 2)  # o próximo uso já abre no tamanho escolhido
        self.assertEqual(fresh.grid.iconSize(), page_picker.THUMB_SIZES[2])

    def test_ctrl_wheel_over_the_thumbnails_changes_their_size(self):
        _page, picker = self.open_remove()
        viewport = picker.grid.viewport()
        wheel(viewport, QPointF(40, 40), 1)
        self.assertEqual(picker.level, 1)
        wheel(viewport, QPointF(40, 40), -1)
        self.assertEqual(picker.level, 0)
        wheel(viewport, QPointF(40, 40), -1)
        self.assertEqual(picker.level, 0)  # já era o menor

    def test_marks_and_selection_survive_a_size_change(self):
        page, picker = self.open_remove()
        picker.grid.item(1).setSelected(True)
        picker.set_level(3)
        self.assertEqual(picker.selected_pages(), [1])
        self.assertEqual(page.widgets['pages'].text(), '2')

    def test_bigger_thumbnails_are_drawn_with_more_detail(self):
        _page, picker = self.open_remove()
        picker.set_level(3)
        wanted = picker._render_size()
        self.assertGreaterEqual(picker.rendered.width(), wanted.width())
        # A página cabe no tamanho pedido sem distorcer: encosta na largura ou na altura.
        self.wait_until(
            lambda: all(
                image.width() >= wanted.width() - 2 or image.height() >= wanted.height() - 2
                for image in picker.images.values()
            )
        )

    def test_a_huge_document_only_offers_the_small_sizes(self):
        _page, picker = self.open_remove()
        picker.set_level(3)
        with mock.patch.object(page_picker, 'BIG_DOCUMENT', 3):
            picker.load(picker.path, 6)
            self.assertEqual(picker.level, 1)
            self.assertFalse(picker.bigger_button.isEnabled())
            picker.set_level(3)
            self.assertEqual(picker.level, 1)

    def test_the_saved_size_is_checked(self):
        prefs = settings.Settings(data={'thumb_size': 7})
        self.assertEqual(prefs.get('thumb_size'), 0)
        prefs = settings.Settings(data={'thumb_size': True})
        self.assertEqual(prefs.get('thumb_size'), 0)  # True não é um tamanho
        self.assertEqual(settings.Settings(data={'thumb_size': 3}).get('thumb_size'), 3)


if __name__ == '__main__':
    unittest.main()
