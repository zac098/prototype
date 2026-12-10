"""Arrumações que se adaptam à largura: botões que quebram de linha (FlowLayout) e uma dica que desce para a própria
linha quando não cabe ao lado dos botões (ResponsiveRow).

Numa janela estreita (a mínima tem 780 px), uma fileira fixa de botões ficava mais larga que o cartão: no Unir PDF os
botões apareciam uns por cima dos outros ("Adici", "Rem"), e na Tarja a dica ao lado dos botões virava uma coluna de
uma palavra por linha, cortada embaixo.
"""

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QGridLayout, QLayout, QSizePolicy, QWidget


class FlowLayout(QLayout):
    """Itens lado a lado; o que não cabe desce para a linha de baixo. Prefere tudo numa linha só (sizeHint), e nunca
    fica mais estreito que o maior item (minimumSize). Com Qt.AlignRight, cada linha encosta à direita; com
    Qt.AlignHCenter, fica no meio."""

    def __init__(self, parent=None, spacing=8, alignment=Qt.AlignLeft):
        super().__init__(parent)
        self._items = []
        self._gap = spacing
        self._right = bool(alignment & Qt.AlignRight)
        self._center = bool(alignment & Qt.AlignHCenter)
        self.setContentsMargins(0, 0, 0, 0)

    def __del__(self):
        # O QLayout do C++ não apaga os itens de um layout feito em Python: soltá-los aqui evita referências penduradas.
        self._items = []

    # ---- itens ---------------------------------------------------------------------------
    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def gap(self):
        return self._gap

    def _visible(self):
        return [item for item in self._items if not item.isEmpty()]  # widget escondido = item vazio

    @staticmethod
    def _hint(item):
        """O tamanho que o item ocupa: o preferido, respeitando o mínimo e o máximo dele."""
        return item.sizeHint().expandedTo(item.minimumSize()).boundedTo(item.maximumSize())

    @staticmethod
    def _stretches(item):
        """Um campo que se estica (busca): encolhe até o mínimo para caber na linha e ganha o que sobrar nela."""
        return bool(item.expandingDirections() & Qt.Horizontal)

    def _width_to_fit(self, item):
        return item.minimumSize().width() if self._stretches(item) else self._hint(item).width()

    # ---- tamanhos ------------------------------------------------------------------------
    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._arrange(QRect(0, 0, width, 0), apply=False)

    def sizeHint(self):
        """Tudo numa linha só."""
        visible = self._visible()
        width = sum(self._hint(item).width() for item in visible) + self._gap * max(0, len(visible) - 1)
        height = max((self._hint(item).height() for item in visible), default=0)
        margins = self.contentsMargins()
        return QSize(width + margins.left() + margins.right(), height + margins.top() + margins.bottom())

    def minimumSize(self):
        """O maior item: o resto quebra de linha."""
        size = QSize(0, 0)
        for item in self._visible():
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        return size + QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._arrange(rect, apply=True)

    def lines(self, width):
        """Como os itens visíveis se dividem em linhas numa largura (listas de itens). Usado também pelos testes."""
        margins = self.contentsMargins()
        available = width - margins.left() - margins.right()
        lines, line, used = [], [], 0
        for item in self._visible():
            item_width = self._width_to_fit(item)
            if line and used + self._gap + item_width > available:
                lines.append((line, used))
                line, used = [], 0
            used = item_width if not line else used + self._gap + item_width
            line.append(item)
        if line:
            lines.append((line, used))
        return lines

    def _arrange(self, rect, apply):
        margins = self.contentsMargins()
        area = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        y = area.top()
        lines = self.lines(rect.width())
        for line, used in lines:
            height = max(self._hint(item).height() for item in line)
            widths = {id(item): self._width_to_fit(item) for item in line}
            spare = max(0, area.width() - used)
            for item in line:  # o que sobra na linha vai para os campos que se esticam, até o preferido deles
                if spare and self._stretches(item):
                    grow = min(spare, self._hint(item).width() - widths[id(item)])
                    if grow > 0:
                        widths[id(item)] += grow
                        spare -= grow
            x = area.left() + (spare if self._right else spare // 2 if self._center else 0)
            for item in line:
                hint = self._hint(item)
                width = widths[id(item)]
                if apply:
                    shown = min(width, max(area.width(), item.minimumSize().width()))
                    item.setGeometry(QRect(QPoint(x, y + (height - hint.height()) // 2), QSize(shown, hint.height())))
                x += width + self._gap
            y += height + self._gap
        used_height = (y - self._gap - area.top()) if lines else 0
        return used_height + margins.top() + margins.bottom()


def invalidate_layout(layout):
    """Esquece as medidas guardadas deste layout e dos que estão dentro dele. Depois de trocar o texto ou o estilo de
    um botão, o Qt só refaz na hora as do layout de cima; as de dentro (uma coluna dentro da linha) ficam velhas até o
    próximo ciclo de eventos, e minimumSize() mediria os textos antigos."""
    layout.invalidate()
    for index in range(layout.count()):
        inner = layout.itemAt(index).layout()
        if inner is not None:
            invalidate_layout(inner)


def flow_widget(widgets, spacing=6, alignment=Qt.AlignRight):
    """Um QWidget com os widgets num FlowLayout (botões de uma barra que quebram de linha quando não cabem)."""
    holder = QWidget()
    layout = FlowLayout(holder, spacing, alignment)
    for widget in widgets:
        layout.addWidget(widget)
    holder.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
    return holder


class ResponsiveRow(QWidget):
    """A dica (ou um título) à esquerda e os controles à direita na mesma linha, quando a dica ganha pelo menos
    lead_min pixels; senão, a dica ocupa a largura toda e os controles descem para a linha de baixo, encostados à
    direita (e quebram de linha, se forem um FlowLayout).

    Sem lead_min, a dica precisa da largura do próprio texto (um título que não pode ser cortado)."""

    def __init__(self, lead, controls, lead_min=None, spacing=10, parent=None):
        super().__init__(parent)
        self.lead, self.controls, self.lead_min = lead, controls, lead_min
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(spacing)
        self.grid.setVerticalSpacing(8)
        self.grid.setColumnStretch(0, 1)
        self.stacked = None
        self._place(False)

    def needed_width(self):
        """Largura para a dica e os controles caberem lado a lado (só os controles, se a dica estiver escondida)."""
        if self.lead.isHidden():
            return self.controls.sizeHint().width()
        lead = self.lead_min if self.lead_min is not None else self.lead.sizeHint().width()
        return lead + self.grid.horizontalSpacing() + self.controls.sizeHint().width()

    def height_with_lead(self, width):
        """Altura que a linha teria nesta largura com a dica à mostra (para saber quanto custa mostrar uma dica
        escondida). Segue a mesma regra de refit: lado a lado quando cabe, senão a dica em cima."""

        def height(widget, wide):
            value = widget.heightForWidth(max(1, wide))
            return value if value >= 0 else widget.sizeHint().height()

        controls = self.controls.sizeHint().width()
        lead_min = self.lead_min if self.lead_min is not None else self.lead.sizeHint().width()
        if width >= lead_min + self.grid.horizontalSpacing() + controls:
            return max(
                height(self.lead, width - self.grid.horizontalSpacing() - controls), height(self.controls, controls)
            )
        return height(self.lead, width) + self.grid.verticalSpacing() + height(self.controls, min(width, controls))

    def refit(self):
        self._place(self.width() < self.needed_width())

    def _place(self, stacked):
        if stacked == self.stacked:
            return
        self.stacked = stacked
        self.grid.removeWidget(self.lead)
        self.grid.removeWidget(self.controls)
        if stacked:
            self.grid.addWidget(self.lead, 0, 0, 1, 2)
            self.grid.addWidget(self.controls, 1, 0, 1, 2, Qt.AlignRight)
        else:
            self.grid.addWidget(self.lead, 0, 0, Qt.AlignVCenter)
            self.grid.addWidget(self.controls, 0, 1, Qt.AlignRight | Qt.AlignVCenter)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.refit()

    def event(self, event):
        # Um botão que aparece, some ou troca de texto muda a largura dos controles: confere de novo onde eles cabem.
        if event.type() == QEvent.LayoutRequest:
            self.refit()
        return super().event(event)
