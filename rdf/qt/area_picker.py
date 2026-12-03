"""Áreas para tarjar desenhadas com o mouse ("Tarjar dados"): a página grande, e cada retângulo desenhado vira tarja.

Arraste sobre a página para desenhar uma área; arraste uma área para movê-la ou um canto para mudar o tamanho; o X no
canto (ou Delete) apaga. As setas trocam de página. Cada área fica guardada como fração da página em que foi
desenhada, e a ferramenta apaga de verdade o que estiver embaixo (texto e imagem), mesmo em PDF escaneado.

O zoom (rdf.qt.zoom) amplia a página para marcar com precisão um CPF ou uma assinatura pequena; a imagem é redesenhada
maior quando o zoom passa da que veio.
"""

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from rdf.qt import theme
from rdf.qt.layouts import ResponsiveRow, flow_widget
from rdf.qt.theme import COLORS
from rdf.qt.thumbnails import ThumbnailLoader
from rdf.qt.zoom import ZoomArea, ZoomControls

RENDER_WIDTH = 1100
MAX_RENDER_WIDTH = 2400  # página ampliada: até esta largura (em pixels) a imagem é redesenhada nítida
MIN_SIDE = 6  # pixels: um clique sem arrastar não vira área
GRAB = 10
CLOSE_SIZE = 16


