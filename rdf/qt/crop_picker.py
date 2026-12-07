"""Escolha do corte com o mouse ("Cortar margens"): a primeira página em tamanho grande, com um retângulo por cima.

Arrastar os cantos ou as bordas muda o que fica; arrastar o meio move o retângulo inteiro. O que está fora dele (a
parte cortada) fica escurecido. As medidas vão para os campos da ferramenta, em milímetros, e digitar nos campos move
o retângulo. A página é desenhada em segundo plano (rdf.qt.thumbnails), como as miniaturas, e amplia pelo zoom
(rdf.qt.zoom) para acertar o corte rente a um detalhe: a imagem é redesenhada maior quando o zoom passa da que veio.
"""

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from rdf.qt import theme
from rdf.qt.layouts import ResponsiveRow
from rdf.qt.theme import COLORS
from rdf.qt.thumbnails import ThumbnailLoader
from rdf.qt.zoom import ZoomArea, ZoomControls

MM_PER_POINT = 25.4 / 72
MIN_KEEP_MM = 5.0  # o que sobra da página nunca fica menor que isto (o corte de verdade pede pelo menos 10 pontos)
HANDLE_RADIUS = 6
GRAB_DISTANCE = 12  # quão perto (em pixels) do canto ou da borda o mouse pega a alça
RENDER_WIDTH = 1100
MAX_RENDER_WIDTH = 2400  # página ampliada: até esta largura (em pixels) a imagem é redesenhada nítida
CROP_COLOR = '#e5484d'
EDGES = ('top', 'bottom', 'left', 'right')


