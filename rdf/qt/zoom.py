"""Zoom das páginas grandes (Cortar margens e Tarjar dados): a página inteira à vista ou ampliada, com rolagem.

O desenho (CropCanvas, AreaCanvas) continua como era: ele desenha a página cabendo no próprio tamanho. Ampliar é
deixar o desenho maior que a área visível, dentro de uma área com rolagem; as alças e o X continuam do mesmo tamanho
na tela, e as medidas em milímetros (ou as áreas em fração da página) não mudam com o zoom.

Ctrl + roda do mouse amplia em volta do ponteiro; a roda sozinha rola, Shift + roda rola para os lados e o botão do
meio arrasta a página. Ctrl + / Ctrl - / Ctrl 0 pelo teclado.
"""

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QWidget

MIN_ZOOM = 1.0  # a página inteira à vista
MAX_ZOOM = 6.0
STEP = 1.25
WHEEL_STEP = 1.15


class ZoomArea(QScrollArea):
    """Área com rolagem em volta do desenho da página. zoomChanged(zoom), com 1.0 = a página inteira à vista."""

    zoomChanged = Signal(float)

    def __init__(self, canvas, parent=None):
        super().__init__(parent)
        self.setObjectName('zoomArea')
        self.setWidgetResizable(False)
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(180, 120)  # janela baixa: a página encolhe (e amplia pelo zoom), nunca é cortada
        self.canvas = canvas
        self.setWidget(canvas)
        self.zoom = MIN_ZOOM
        self._pan = None  # (posição inicial do mouse, rolagem horizontal, rolagem vertical)
        canvas.installEventFilter(self)  # Ctrl + roda e o botão do meio chegam primeiro no desenho

    def sizeHint(self):
        return QSize(420, 520)

    # ---- zoom ----------------------------------------------------------------------------
    def _fit_canvas(self):
        base = self.maximumViewportSize()  # a área visível sem as barras de rolagem
        self.canvas.resize(max(1, round(base.width() * self.zoom)), max(1, round(base.height() * self.zoom)))

    def set_zoom(self, zoom, anchor=None):
        """Muda o zoom mantendo parado o ponto da página que está em anchor (posição na área visível; sem anchor,
        o centro)."""
        zoom = max(MIN_ZOOM, min(MAX_ZOOM, float(zoom)))
        viewport = self.viewport()
        if anchor is None:
            anchor = QPointF(viewport.width() / 2, viewport.height() / 2)
        fraction = self._fraction_at(self.canvas.mapFromParent(anchor.toPoint()))
        changed = abs(zoom - self.zoom) > 1e-6
        self.zoom = zoom
        self._fit_canvas()
        self._scroll_to(fraction, anchor)
        if changed:
            self.zoomChanged.emit(zoom)

    def _frame(self):
        """O retângulo que cresce com o zoom: a página (se o desenho diz onde ela está) ou o desenho inteiro. A borda
        em volta da página tem sempre os mesmos pixels: medir pelo desenho inteiro fazia o ponto escorregar."""
        page = self.canvas.page_rect() if hasattr(self.canvas, 'page_rect') else QRectF()
        return page if not page.isEmpty() else QRectF(self.canvas.rect())

    def _fraction_at(self, point):
        frame = self._frame()
        return (
            (point.x() - frame.left()) / max(1.0, frame.width()),
            (point.y() - frame.top()) / max(1.0, frame.height()),
        )

    def _scroll_to(self, fraction, anchor):
        """Rola até o ponto fraction do desenho ficar em anchor (posição na área visível)."""
        frame = self._frame()
        x = frame.left() + fraction[0] * frame.width()
        y = frame.top() + fraction[1] * frame.height()
        self.horizontalScrollBar().setValue(round(x - anchor.x()))
        self.verticalScrollBar().setValue(round(y - anchor.y()))

    def zoom_by(self, factor, anchor=None):
        self.set_zoom(self.zoom * factor, anchor)

    def fit(self):
        """A página inteira à vista."""
        self.set_zoom(MIN_ZOOM)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Mantém no centro o mesmo ponto da página ao mudar o tamanho da janela.
        viewport = self.viewport()
        center = QPointF(viewport.width() / 2, viewport.height() / 2)
        fraction = self._fraction_at(self.canvas.mapFromParent(center.toPoint()))
        self._fit_canvas()
        self._scroll_to(fraction, center)

    # ---- mouse ---------------------------------------------------------------------------
    def eventFilter(self, watched, event):
        if watched is self.canvas:
            kind = event.type()
            if kind == QEvent.Wheel and event.modifiers() & Qt.ControlModifier:
                steps = event.angleDelta().y() / 120
                if steps:
                    self.zoom_by(WHEEL_STEP**steps, self.canvas.mapToParent(event.position()))
                return True
            if kind == QEvent.Wheel:
                # A roda sozinha rola para baixo e para cima; com Shift (ou de lado, no touchpad), para os lados.
                sideways = bool(event.modifiers() & Qt.ShiftModifier) or not event.angleDelta().y()
                bar = self.horizontalScrollBar() if sideways else self.verticalScrollBar()
                delta = event.angleDelta().y() or event.angleDelta().x()
                bar.setValue(bar.value() - round(delta / 120 * bar.singleStep() * 3))
                return True
            if kind == QEvent.MouseButtonPress and event.button() == Qt.MiddleButton:
                self._pan = (
                    event.globalPosition(),
                    self.horizontalScrollBar().value(),
                    self.verticalScrollBar().value(),
                )
                self.canvas.setCursor(Qt.ClosedHandCursor)
                return True
            if kind == QEvent.MouseMove and self._pan is not None:
                start, x, y = self._pan
                delta = event.globalPosition() - start
                self.horizontalScrollBar().setValue(round(x - delta.x()))
                self.verticalScrollBar().setValue(round(y - delta.y()))
                return True
            if kind == QEvent.MouseButtonRelease and event.button() == Qt.MiddleButton and self._pan is not None:
                self._pan = None
                self.canvas.unsetCursor()
                return True
        return super().eventFilter(watched, event)  # a QScrollArea também acompanha o desenho por aqui


