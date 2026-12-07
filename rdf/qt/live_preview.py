"""Prévia ao vivo da Marca d'água e dos Números de página: a página grande, já com o carimbo, como vai sair.

O carimbo é desenhado pelo mesmo código que grava o PDF (rdf.pdftools.ops.preview_stamp), numa cópia da página em
memória e em segundo plano: mudar uma opção redesenha a prévia logo depois (sem travar a janela enquanto se digita).
Nos Números de página, seis pontos sobre a página (cantos e meio de cima e de baixo) escolhem a posição com um clique.
A prévia amplia pelo zoom (rdf.qt.zoom), como o corte e a tarja.
"""

import math

from PySide6.QtCore import QObject, QPointF, QRectF, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from rdf.core.fitz_lock import FITZ_LOCK
from rdf.pdftools import choices
from rdf.qt import theme
from rdf.qt.layouts import ResponsiveRow
from rdf.qt.theme import COLORS
from rdf.qt.zoom import ZoomArea, ZoomControls

RENDER_WIDTH = 1000
MAX_RENDER_WIDTH = 2400
REFRESH_DELAY_MS = 150  # espera o usuário parar de digitar antes de redesenhar
HOTSPOT_RADIUS = 9
HOTSPOT_GRAB = 16
HINTS = {
    'watermark': "A página com a marca d'água como vai sair. Mude as opções e a prévia acompanha.",
    'numbers': 'Clique num ponto para escolher onde vai o número. A página mostrada é a primeira numerada.',
}
EMPTY = 'Adicione um PDF para ver a prévia.'


HOTSPOT_GAP = 14  # o ponto fica fora da página, logo acima ou abaixo dela: assim não cobre o número


def hotspot_fraction(position):
    """Em que fração da largura da página fica o ponto de uma posição (alinhado com o número) e se é em cima."""
    x = 0.92 if 'direita' in position else 0.08 if 'esquerda' in position else 0.5
    return x, position.startswith('Superior')


class _Signals(QObject):
    ready = Signal(int, QImage, int)  # pedido, página desenhada, índice da página no PDF
    failed = Signal(int, str)


class _Task(QRunnable):
    def __init__(self, signals, request, path, kind, values, width):
        super().__init__()
        self.signals, self.request, self.path, self.kind, self.values, self.width = (
            signals,
            request,
            path,
            kind,
            values,
            width,
        )

    def run(self):
        from rdf.pdftools import ops

        try:
            with FITZ_LOCK:
                width, height, stride, samples, index, _size = ops.preview_stamp(
                    self.path, self.kind, self.values, self.width
                )
            image = QImage(samples, width, height, stride, QImage.Format_RGB888).copy()
            self.signals.ready.emit(self.request, image, index)
        except Exception as exc:  # arquivo sumiu, protegido ou danificado: a tela mostra um aviso
            self.signals.failed.emit(self.request, str(exc)[:120])


class LiveCanvas(QWidget):
    """A página desenhada (já com o carimbo) e, nos números, os pontos de posição. positionChosen(posição)."""

    positionChosen = Signal(str)

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.image = None
        self.message = EMPTY
        self.position = ''
        self._hover = ''
        self.setMinimumSize(60, 60)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(kind == 'numbers')
        self.setFocusPolicy(Qt.StrongFocus)

    def set_image(self, image):
        self.image, self.message = QImage(image), ''
        self.update()

    def set_message(self, text):
        self.image, self.message = None, text
        self.update()

    def set_position(self, position):
        self.position = position
        self.update()

    def page_rect(self):
        if self.image is None or self.image.isNull():
            return QRectF()
        border = 16 + (HOTSPOT_GAP + HOTSPOT_RADIUS if self.kind == 'numbers' else 0)  # espaço para os pontos
        area = QRectF(self.rect()).adjusted(16, border, -16, -border)
        if area.width() <= 0 or area.height() <= 0:
            return QRectF()
        ratio = self.image.height() / max(1, self.image.width())
        width = min(area.width(), area.height() / ratio)
        height = width * ratio
        return QRectF(area.center().x() - width / 2, area.center().y() - height / 2, width, height)

    def hotspots(self):
        """(posição, ponto na tela) de cada lugar possível do número."""
        if self.kind != 'numbers':
            return []
        page = self.page_rect()
        if page.isEmpty():
            return []
        spots = []
        for position in choices.NUMBER_POSITIONS:
            fx, top = hotspot_fraction(position)
            y = page.top() - HOTSPOT_GAP if top else page.bottom() + HOTSPOT_GAP
            spots.append((position, QPointF(page.left() + fx * page.width(), y)))
        return spots

    def hotspot_at(self, point):
        for position, center in self.hotspots():
            if math.hypot(point.x() - center.x(), point.y() - center.y()) <= HOTSPOT_GRAB:
                return position
        return ''

    # ---- mouse ---------------------------------------------------------------------------
    def mouseMoveEvent(self, event):
        hover = self.hotspot_at(event.position())
        if hover != self._hover:
            self._hover = hover
            self.setCursor(Qt.PointingHandCursor if hover else Qt.ArrowCursor)
            self.setToolTip(hover)
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hover = ''
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        chosen = self.hotspot_at(event.position()) if event.button() == Qt.LeftButton else ''
        if chosen:
            self.position = chosen
            self.update()
            self.positionChosen.emit(chosen)
            event.accept()
        else:
            super().mousePressEvent(event)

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
        brand = QColor(COLORS['brand'])
        for position, center in self.hotspots():
            chosen = position == self.position
            hovered = position == self._hover
            radius = HOTSPOT_RADIUS + (2 if hovered else 0)
            fill = QColor(brand) if chosen else QColor(255, 255, 255, 230)
            painter.setBrush(fill)
            painter.setPen(QPen(brand, 2))
            painter.drawEllipse(center, radius, radius)
            if chosen:
                painter.setBrush(QColor('#ffffff'))
                painter.setPen(Qt.NoPen)
                painter.drawEllipse(center, 3, 3)