class AreaCanvas(QWidget):
    """A página e as áreas. Área = (página, x0, y0, x1, y1) com as coordenadas de 0 a 1 da página. changed()."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(60, 60)  # quem decide o tamanho é a área do zoom (rdf.qt.zoom)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName('Página: arraste para desenhar uma área de tarja')
        self.image = None
        self.ratio = 1.414  # altura / largura da página mostrada
        self.page = 0
        self.areas = []  # [página, x0, y0, x1, y1]
        self.selected = None
        self.message = 'Adicione um PDF para desenhar as áreas com o mouse.'
        self._drag = None  # ('new', início) | ('move', índice, início, área) | ('resize', índice, cantos, área)

    # ---- conteúdo ------------------------------------------------------------------------
    def set_message(self, text):
        self.image, self.message = None, text
        self.update()

    def set_page(self, page, image, width, height):
        self.page, self.image = page, QImage(image)
        self.ratio = height / width if width else 1.414
        self.message = ''
        self.selected = None
        self.update()

    def replace_image(self, image):
        """A mesma página, redesenhada com mais detalhe (zoom): a área escolhida continua escolhida."""
        self.image = QImage(image)
        self.update()

    def clear_areas(self):
        self.areas, self.selected = [], None
        self.update()
        self.changed.emit()

    def page_areas(self):
        return [(index, area) for index, area in enumerate(self.areas) if area[0] == self.page]

    # ---- geometria -----------------------------------------------------------------------
    def page_rect(self):
        if self.image is None:
            return QRectF()
        area = QRectF(self.rect()).adjusted(16, 16, -16, -16)
        if area.width() <= 0 or area.height() <= 0:
            return QRectF()
        width = min(area.width(), area.height() / self.ratio)
        height = width * self.ratio
        return QRectF(area.center().x() - width / 2, area.center().y() - height / 2, width, height)

    def to_screen(self, area):
        page = self.page_rect()
        _page, x0, y0, x1, y1 = area
        return QRectF(
            page.left() + x0 * page.width(),
            page.top() + y0 * page.height(),
            (x1 - x0) * page.width(),
            (y1 - y0) * page.height(),
        )

    def to_page(self, point):
        page = self.page_rect()
        x = (point.x() - page.left()) / page.width()
        y = (point.y() - page.top()) / page.height()
        return min(1.0, max(0.0, x)), min(1.0, max(0.0, y))

    @staticmethod
    def close_rect(rect):
        return QRectF(rect.right() - CLOSE_SIZE / 2, rect.top() - CLOSE_SIZE / 2, CLOSE_SIZE, CLOSE_SIZE)

    def hit(self, point):
        """O que está sob o mouse: ('close'|'resize'|'move', índice, cantos) ou None."""
        for index, area in reversed(self.page_areas()):
            rect = self.to_screen(area)
            if self.close_rect(rect).contains(point):
                return 'close', index, ()
            corners = []
            if abs(point.x() - rect.left()) <= GRAB:
                corners.append('left')
            elif abs(point.x() - rect.right()) <= GRAB:
                corners.append('right')
            if abs(point.y() - rect.top()) <= GRAB:
                corners.append('top')
            elif abs(point.y() - rect.bottom()) <= GRAB:
                corners.append('bottom')
            if len(corners) == 2:
                return 'resize', index, tuple(corners)
            if rect.contains(point):
                return 'move', index, ()
        return None

    # ---- mouse e teclado -----------------------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or self.image is None:
            return super().mousePressEvent(event)
        point = event.position()
        found = self.hit(point)
        if found and found[0] == 'close':
            del self.areas[found[1]]
            self.selected = None
            self.update()
            self.changed.emit()
            return
        if found:
            kind, index, corners = found
            self.selected = index
            self._drag = (kind, index, corners if kind == 'resize' else QPointF(point), list(self.areas[index]))
        elif self.page_rect().contains(point):
            self.selected = None
            self._drag = ('new', QPointF(point))
        self.update()

    def mouseMoveEvent(self, event):
        point = event.position()
        if self._drag is None:
            found = self.hit(point)
            if found and found[0] == 'close':
                self.setCursor(Qt.PointingHandCursor)
            elif found and found[0] == 'resize':
                diagonal = set(found[2]) in ({'left', 'top'}, {'right', 'bottom'})
                self.setCursor(Qt.SizeFDiagCursor if diagonal else Qt.SizeBDiagCursor)
            elif found:
                self.setCursor(Qt.SizeAllCursor)
            else:
                self.setCursor(Qt.CrossCursor if self.page_rect().contains(point) else Qt.ArrowCursor)
            return
        if self._drag[0] == 'new':
            self._preview = QRectF(self._drag[1], point).normalized()
        else:
            kind, index, extra, before = self._drag
            page_no, x0, y0, x1, y1 = before
            px, py = self.to_page(point)
            if kind == 'move':
                sx, sy = self.to_page(extra)
                dx = min(max(px - sx, -x0), 1 - x1)
                dy = min(max(py - sy, -y0), 1 - y1)
                self.areas[index] = [page_no, x0 + dx, y0 + dy, x1 + dx, y1 + dy]
            else:
                if 'left' in extra:
                    x0 = min(px, x1 - 0.01)
                if 'right' in extra:
                    x1 = max(px, x0 + 0.01)
                if 'top' in extra:
                    y0 = min(py, y1 - 0.01)
                if 'bottom' in extra:
                    y1 = max(py, y0 + 0.01)
                self.areas[index] = [page_no, x0, y0, x1, y1]
        self.update()

    def mouseReleaseEvent(self, event):
        drag, self._drag = self._drag, None
        preview = getattr(self, '_preview', None)
        self._preview = None
        if drag is None:
            return super().mouseReleaseEvent(event)
        if drag[0] == 'new':
            rect = QRectF(drag[1], event.position()).normalized()
            if rect.width() >= MIN_SIDE and rect.height() >= MIN_SIDE:
                x0, y0 = self.to_page(rect.topLeft())
                x1, y1 = self.to_page(rect.bottomRight())
                if x1 > x0 and y1 > y0:
                    self.areas.append([self.page, x0, y0, x1, y1])
                    self.selected = len(self.areas) - 1
        del preview
        self.update()
        self.changed.emit()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.selected is not None:
            del self.areas[self.selected]
            self.selected = None
            self.update()
            self.changed.emit()
        else:
            super().keyPressEvent(event)

    # ---- desenho -------------------------------------------------------------------------
    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        if self.image is None:
            painter.setPen(QColor(COLORS['muted']))
            painter.drawText(self.rect().adjusted(20, 20, -20, -20), Qt.AlignCenter | Qt.TextWordWrap, self.message)
            return
        page = self.page_rect()
        painter.drawImage(page, self.image)
        painter.setPen(QPen(QColor(COLORS['line_strong']), 1))
        painter.drawRect(page)
        for index, area in self.page_areas():
            rect = self.to_screen(area)
            painter.setPen(QPen(QColor('#e5484d'), 2 if index == self.selected else 1))
            painter.setBrush(QColor(0, 0, 0, 200))  # quase preta: dá para ver por baixo onde está
            painter.drawRect(rect)
            close = self.close_rect(rect)
            painter.setBrush(QColor('#e5484d'))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(close)
            painter.setPen(QPen(QColor('#ffffff'), 1.6))
            inner = close.adjusted(5, 5, -5, -5)
            painter.drawLine(inner.topLeft(), inner.bottomRight())
            painter.drawLine(inner.topRight(), inner.bottomLeft())
        preview = getattr(self, '_preview', None)
        if preview is not None:
            painter.setPen(QPen(QColor('#e5484d'), 1, Qt.DashLine))
            painter.setBrush(QColor(0, 0, 0, 120))
            painter.drawRect(preview)


class AreaPicker(QWidget):
    """As áreas da tarja, com a troca de página, "Limpar áreas" e o zoom. changed() avisa a tela."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.hint = QLabel(
            'Arraste sobre a página para marcar o que esconder (nome, assinatura, um carimbo...). O X apaga a área.'
        )
        self.hint.setObjectName('hint')
        self.hint.setWordWrap(True)
        self.previous_button = QPushButton('←')
        self.previous_button.setAccessibleName('Página anterior')
        self.previous_button.setToolTip('Página anterior')
        self.page_label = QLabel('')
        self.page_label.setObjectName('hint')
        self.next_button = QPushButton('→')
        self.next_button.setAccessibleName('Próxima página')
        self.next_button.setToolTip('Próxima página')
        self.clear_button = QPushButton('Limpar áreas')
        self.clear_button.setToolTip('Apagar todas as áreas desenhadas, em todas as páginas')
        for widget in (self.previous_button, self.next_button, self.clear_button):
            widget.setProperty('size', 'small')
            widget.setMinimumWidth(widget.sizeHint().width())  # nunca menor que o texto ("impar área")
        self.pages = QWidget()
        pages = QHBoxLayout(self.pages)
        pages.setContentsMargins(0, 0, 0, 0)
        pages.setSpacing(4)
        pages.addWidget(self.previous_button)
        pages.addWidget(self.page_label)
        pages.addWidget(self.next_button)
        self.canvas = AreaCanvas()
        self.canvas.setObjectName('areaCanvas')
        self.view = ZoomArea(self.canvas)
        self.zoom_controls = ZoomControls(self.view, shortcut_scope=self)
        # Páginas, "Limpar áreas" e zoom quebram de linha quando não cabem; a dica sobe para a própria linha quando
        # não sobra espaço para ela ao lado (numa janela estreita, ela virava uma coluna de uma palavra por linha).
        self.controls = flow_widget([self.pages, self.clear_button, self.zoom_controls], spacing=10)
        self.top = ResponsiveRow(self.hint, self.controls, lead_min=240)
        layout.addWidget(self.top)
        layout.addWidget(self.view, 1)
        self.previous_button.clicked.connect(lambda: self.show_page(self.canvas.page - 1))
        self.next_button.clicked.connect(lambda: self.show_page(self.canvas.page + 1))
        self.clear_button.clicked.connect(self.canvas.clear_areas)
        self.canvas.changed.connect(self._on_changed)
        self.path, self.sizes = None, []
        self.render_width = RENDER_WIDTH
        self._shown = None  # (arquivo, página) com a imagem já na tela
        self.loader = ThumbnailLoader(self)
        self.loader.ready.connect(self._on_image)
        self.loader.failed.connect(lambda _path, reason: self.canvas.set_message(f'Prévia indisponível: {reason}'))
        self.view.zoomChanged.connect(lambda _zoom: self.sharpen())
        theme.manager().changed.connect(self.canvas.update)
        self._update_buttons()

    def load(self, path, sizes):
        """sizes: (largura, altura) de cada página. As áreas já desenhadas continuam (valem para a lista toda)."""
        changed_file = str(path) != self.path
        self.path, self.sizes = str(path), list(sizes)
        if changed_file:
            self.canvas.areas = [area for area in self.canvas.areas if area[0] < len(self.sizes)]
            self.view.fit()  # outro arquivo: começa com a página inteira à vista
            self.render_width = RENDER_WIDTH
        self.show_page(0)

    def clear(self, message='Adicione um PDF para desenhar as áreas com o mouse.'):
        self.loader.cancel()
        self.path, self.sizes, self._shown = None, [], None
        self.view.fit()
        self.canvas.set_message(message)
        self._update_buttons()

    def show_page(self, page):
        """Troca de página mantendo o zoom: em formulários iguais, o campo a tarjar fica no mesmo lugar."""
        if not self.sizes:
            return
        page = max(0, min(len(self.sizes) - 1, page))
        self.canvas.page = page
        self._shown = None
        self.canvas.set_message('Carregando a página…')
        self.loader.request(self.path, [page], self.render_width)
        self._update_buttons()

    def areas(self):
        return [tuple(area) for area in self.canvas.areas]

    def wanted_width(self):
        """Largura (em pixels de verdade da tela) com que a página aparece agora."""
        return self.canvas.page_rect().width() * self.devicePixelRatioF()

    def sharpen(self):
        """Ampliou além da imagem desenhada: pede outra, maior (até MAX_RENDER_WIDTH), para a página ficar nítida."""
        if self._shown is None or self.render_width >= MAX_RENDER_WIDTH:
            return
        wanted = self.wanted_width()
        if wanted > self.render_width * 1.05:
            self.render_width = min(MAX_RENDER_WIDTH, int(math.ceil(wanted / 400) * 400))
            self.loader.request(self.path, [self.canvas.page], self.render_width)

    def _on_image(self, path, index, image):
        if path != self.path or index != self.canvas.page:
            return
        if self._shown == (path, index):
            self.canvas.replace_image(image)  # a mesma página, mais nítida
            return
        width, height = self.sizes[index]
        self.canvas.set_page(index, image, width, height)
        self._shown = (path, index)

    def _on_changed(self):
        self._update_buttons()
        self.changed.emit()

    def _update_buttons(self):
        total = len(self.sizes)
        self.page_label.setText(f'Página {self.canvas.page + 1} de {total}' if total else '')
        self.pages.setVisible(total > 1)  # uma página só: as setas não têm o que fazer
        self.previous_button.setEnabled(total > 1 and self.canvas.page > 0)
        self.next_button.setEnabled(total > 1 and self.canvas.page < total - 1)
        self.clear_button.setEnabled(bool(self.canvas.areas))


def page_sizes(path):
    """(largura, altura) em pontos de cada página como aparece na tela."""
    import fitz

    from rdf.core.fitz_lock import FITZ_LOCK

    with FITZ_LOCK, fitz.open(str(path)) as document:
        return [(page.rect.width, page.rect.height) for page in document]