class ZoomControls(QWidget):
    """− 100% + Ajustar, ligados a uma ZoomArea. Os atalhos (Ctrl +, Ctrl -, Ctrl 0) valem dentro de shortcut_scope."""

    def __init__(self, area, shortcut_scope=None, parent=None):
        super().__init__(parent)
        self.area = area
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self.out_button = QPushButton('−')
        self.out_button.setToolTip('Diminuir (Ctrl -)')
        self.out_button.setAccessibleName('Diminuir o zoom')
        self.label = QLabel('100%')
        self.label.setObjectName('hint')
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setMinimumWidth(self.label.fontMetrics().horizontalAdvance('600%') + 10)
        self.label.setToolTip('Ctrl + roda do mouse amplia onde está o ponteiro')
        self.in_button = QPushButton('+')
        self.in_button.setToolTip('Aumentar (Ctrl +)')
        self.in_button.setAccessibleName('Aumentar o zoom')
        self.fit_button = QPushButton('Ajustar')
        self.fit_button.setToolTip('Ver a página inteira (Ctrl 0)')
        for button in (self.out_button, self.in_button, self.fit_button):
            button.setProperty('size', 'small')
            button.setMinimumWidth(button.sizeHint().width())
        row.addWidget(self.out_button)
        row.addWidget(self.label)
        row.addWidget(self.in_button)
        row.addWidget(self.fit_button)
        self.out_button.clicked.connect(lambda: area.zoom_by(1 / STEP))
        self.in_button.clicked.connect(lambda: area.zoom_by(STEP))
        self.fit_button.clicked.connect(area.fit)
        area.zoomChanged.connect(self.show_zoom)
        scope = shortcut_scope or self
        for sequence, handler in (
            ('Ctrl++', lambda: area.zoom_by(STEP)),
            ('Ctrl+=', lambda: area.zoom_by(STEP)),  # o + sem Shift, no teclado brasileiro e no americano
            ('Ctrl+-', lambda: area.zoom_by(1 / STEP)),
            ('Ctrl+0', area.fit),
        ):
            QShortcut(QKeySequence(sequence), scope, activated=handler, context=Qt.WidgetWithChildrenShortcut)
        self.show_zoom(area.zoom)

    def show_zoom(self, zoom):
        self.label.setText(f'{zoom:.0%}')
        self.out_button.setEnabled(zoom > MIN_ZOOM + 1e-6)
        self.fit_button.setEnabled(zoom > MIN_ZOOM + 1e-6)
        self.in_button.setEnabled(zoom < MAX_ZOOM - 1e-6)