class LivePreview(QWidget):
    """A dica, o zoom e a página com o carimbo. load(pdf); set_values(opções) redesenha; positionChosen(posição)."""

    positionChosen = Signal(str)

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.kind = kind
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.hint = QLabel(HINTS.get(kind, ''))
        self.hint.setObjectName('hint')
        self.hint.setWordWrap(True)
        self.canvas = LiveCanvas(kind)
        self.canvas.setObjectName('liveCanvas')
        self.canvas.positionChosen.connect(self.positionChosen)
        self.view = ZoomArea(self.canvas)
        self.zoom_controls = ZoomControls(self.view, shortcut_scope=self)
        self.top = ResponsiveRow(self.hint, self.zoom_controls, lead_min=240)
        layout.addWidget(self.top)
        layout.addWidget(self.view, 1)
        self.path = None
        self.values = {}
        self.page_index = 0
        self.render_width = RENDER_WIDTH
        self._request = 0
        # Sem pai: uma prévia ainda em desenho quando a tela é apagada avisa por um objeto que continua vivo.
        self._signals = _Signals()
        self._signals.ready.connect(self._on_ready)
        self._signals.failed.connect(self._on_failed)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(REFRESH_DELAY_MS)
        self._timer.timeout.connect(self.refresh)
        self.view.zoomChanged.connect(lambda _zoom: self.sharpen())
        theme.manager().changed.connect(self.canvas.update)

    def load(self, path, values):
        """Mostra o PDF path com as opções values (redesenha na hora)."""
        if str(path) != self.path:
            self.view.fit()
            self.render_width = RENDER_WIDTH
            self.canvas.set_message('Carregando a página…')
        self.path, self.values = str(path), dict(values)
        self.canvas.set_position(self.values.get('position', ''))
        self.refresh()

    def set_values(self, values):
        """As opções mudaram: redesenha logo depois (espera o usuário parar de digitar)."""
        self.values = dict(values)
        self.canvas.set_position(self.values.get('position', ''))
        if self.path:
            self._timer.start()

    def clear(self, message=EMPTY):
        self._timer.stop()
        self._request += 1
        self.path = None
        self.view.fit()
        self.canvas.set_message(message)

    def refresh(self):
        if not self.path:
            return
        self._timer.stop()
        self._request += 1
        self.pool.start(_Task(self._signals, self._request, self.path, self.kind, self.values, self.render_width))

    def wait(self, milliseconds=3000):
        return self.pool.waitForDone(milliseconds)

    def sharpen(self):
        """Ampliou além da imagem desenhada: pede outra, maior (até MAX_RENDER_WIDTH)."""
        if not self.path or self.canvas.image is None or self.render_width >= MAX_RENDER_WIDTH:
            return
        wanted = self.canvas.page_rect().width() * self.devicePixelRatioF()
        if wanted > self.render_width * 1.05:
            self.render_width = min(MAX_RENDER_WIDTH, int(math.ceil(wanted / 400) * 400))
            self.refresh()

    def _on_ready(self, request, image, index):
        if request == self._request:
            self.page_index = index
            self.canvas.set_image(image)

    def _on_failed(self, request, reason):
        if request == self._request:
            self.canvas.set_message(f'Prévia indisponível: {reason}')
