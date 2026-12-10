"""Telas que se ajustam ao tamanho da janela (rdf/qt/layouts.py e as telas que o usam): nada cortado, nada por cima
de nada, da janela mínima (780 x 520) à grande.

Roda sem janela de verdade (plataforma "offscreen") e é ignorado se o PySide6 não estiver instalado. As contas usam
o tamanho que cada botão pede (sizeHint), então valem com a fonte de qualquer sistema. Os testes de "cabe na janela"
aumentam a janela na proporção da fonte da máquina (veja font_scale); os de limites (janela estreita, janela baixa)
usam o tamanho exato.
"""

import importlib.util
import itertools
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
    from PySide6.QtCore import QEvent, QRect, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QAbstractScrollArea, QLabel, QPushButton, QWidget

    from rdf.core import settings
    from rdf.qt import motion
    from rdf.qt.__main__ import create_app
    from rdf.qt.layouts import FlowLayout, ResponsiveRow, flow_widget
    from rdf.qt.window import MainWindow

MINIMUM = (780, 520)
PROBE_TEXT = 'Arraste aqui as folhas de ponto'
PROBE_SIZE = (204, 16)  # tamanho desse texto numa tela comum (fonte DejaVu, a mais larga das medidas com o tema)


def font_scale():
    """Quanto o texto desta máquina é maior que o de uma tela comum, em relação à janela. No CI do Windows a plataforma
    "offscreen" desenha o texto do tema cerca de 1,5 vez maior que num Windows de verdade (onde a escala da tela
    aumenta texto e janela juntos): lá, "cabe na janela mínima" se confere numa janela aumentada na mesma proporção.

    A medida é de um texto com o tema aplicado: a fonte padrão do app sai do tamanho normal lá, e não mostra isso."""
    probe = QLabel(PROBE_TEXT)
    probe.ensurePolished()
    size = probe.sizeHint()
    probe.deleteLater()
    return max(1.0, size.width() / PROBE_SIZE[0], size.height() / PROBE_SIZE[1])


def scaled(width, height):
    scale = font_scale()
    return round(width * scale), round(height * scale)


def visible_parts(container, kinds):
    """Os widgets visíveis de container desses tipos, sem entrar nas áreas com rolagem (o que está dentro delas
    pode passar da borda de propósito)."""
    found = []

    def walk(widget):
        for child in widget.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
            if not child.isVisibleTo(container):
                continue
            if isinstance(child, kinds) and not (isinstance(child, QLabel) and not child.text()):
                found.append(child)
            if not isinstance(child, QAbstractScrollArea):
                walk(child)

    walk(container)
    return found


def name(widget):
    """O texto do widget, para a mensagem de erro (o ícone não tem texto: vale o nome da classe)."""
    return f'"{widget.text()}"' if hasattr(widget, 'text') else type(widget).__name__


def rect_in(widget, container):
    return QRect(widget.mapTo(container, widget.rect().topLeft()), widget.size())