class CropCanvas(QWidget):
    """A página e o retângulo do corte. changed(em cima, embaixo, esquerda, direita) em milímetros inteiros."""

    changed = Signal(int, int, int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(60, 60)  # quem decide o tamanho é a área do zoom (rdf.qt.zoom)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName('Área do corte: arraste os cantos ou as bordas')
        self.image = None
        self.page_mm = (0.0, 0.0)  # largura, altura da página em milímetros
        self.margins = {'top': 0.0, 'bottom': 0.0, 'left': 0.0, 'right': 0.0}
        self.message = 'Adicione um PDF para escolher o corte com o mouse.'
        self._drag = None  # (alças, posição inicial do mouse, margens no começo)

    # ---- conteúdo ------------------------------------------------------------------------
    def set_message(self, text):
        self.image, self.message = None, text
        self.update()

    def set_page(self, image, width_mm, height_mm):
        self.image = QImage(image)
        self.page_mm = (float(width_mm), float(height_mm))
        self.message = ''
        self._clamp()
        self.update()

    def set_margins(self, top, bottom, left, right):
        """Medidas vindas dos campos (sem avisar de volta: quem digitou já sabe)."""
        self.margins = {'top': float(top), 'bottom': float(bottom), 'left': float(left), 'right': float(right)}
        self._clamp()
        self.update()

    def rounded(self):
        return tuple(int(round(self.margins[edge])) for edge in EDGES)

    # ---- geometria -----------------------------------------------------------------------
    def page_rect(self):
        """Onde a página aparece no widget (cabendo inteira, centralizada)."""
        if self.image is None or not self.page_mm[0]:
            return QRectF()
        area = QRectF(self.rect()).adjusted(16, 16, -16, -16)
        if area.width() <= 0 or area.height() <= 0:
            return QRectF()
        ratio = self.page_mm[1] / self.page_mm[0]
        width = min(area.width(), area.height() / ratio)
        height = width * ratio
        return QRectF(area.center().x() - width / 2, area.center().y() - height / 2, width, height)

    def scale(self):
        page = self.page_rect()
        return page.width() / self.page_mm[0] if not page.isEmpty() else 0.0

    def keep_rect(self):
        """O que fica depois do corte, em pixels do widget."""
        page, scale = self.page_rect(), self.scale()
        m = self.margins
        return QRectF(
            page.left() + m['left'] * scale,
            page.top() + m['top'] * scale,
            page.width() - (m['left'] + m['right']) * scale,
            page.height() - (m['top'] + m['bottom']) * scale,
        )

    def _clamp(self):
        width, height = self.page_mm
        if not width:
            return
        m = self.margins
        for edge in EDGES:
            m[edge] = max(0.0, m[edge])
        for first, second, size in (('left', 'right', width), ('top', 'bottom', height)):
            excess = m[first] + m[second] - (size - MIN_KEEP_MM)
            if excess > 0:  # não sobrou página: tira do lado que está maior
                bigger = first if m[first] >= m[second] else second
                m[bigger] = max(0.0, m[bigger] - excess)

    def handles_at(self, point):
        """As bordas que o mouse pega neste ponto (um canto pega duas), ou 'move' dentro do retângulo."""
        keep = self.keep_rect()
        if keep.isEmpty():
            return ()
        near = {
            'left': abs(point.x() - keep.left()) <= GRAB_DISTANCE,
            'right': abs(point.x() - keep.right()) <= GRAB_DISTANCE,
            'top': abs(point.y() - keep.top()) <= GRAB_DISTANCE,
            'bottom': abs(point.y() - keep.bottom()) <= GRAB_DISTANCE,
        }
        inside_x = keep.left() - GRAB_DISTANCE <= point.x() <= keep.right() + GRAB_DISTANCE
        inside_y = keep.top() - GRAB_DISTANCE <= point.y() <= keep.bottom() + GRAB_DISTANCE
        edges = tuple(edge for edge in EDGES if near[edge] and (inside_x if edge in ('top', 'bottom') else inside_y))
        if edges:
            return edges
        return ('move',) if keep.contains(point) else ()

    # ---- mouse ---------------------------------------------------------------------------
    def mousePressEvent(self, event):
        handles = self.handles_at(event.position())
        if event.button() == Qt.LeftButton and handles:
            self._drag = (handles, QPointF(event.position()), dict(self.margins))
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag is None:
            self.setCursor(self._cursor_for(self.handles_at(event.position())))
            return
        handles, start, before = self._drag
        scale = self.scale()
        if not scale:
            return
        dx = (event.position().x() - start.x()) / scale
        dy = (event.position().y() - start.y()) / scale
        m = dict(before)
        if handles == ('move',):
            dx = max(-before['left'], min(before['right'], dx))
            dy = max(-before['top'], min(before['bottom'], dy))
            m['left'], m['right'] = before['left'] + dx, before['right'] - dx
            m['top'], m['bottom'] = before['top'] + dy, before['bottom'] - dy
        else:
            if 'left' in handles:
                m['left'] = before['left'] + dx
            if 'right' in handles:
                m['right'] = before['right'] - dx
            if 'top' in handles:
                m['top'] = before['top'] + dy
            if 'bottom' in handles:
                m['bottom'] = before['bottom'] - dy
        old = self.rounded()
        self.margins = m
        self._clamp()
        self.update()
        if self.rounded() != old:
            self.changed.emit(*self.rounded())

    def mouseReleaseEvent(self, event):
        if self._drag is not None:
            self._drag = None
            self.changed.emit(*self.rounded())
        super().mouseReleaseEvent(event)

    @staticmethod
    def _cursor_for(handles):
        if handles == ('move',):
            return Qt.SizeAllCursor
        corners = set(handles)
        if corners in ({'top', 'left'}, {'bottom', 'right'}):
            return Qt.SizeFDiagCursor
        if corners in ({'top', 'right'}, {'bottom', 'left'}):
            return Qt.SizeBDiagCursor
        if corners & {'left', 'right'}:
            return Qt.SizeHorCursor
        if corners & {'top', 'bottom'}:
            return Qt.SizeVerCursor
        return Qt.ArrowCursor

    # ---- desenho -------------------------------------------------------------------------
    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        if self.image is None:
            painter.setPen(QColor(COLORS['muted']))
            painter.drawText(self.rect().adjusted(20, 20, -20, -20), Qt.AlignCenter | Qt.TextWordWrap, self.message)
            return
        page, keep = self.page_rect(), self.keep_rect()
        painter.drawImage(page, self.image)
        painter.setPen(QPen(QColor(COLORS['line_strong']), 1))
        painter.drawRect(page)
        outside = QPainterPath()
        outside.addRect(page)
        inside = QPainterPath()
        inside.addRect(keep)
        painter.fillPath(outside.subtracted(inside), QColor(0, 0, 0, 120))  # o que vai ser cortado
        painter.setPen(QPen(QColor(CROP_COLOR), 2))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(keep)
        painter.setPen(QPen(QColor(CROP_COLOR), 1.5))
        painter.setBrush(QColor('#ffffff'))
        for point in (
            keep.topLeft(),
            keep.topRight(),
            keep.bottomLeft(),
            keep.bottomRight(),
            QPointF(keep.center().x(), keep.top()),
            QPointF(keep.center().x(), keep.bottom()),
            QPointF(keep.left(), keep.center().y()),
            QPointF(keep.right(), keep.center().y()),
        ):
            painter.drawEllipse(point, HANDLE_RADIUS, HANDLE_RADIUS)


class CropPicker(QWidget):
    """A área do corte com a dica e o zoom em cima. load(pdf) desenha a primeira página; changed leva as medidas aos
    campos."""

    changed = Signal(int, int, int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.hint = QLabel(
            'Arraste os cantos ou as bordas do retângulo: o que fica de fora (escurecido) é cortado em todas as '
            'páginas. Arraste o meio para mover.'
        )
        self.hint.setObjectName('hint')
        self.hint.setWordWrap(True)
        self.canvas = CropCanvas()
        self.canvas.setObjectName('cropCanvas')
        self.canvas.changed.connect(self.changed)
        self.view = ZoomArea(self.canvas)
        self.zoom_controls = ZoomControls(self.view, shortcut_scope=self)
        # A dica ao lado do zoom quando cabe; numa janela estreita, ela fica em cima e o zoom embaixo dela.
        self.top = ResponsiveRow(self.hint, self.zoom_controls, lead_min=240)
        layout.addWidget(self.top)
        layout.addWidget(self.view, 1)
        self.path = None
        self.render_width = RENDER_WIDTH
        self.loader = ThumbnailLoader(self)
        self.loader.ready.connect(self._on_image)
        self.loader.failed.connect(lambda _path, reason: self.canvas.set_message(f'Prévia indisponível: {reason}'))
        self.view.zoomChanged.connect(lambda _zoom: self.sharpen())
        theme.manager().changed.connect(self.canvas.update)

    def load(self, path, width_mm, height_mm):
        self.path, self._size = str(path), (width_mm, height_mm)
        self.canvas.set_message('Carregando a página…')
        self.view.fit()  # outro arquivo: começa com a página inteira à vista
        self.render_width = RENDER_WIDTH
        self.loader.request(self.path, [0], self.render_width)

    def clear(self, message='Adicione um PDF para escolher o corte com o mouse.'):
        self.loader.cancel()
        self.path = None
        self.view.fit()
        self.canvas.set_message(message)

    def set_margins(self, top, bottom, left, right):
        self.canvas.set_margins(top, bottom, left, right)

    def wanted_width(self):
        """Largura (em pixels de verdade da tela) com que a página aparece agora."""
        return self.canvas.page_rect().width() * self.devicePixelRatioF()

    def sharpen(self):
        """Ampliou além da imagem desenhada: pede outra, maior (até MAX_RENDER_WIDTH), para o corte ficar nítido."""
        if self.path is None or self.canvas.image is None or self.render_width >= MAX_RENDER_WIDTH:
            return
        wanted = self.wanted_width()
        if wanted > self.render_width * 1.05:
            self.render_width = min(MAX_RENDER_WIDTH, int(math.ceil(wanted / 400) * 400))
            self.loader.request(self.path, [0], self.render_width)

    def _on_image(self, path, _index, image):
        if path == self.path:
            self.canvas.set_page(image, *self._size)


def first_page_size_mm(path):
    """Largura e altura da primeira página como aparece na tela (com a rotação), em milímetros."""
    import fitz

    from rdf.core.fitz_lock import FITZ_LOCK

    with FITZ_LOCK, fitz.open(str(path)) as document:
        rect = document[0].rect
    return rect.width * MM_PER_POINT, rect.height * MM_PER_POINT