@unittest.skipUnless(HAS_QT, 'PySide6 não instalado')
class FlowLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app([])

    def buttons(self, count=5):
        return [QPushButton(f'Botão número {number}') for number in range(count)]

    def test_it_prefers_one_line_and_wraps_when_narrow(self):
        holder = flow_widget(self.buttons(), spacing=6)
        self.addCleanup(holder.deleteLater)
        layout = holder.layout()
        self.assertIsInstance(layout, FlowLayout)
        hint = layout.sizeHint()
        self.assertEqual(len(layout.lines(hint.width())), 1)
        narrow = hint.width() // 2
        self.assertGreater(len(layout.lines(narrow)), 1)
        self.assertGreater(layout.heightForWidth(narrow), layout.heightForWidth(hint.width()))
        self.assertLessEqual(layout.minimumSize().width(), max(b.sizeHint().width() for b in self.buttons()) + 1)

    def test_wrapped_buttons_never_overlap_and_stay_inside(self):
        buttons = self.buttons()
        holder = flow_widget(buttons, spacing=6)
        self.addCleanup(holder.deleteLater)
        width = holder.sizeHint().width() // 2
        holder.resize(width, holder.layout().heightForWidth(width))
        holder.show()
        self.app.processEvents()
        for first, second in itertools.combinations(buttons, 2):
            self.assertFalse(first.geometry().intersects(second.geometry()), (first.text(), second.text()))
        for button in buttons:
            self.assertTrue(holder.rect().contains(button.geometry()), button.text())
            self.assertGreaterEqual(button.width(), button.sizeHint().width())

    def test_centered_lines_sit_in_the_middle(self):
        buttons = self.buttons(2)
        holder = QWidget()
        self.addCleanup(holder.deleteLater)
        layout = FlowLayout(holder, 6, Qt.AlignHCenter)
        for button in buttons:
            layout.addWidget(button)
        width = layout.sizeHint().width() + 100
        holder.resize(width, layout.heightForWidth(width))
        holder.show()
        self.app.processEvents()
        left = buttons[0].geometry().left()
        right = width - buttons[-1].geometry().right() - 1
        self.assertLessEqual(abs(left - right), 2)

    def test_hidden_items_take_no_room(self):
        buttons = self.buttons(3)
        holder = flow_widget(buttons)
        self.addCleanup(holder.deleteLater)
        full = holder.layout().sizeHint().width()
        buttons[1].hide()
        self.assertLess(holder.layout().sizeHint().width(), full)

    def test_a_responsive_row_stacks_only_when_the_text_would_be_squeezed(self):
        hint = QLabel('Uma dica longa que precisa de espaço para ser lida sem virar uma coluna de palavras.')
        hint.setWordWrap(True)
        controls = flow_widget(self.buttons(2))
        row = ResponsiveRow(hint, controls, lead_min=240)
        self.addCleanup(row.deleteLater)
        row.show()
        row.resize(row.needed_width() + 40, 80)
        self.app.processEvents()
        self.assertFalse(row.stacked)
        row.resize(row.needed_width() - 40, 120)
        self.app.processEvents()
        self.assertTrue(row.stacked)
        self.assertGreaterEqual(hint.width(), row.width() - 2)  # a dica ganha a largura toda

    def test_a_responsive_row_knows_its_height_with_the_hint_before_showing_it(self):
        """A conta que decide se uma dica escondida volta (nas miniaturas) nunca pode dar menos que a altura de
        verdade: senão a dica voltaria, não caberia, sairia de novo..."""
        hint = QLabel('Uma dica longa que precisa de espaço para ser lida sem virar uma coluna de palavras.')
        hint.setWordWrap(True)
        row = ResponsiveRow(hint, flow_widget(self.buttons(3)), lead_min=240)
        self.addCleanup(row.deleteLater)
        row.show()
        for width in (row.needed_width() + 60, row.needed_width() - 60, 220):
            row.resize(width, 400)
            self.app.processEvents()
            real = row.heightForWidth(width)
            estimate = row.height_with_lead(width)
            self.assertGreaterEqual(estimate, real, width)
            self.assertLessEqual(estimate - real, 4, width)  # e quase exata: não esconde a dica à toa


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
        self.window.setMinimumSize(*MINIMUM)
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

    def resize(self, width, height):
        self.window.resize(width, height)
        for _ in range(3):  # a barra e a dica decidem onde ficam depois que os cartões mudam de tamanho
            self.app.processEvents()

    def assert_nothing_overlaps(self, container, where=''):
        buttons = visible_parts(container, (QPushButton,))
        for first, second in itertools.combinations(buttons, 2):
            a, b = rect_in(first, container), rect_in(second, container)
            self.assertFalse(a.intersects(b), f'{where}: "{first.text()}" por cima de "{second.text()}"')
        for button in buttons:
            if button.text():
                self.assertGreaterEqual(
                    button.width(), button.sizeHint().width(), f'{where}: "{button.text()}" cortado'
                )

    def assert_inside(self, widget, container, where=''):
        area = container.rect().adjusted(-1, -1, 1, 1)
        self.assertTrue(area.contains(rect_in(widget, container)), f'{where}: {widget.objectName() or widget} cortado')


class ToolScreenTests(WindowCase):
    def test_the_merge_buttons_never_pile_up_in_the_smallest_window(self):
        """Regressão: na janela mínima, os seis botões do Unir PDF (e do Imagem para PDF) ficavam uns por cima dos
        outros ("Adici", "Rem"). Agora eles quebram de linha."""
        from PIL import Image

        photo = self.tmp / 'foto.png'
        Image.new('RGB', (300, 400), (40, 160, 200)).save(photo)
        for tool_id, files in (('merge', [self.make_pdf('a.pdf'), self.make_pdf('b.pdf')]), ('images-to-pdf', [photo])):
            page = self.window.open_tool(tool_id)
            page.add_paths([str(path) for path in files])
            self.resize(*MINIMUM)
            self.assert_nothing_overlaps(page.files_card, tool_id)
            for button in visible_parts(page.bar_buttons, (QPushButton,)):
                self.assert_inside(button, page.files_card, tool_id)
            self.resize(1300, 860)
            self.window.show_home()

    def test_the_hints_beside_the_buttons_go_on_top_when_squeezed(self):
        """Regressão: na Tarja e no Organizar, a dica ao lado dos botões virava uma coluna de uma palavra por linha,
        cortada embaixo, e "Limpar áreas" aparecia como "impar área"."""
        cases = (
            ('redact', lambda page: (page.areas.top, page.areas.hint)),
            ('organize', lambda page: (page.picker.head, page.picker.caption)),
        )
        for tool_id, parts in cases:
            page = self.window.open_tool(tool_id)
            page.add_paths([str(self.make_pdf(pages=3))])
            for size in (scaled(*MINIMUM), scaled(1100, 700), scaled(1500, 940)):
                self.resize(*size)
                row, hint = parts(page)
                where = f'{tool_id} {size}'
                self.assert_nothing_overlaps(page.files_card, where)
                if hint.isHidden():  # sem altura para ela e uma fileira de miniaturas, a dica sai de cima delas
                    self.assertEqual(page.picker.grid.toolTip(), hint.text(), where)  # e continua no mouse
                    continue
                self.assertGreaterEqual(hint.width(), min(240, row.width()) - 2, where)
                self.assertGreaterEqual(hint.height(), hint.heightForWidth(hint.width()) - 1, where)  # inteira
            self.resize(1300, 860)
            self.window.show_home()

    def test_a_whole_row_of_pages_fits_the_smallest_window(self):
        """Regressão: na janela mínima, a grade das miniaturas ficava com 115 px, menos que uma miniatura (164 px):
        nenhuma página aparecia inteira. Agora a lista perde os títulos das colunas, a dica sai para a dica do mouse e,
        nas ferramentas de um arquivo só, a barra fica com dois botões."""
        for tool_id in ('remove', 'extract', 'organize', 'rotate', 'split'):
            page = self.window.open_tool(tool_id)
            page.add_paths([str(self.make_pdf(pages=3))])
            grid, caption = page.picker.grid, page.picker.caption
            for size in (scaled(*MINIMUM), scaled(1000, 600)):
                self.resize(*size)
                where = f'{tool_id} {size}'
                self.assertGreaterEqual(grid.viewport().height(), grid.gridSize().height(), where)
                self.assert_nothing_overlaps(page.files_card, where)
            self.assertFalse(caption.isHidden(), tool_id)  # janela baixa, mas com altura: a dica fica
            self.resize(*scaled(*MINIMUM))
            self.resize(1300, 860)
            self.assertFalse(page.tree.isHeaderHidden(), tool_id)  # com altura, tudo volta
            self.assertFalse(caption.isHidden(), tool_id)
            self.assertEqual(grid.toolTip(), '', tool_id)
            self.window.show_home()

    def test_a_single_file_tool_has_one_button_to_take_the_file_out(self):
        """Com um arquivo só, "Remover" e "Limpar tudo" faziam a mesma coisa."""
        page = self.window.open_tool('remove')
        page.add_paths([str(self.make_pdf(pages=2))])
        shown = [button.text() for button in visible_parts(page.bar_buttons, (QPushButton,))]
        self.assertEqual(shown, ['Trocar arquivo', 'Remover'])
        page.tree.clearSelection()  # funciona mesmo sem o arquivo selecionado na lista
        page.clear_button.click()
        self.assertEqual(page.files, [])
        merge = self.window.open_tool('merge')
        merge.add_paths([str(self.make_pdf('a.pdf')), str(self.make_pdf('b.pdf'))])
        self.assertFalse(merge.remove_button.isHidden())  # com vários, tirar um e tirar todos continuam separados

    def test_the_page_to_crop_or_redact_is_never_cut_off_in_a_low_window(self):
        """Regressão: a área da página pedia 320 px de altura; numa janela baixa ela passava da borda do cartão e a
        parte de baixo da página (com as alças do corte) sumia."""
        for tool_id in ('crop', 'redact'):
            page = self.window.open_tool(tool_id)
            page.add_paths([str(self.make_pdf('a.pdf')), str(self.make_pdf('b.pdf'))])
            picker = page.crop or page.areas
            self.wait_until(lambda picker=picker: picker.canvas.image is not None)
            for size in (scaled(800, 600), scaled(1100, 700)):
                self.resize(*size)
                where = f'{tool_id} {size}'
                self.assert_inside(picker.view, page.files_card, where)
                page_rect = picker.canvas.page_rect().toRect()
                self.assertTrue(picker.canvas.rect().contains(page_rect), where)  # a página inteira à vista
            self.resize(1300, 860)
            self.window.show_home()

    def test_a_low_window_hides_the_description_and_keeps_one_row_in_the_list(self):
        page = self.window.open_tool('crop')
        page.add_paths([str(self.make_pdf(f'{name}.pdf')) for name in 'abc'])
        self.resize(1100, 720)
        self.assertFalse(page.lead_label.isHidden())
        tall = page.tree.height()
        self.resize(1100, 560)
        self.assertTrue(page.short)
        self.assertTrue(page.lead_label.isHidden())
        self.assertIn(page.tool.description, page.title_label.toolTip())  # continua a um passar de mouse
        self.assertLess(page.tree.height(), tall)
        self.resize(1100, 720)
        self.assertFalse(page.lead_label.isHidden())

    def test_the_short_file_list_shows_whole_rows(self):
        """Regressão: com a altura fixa de 84 px, a segunda linha da lista aparecia cortada ao meio."""
        page = self.window.open_tool('crop')
        page.add_paths([str(self.make_pdf(f'{name}.pdf')) for name in 'abc'])
        self.resize(1300, 860)
        viewport = page.tree.viewport()
        second = page.tree.visualItemRect(page.tree.topLevelItem(1))
        third = page.tree.visualItemRect(page.tree.topLevelItem(2))
        self.assertLessEqual(second.bottom(), viewport.height())  # a segunda linha inteira
        self.assertGreaterEqual(third.top(), viewport.height() - 2)  # e a terceira nada (rola para ver)
        page.clear_files()
        page.add_paths([str(self.make_pdf('so.pdf'))])
        first = page.tree.visualItemRect(page.tree.topLevelItem(0))
        self.assertLess(viewport.height() - first.bottom(), first.height())  # um arquivo: uma linha, sem sobra

    def test_the_preview_grows_with_a_big_window(self):
        page = self.window.open_tool('compress')
        page.add_paths([str(self.make_pdf())])
        self.wait_until(lambda: not page.preview.pixmap().isNull())
        self.resize(1100, 700)
        medium = page.preview.size()
        self.assertGreaterEqual(medium.width(), 230)
        self.resize(1600, 980)
        big = page.preview.size()
        self.assertGreater(big.height(), medium.height())
        self.assertLessEqual(big.width(), page.files_card.width() * 0.4 + 1)  # a lista continua com espaço
        self.assertLessEqual(big.height(), page.tree.height())
        pixmap = page.preview.pixmap()
        self.assertTrue(pixmap.width() >= big.width() - 2 or pixmap.height() >= big.height() - 2)

    def test_delete_works_on_what_has_the_focus(self):
        """Regressão: o Delete da lista de arquivos valia na tela inteira. Na Tarja, apagar a área escolhida tirava o
        arquivo da lista; no Organizar, a página não saía (dois atalhos na mesma tecla, nenhum funcionava)."""
        page = self.window.open_tool('redact')
        page.add_paths([str(self.make_pdf('a.pdf')), str(self.make_pdf('b.pdf'))])
        canvas = page.areas.canvas
        self.wait_until(lambda: canvas.image is not None)
        canvas.areas.append([0, 0.1, 0.1, 0.3, 0.3])
        canvas.selected = 0
        canvas.setFocus()
        QTest.keyClick(canvas, Qt.Key_Delete)
        self.assertEqual(page.areas.areas(), [])
        self.assertEqual(len(page.files), 2)  # os arquivos continuam

        organize = self.window.open_tool('organize')
        organize.add_paths([str(self.make_pdf('c.pdf', pages=4))])
        grid = organize.picker.grid
        grid.setFocus()
        grid.item(1).setSelected(True)
        QTest.keyClick(grid, Qt.Key_Delete)
        self.assertEqual(organize.picker.order(), [0, 2, 3])
        self.assertEqual(len(organize.files), 1)

        compress = self.window.open_tool('compress')
        compress.add_paths([str(self.make_pdf('d.pdf')), str(self.make_pdf('e.pdf'))])
        compress.tree.setFocus()
        compress.tree.setCurrentItem(compress.tree.topLevelItem(0))
        QTest.keyClick(compress.tree, Qt.Key_Delete)
        self.assertEqual([Path(path).name for path in compress.files], ['e.pdf'])  # na lista, tira o arquivo


class RenamerScreenTests(WindowCase):
    def test_the_list_header_is_never_cut(self):
        """Regressão: numa janela média, o título "Arquivos do lote" e o botão "Próximo a revisar" apareciam cortados."""
        page = self.window.open_tool('renamer')
        for size in (scaled(*MINIMUM), scaled(1100, 700), scaled(1500, 940)):
            self.resize(*size)
            where = f'renamer {size}'
            title = page.list_head.lead
            self.assertGreaterEqual(title.width(), title.sizeHint().width(), where)
            self.assertGreaterEqual(page.next_btn.width(), page.next_btn.sizeHint().width(), where)
            card = page.list_head.parentWidget()
            self.assert_nothing_overlaps(card, where)
            self.assert_inside(page.list_head, card, where)

    def test_the_toolbar_buttons_are_never_cut(self):
        """Regressão: na janela mínima, com uma fonte mais larga que a Segoe UI, "Declaração" e "Exportar arquivos"
        apareciam cortados. Quando a barra não cabe, os botões perdem margem, não texto."""
        page = self.window.open_tool('renamer')
        page.add_candidates([str(self.make_pdf(f'{name}.pdf')) for name in 'ab'])
        for size in (scaled(*MINIMUM), scaled(900, 600), scaled(1100, 700), scaled(1500, 940)):
            self.resize(*size)
            where = f'renamer {size}'
            self.assert_nothing_overlaps(page.toolbar_card, where)
            for widget in page.toolbar_buttons:
                self.assert_inside(widget, page.toolbar_card, where)

    def test_the_narrow_window_shortens_the_next_button(self):
        page = self.window.open_tool('renamer')
        self.resize(1500, 940)
        self.assertTrue(page.next_btn.text().startswith('Próximo a revisar'))
        self.resize(*MINIMUM)
        self.assertEqual(page.next_btn.text(), 'Próximo')
        self.assertIn('F3', page.next_btn.toolTip())  # o nome inteiro e o atalho continuam na dica do botão

    def test_the_empty_batch_invite_fits_a_low_window(self):
        """Regressão: na janela mínima, e também entre 600 e 700 px de altura, o ícone, os textos e os botões da lista
        vazia ficavam uns por cima dos outros. Agora ela mostra só o que cabe na altura dela."""
        page = self.window.open_tool('renamer')
        zone = page.list_stack.currentWidget()
        for size in (MINIMUM, (780, 600), (780, 640), (1000, 600), (1100, 600), (1300, 620)):
            self.resize(*scaled(*size))
            where = f'renamer {size}'
            parts = visible_parts(zone, (QLabel, QPushButton, type(page.empty_icon)))
            self.assertIn(page.empty_title, parts, where)  # o título e os botões ficam sempre
            self.assertTrue(all(button in parts for button in page.empty_buttons), where)
            for first, second in itertools.combinations(parts, 2):  # o ícone também entra na conta
                a, b = rect_in(first, zone), rect_in(second, zone)
                self.assertFalse(a.intersects(b), f'{where}: {name(first)} por cima de {name(second)}')
        self.resize(*scaled(1500, 940))
        for part in (page.empty_icon, page.empty_hint, page.empty_steps):
            self.assertFalse(part.isHidden())  # com espaço, o convite completo volta


if __name__ == '__main__':
    unittest.main()
