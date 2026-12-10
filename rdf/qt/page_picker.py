"""Escolha de páginas por miniaturas, ligada ao campo de texto da ferramenta ("1-3, 5, 8-").

Dois jeitos de usar:
- "select" (Remover e Extrair páginas): clicar numa miniatura marca ou desmarca a página; o campo de páginas é
  preenchido sozinho. Digitar no campo também marca as miniaturas.
- "order" (Organizar páginas): arrastar as miniaturas (ou usar os botões ← →) muda a ordem; Delete tira a página.
  O campo recebe a nova ordem ("3, 1-2, 4-6").
- "rotate" (Girar PDF): ↺ e ↻ giram as páginas escolhidas (nenhuma escolhida: todas; duplo clique gira uma), e a
  miniatura já aparece girada. Cada página pode ter o seu giro (turnsChanged leva o giro de cada uma).
- "split" (Dividir PDF): clicar numa página faz uma parte nova começar nela; cada parte tem uma cor e vira um
  arquivo. O campo recebe os intervalos ("1-3, 4-6, 7-9").

As miniaturas são desenhadas em segundo plano (rdf.qt.thumbnails), com o número da página por cima. Elas têm quatro
tamanhos (as lupas na barra, ou Ctrl + roda do mouse sobre elas), e o escolhido fica guardado nas preferências.
"""

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QKeySequence, QPainter, QPen, QPixmap, QShortcut, QTransform
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rdf.core import settings
from rdf.pdftools.pages import PageRangeError, format_page_ranges, parse_page_groups, parse_page_ranges
from rdf.qt import icons, theme
from rdf.qt.layouts import ResponsiveRow, flow_widget
from rdf.qt.theme import COLORS, FONT_FAMILY
from rdf.qt.thumbnails import ThumbnailLoader

# Cada tamanho cabe uma página A4 em pé; deitada fica mais baixa, centrada. O primeiro é o de sempre.
THUMB_SIZES = (QSize(104, 140), QSize(148, 200), QSize(204, 276), QSize(290, 392))
THUMB = THUMB_SIZES[0]
CELL_EXTRA = QSize(20, 24)  # a célula da grade: a miniatura e a folga em volta (seleção, espaço entre elas)
CELL = THUMB + CELL_EXTRA
MAX_PAGES = 2000  # acima disso a grade fica pesada demais: o campo de texto continua valendo
BIG_DOCUMENT = 400  # acima disso, só os dois tamanhos menores (miniaturas grandes de tantas páginas pesam na memória)
RENDER_MIN = QSize(THUMB.width() * 2, THUMB.height() * 2)  # o tamanho menor é desenhado em dobro (nítido com escala)
PAGE_ROLE = Qt.UserRole
# Uma cor por parte do Dividir (fortes o bastante para o número branco, nos dois temas); depois da última, repete.
PART_COLORS = ('#0f766e', '#b45309', '#7c3aed', '#be123c', '#1d4ed8', '#4d7c0f')

if len(THUMB_SIZES) != settings.THUMB_SIZES:  # pragma: no cover - aviso para quem mudar um e esquecer o outro
    raise RuntimeError('settings.THUMB_SIZES precisa ser igual ao número de tamanhos de miniatura')


def _badge(image, number, removed=False, size=THUMB, turn=0, pill=None, starts_part=False):
    """A miniatura num quadro do tamanho certo, com o número da página num selo embaixo.

    turn: giro em graus (a miniatura aparece como vai ficar); pill: cor do selo (a cor da parte, no Dividir);
    starts_part: uma barra na cor da parte, à esquerda, marca a página onde a parte começa."""
    canvas = QPixmap(size.width(), size.height())
    canvas.fill(Qt.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    if image is not None and not image.isNull() and turn % 360:
        image = image.transformed(QTransform().rotate(turn % 360), Qt.SmoothTransformation)
    if image is not None and not image.isNull():
        scaled = image.scaled(size.width() - 4, size.height() - 4, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        x = (size.width() - scaled.width()) / 2
        y = (size.height() - scaled.height()) / 2
        painter.setPen(QPen(QColor(COLORS['line_strong']), 1))
        painter.drawRect(QRectF(x - 0.5, y - 0.5, scaled.width() + 1, scaled.height() + 1))
        painter.drawImage(int(x), int(y), scaled)
    else:  # ainda desenhando
        painter.setPen(QPen(QColor(COLORS['line_strong']), 1, Qt.DashLine))
        painter.setBrush(QColor(COLORS['surface']))
        painter.drawRoundedRect(QRectF(8, 4, size.width() - 16, size.height() - 8), 4, 4)
    label = str(number)
    font = QFont(FONT_FAMILY)
    font.setBold(True)
    font.setPixelSize(12 if size.width() < 200 else 14)
    painter.setFont(font)
    width = painter.fontMetrics().horizontalAdvance(label) + 14
    pill_height = painter.fontMetrics().height() + 4
    pill_rect = QRectF((size.width() - width) / 2, size.height() - pill_height - 4, width, pill_height)
    color = QColor(pill or (COLORS['danger'] if removed else COLORS['ink']))
    if starts_part:
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(QRectF(0, 2, 5, size.height() - 4), 2.5, 2.5)
    painter.setPen(Qt.NoPen)
    painter.setBrush(color)
    painter.drawRoundedRect(pill_rect, pill_height / 2, pill_height / 2)
    painter.setPen(QColor('#ffffff') if pill else QColor(COLORS['surface']))
    painter.drawText(pill_rect, Qt.AlignCenter, label)
    painter.end()
    return canvas


class _Grid(QListWidget):
    """Grade de miniaturas que se reordena arrastando (em modo lista, com quebra: arrastar troca a ordem)."""

    reordered = Signal()

    def dropEvent(self, event):
        super().dropEvent(event)
        self.reordered.emit()


class PagePicker(QWidget):
    """Miniaturas das páginas de um PDF. changed(texto) leva a escolha para o campo da ferramenta."""

    changed = Signal(str)
    turnsChanged = Signal(
        object
    )  # Girar (dict; o Signal(dict) do Qt não aceita chaves numéricas): {página: graus} das páginas giradas nas miniaturas

    def __init__(self, mode='select', hint='', parent=None, marks_removal=False):
        super().__init__(parent)
        self.mode = mode
        self.turns = {}  # Girar: página -> giro em graus (só as giradas)
        self.part_of = {}  # Dividir: página -> número da parte (sem entrada: a página fica de fora)
        self.marks_removal = marks_removal  # Remover páginas: as escolhidas ganham o selo vermelho
        self._marked = set()
        self.path = None
        self.total = 0
        self.images = {}  # página -> QImage já desenhada
        self._syncing = False
        self.level = settings.current().get('thumb_size')  # tamanho das miniaturas (índice de THUMB_SIZES)
        self.rendered = QSize(RENDER_MIN)  # tamanho com que as miniaturas estão sendo desenhadas
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.caption = QLabel(hint or self._default_hint())
        self.caption.setObjectName('hint')
        self.caption.setWordWrap(True)
        self.buttons = {}
        if mode == 'select':
            entries = (('all', 'Todas'), ('none', 'Nenhuma'), ('odd', 'Ímpares'), ('even', 'Pares'))
        elif mode == 'rotate':
            entries = (('turn_left', '↺'), ('turn_right', '↻'), ('all', 'Todas'), ('reset', 'Restaurar'))
        elif mode == 'split':
            entries = (('each', 'Uma por página'), ('reset', 'Sem cortes'))
        else:
            entries = (('left', '←'), ('right', '→'), ('reverse', 'Inverter'), ('reset', 'Restaurar'))
        for key, text in entries:
            button = QPushButton(text)
            button.setProperty('size', 'small')
            button.clicked.connect(lambda _checked=False, value=key: self.act(value))
            button.setMinimumWidth(button.sizeHint().width())  # nunca menor que o texto
            self.buttons[key] = button
        if mode == 'order':
            self.buttons['left'].setAccessibleName('Mover as páginas escolhidas para trás')
            self.buttons['right'].setAccessibleName('Mover as páginas escolhidas para a frente')
            self.buttons['left'].setToolTip('Mover para trás')
            self.buttons['right'].setToolTip('Mover para a frente')
        if mode == 'rotate':
            for key, text in (('turn_left', 'Girar para a esquerda'), ('turn_right', 'Girar para a direita')):
                self.buttons[key].setToolTip(f'{text} as páginas escolhidas (nenhuma escolhida: todas)')
                self.buttons[key].setAccessibleName(text)
            self.buttons['reset'].setToolTip('Desfazer os giros das miniaturas')
        if mode == 'split':
            self.buttons['each'].setToolTip('Cada página vira um arquivo')
            self.buttons['reset'].setToolTip('Tirar os cortes: o PDF inteiro numa parte só')
        self.smaller_button = QPushButton('')
        self.bigger_button = QPushButton('')
        for button, name, text, step in (
            (self.smaller_button, 'zoom-out', 'Miniaturas menores', -1),
            (self.bigger_button, 'zoom-in', 'Miniaturas maiores', 1),
        ):
            button.setProperty('size', 'small')
            icons.set_themed_icon(button, name, 'ink', 16)
            button.setToolTip(f'{text} (Ctrl + roda do mouse sobre as páginas)')
            button.setAccessibleName(text)
            button.clicked.connect(lambda _checked=False, value=step: self.set_level(self.level + value))
        sizes = QWidget()
        sizes_row = QHBoxLayout(sizes)
        sizes_row.setContentsMargins(0, 0, 0, 0)
        sizes_row.setSpacing(4)
        sizes_row.addWidget(self.smaller_button)
        sizes_row.addWidget(self.bigger_button)
        # Os botões quebram de linha quando não cabem, e a dica sobe para a própria linha quando não sobra espaço para
        # ela ao lado (numa janela estreita, ela virava uma coluna de uma palavra por linha).
        self.controls = flow_widget([*self.buttons.values(), sizes], spacing=6)
        self.head = ResponsiveRow(self.caption, self.controls, lead_min=240)
        layout.addWidget(self.head)
        self._caption_hidden_at = None  # tamanho da tela quando a dica saiu por falta de altura (veja fit_caption)

        self.grid = _Grid()
        self.grid.setObjectName('thumbs')
        self.grid.setAccessibleName('Miniaturas das páginas')
        self.grid.setAccessibleDescription(self.caption.text())
        self.grid.setViewMode(QListView.ListMode)
        self.grid.setFlow(QListView.LeftToRight)
        self.grid.setWrapping(True)
        self.grid.setResizeMode(QListView.Adjust)
        self.grid.setIconSize(self.thumb)
        self.grid.setGridSize(self.thumb + CELL_EXTRA)
        self.grid.setUniformItemSizes(True)
        self.grid.setSpacing(4)
        if mode == 'select':
            self.grid.setSelectionMode(QAbstractItemView.MultiSelection)
            self.grid.setMovement(QListView.Static)
        elif mode == 'rotate':
            self.grid.setSelectionMode(QAbstractItemView.ExtendedSelection)
            self.grid.setMovement(QListView.Static)
            self.grid.itemDoubleClicked.connect(lambda item: self.turn([item.data(PAGE_ROLE)], 90))
        elif mode == 'split':
            self.grid.setSelectionMode(QAbstractItemView.NoSelection)
            self.grid.setMovement(QListView.Static)
            self.grid.itemClicked.connect(lambda item: self.toggle_cut(item.data(PAGE_ROLE)))
        else:
            self.grid.setSelectionMode(QAbstractItemView.ExtendedSelection)
            self.grid.setDragDropMode(QAbstractItemView.InternalMove)
            self.grid.setDefaultDropAction(Qt.MoveAction)
            self.grid.setMovement(QListView.Snap)
            self.grid.reordered.connect(self._emit)
            shortcut = QShortcut(QKeySequence(Qt.Key_Delete), self.grid, activated=self.remove_selected)
            shortcut.setContext(Qt.WidgetShortcut)
        select_all = QShortcut(QKeySequence.SelectAll, self.grid, activated=lambda: self.act('all'))
        select_all.setContext(Qt.WidgetShortcut)
        self.grid.itemSelectionChanged.connect(self._on_selection)
        self.grid.viewport().installEventFilter(self)  # Ctrl + roda do mouse muda o tamanho das miniaturas
        layout.addWidget(self.grid, 1)
        self.message = QLabel('')
        self.message.setObjectName('hint')
        self.message.hide()
        layout.addWidget(self.message)

        self._by_page = {}  # página -> miniaturas dela (para achar a certa sem percorrer a grade toda)
        self.loader = ThumbnailLoader(self)
        self.loader.ready.connect(self._on_image)
        theme.manager().changed.connect(self.repaint_badges)
        self.loader.failed.connect(lambda _path, reason: self.show_message(f'Miniaturas indisponíveis: {reason}'))
        self._update_size_buttons()

    def fit_caption(self):
        """A dica fica em cima das miniaturas enquanto sobra altura para uma fileira inteira delas (no tamanho menor).
        Quando não sobra, ela sai e vira a dica do mouse da grade: na janela mínima, a dica e os botões deixavam a grade
        mais baixa que uma miniatura, e nenhuma página aparecia inteira."""
        room = self.grid.viewport().height()
        if not self.caption.isHidden():
            if room < CELL.height():
                self._caption_hidden_at = self.size()
                self._show_caption(False)
            return
        if self.size() == self._caption_hidden_at:
            return  # nada mudou desde que ela saiu: mostrar de novo faria a tela ir e voltar sem parar
        cost = self.head.height_with_lead(self.head.width()) - self.head.height()
        if room - cost >= CELL.height():
            self._show_caption(True)

    def _show_caption(self, show):
        self.caption.setVisible(show)
        self.grid.setToolTip('' if show else self.caption.text())

    def _default_hint(self):
        if self.mode == 'order':
            return 'Arraste as páginas para mudar a ordem (Delete tira a página).'
        if self.mode == 'rotate':
            return 'Escolha as páginas e gire com ↺ ↻ (sem escolher nenhuma, gira todas; duplo clique gira uma).'
        if self.mode == 'split':
            return 'Clique na página onde começa cada parte: cada cor vira um arquivo.'
        return 'Clique nas páginas para escolher (Ctrl+A marca todas).'

    # ---- tamanho das miniaturas ----------------------------------------------------------
    @property
    def thumb(self):
        return THUMB_SIZES[self.level]

    def max_level(self):
        """PDF muito grande: só os tamanhos menores (cada miniatura grande ocupa memória)."""
        return 1 if self.total > BIG_DOCUMENT else len(THUMB_SIZES) - 1

    def set_level(self, level):
        """Muda o tamanho das miniaturas (e guarda a escolha). Redesenha as páginas maiores se precisar."""
        level = max(0, min(self.max_level(), int(level)))
        if level == self.level:
            return
        self.level = level
        settings.current().set('thumb_size', level)
        self.grid.setIconSize(self.thumb)
        self.grid.setGridSize(self.thumb + CELL_EXTRA)
        self.repaint_badges()
        self._update_size_buttons()
        wanted = self._render_size()
        if self.path and self.total and wanted.width() > self.rendered.width():
            self.rendered = wanted
            self.loader.request(self.path, range(self.total), wanted.width(), wanted.height())

    def _render_size(self):
        """Tamanho em que desenhar as miniaturas: nítido na escala da tela, nunca menor que o dobro do menor."""
        ratio = max(1.0, self.devicePixelRatioF())
        size = QSize(round(self.thumb.width() * ratio), round(self.thumb.height() * ratio))
        return size.expandedTo(RENDER_MIN)

    def _update_size_buttons(self):
        self.smaller_button.setEnabled(self.level > 0)
        self.bigger_button.setEnabled(self.level < self.max_level())

    def eventFilter(self, watched, event):
        if watched is self.grid.viewport() and event.type() == QEvent.Resize:
            self.fit_caption()
        if watched is self.grid.viewport() and event.type() == QEvent.Wheel and event.modifiers() & Qt.ControlModifier:
            steps = event.angleDelta().y()
            if steps:
                self.set_level(self.level + (1 if steps > 0 else -1))
            return True
        return super().eventFilter(watched, event)

    # ---- conteúdo ------------------------------------------------------------------------
    def load(self, path, total):
        """Mostra as páginas de path (total de páginas já conhecido). Desenha as miniaturas em segundo plano."""
        self.path, self.total = str(path), int(total)
        self.images = {}
        self._marked = set()
        self.turns, self.part_of = {}, {}  # quem usa a tela põe de novo, a partir das opções
        self.show_message('')
        if self.level > self.max_level():  # PDF grande depois de um pequeno com miniaturas grandes
            self.level = self.max_level()
            self.grid.setIconSize(self.thumb)
            self.grid.setGridSize(self.thumb + CELL_EXTRA)
        self._update_size_buttons()
        self._syncing = True
        try:
            self.grid.clear()
            if self.total > MAX_PAGES:
                self.show_message(f'O PDF tem {self.total} páginas: use o campo de texto para escolher.')
                self.loader.cancel()
                return
            for index in range(self.total):
                self.grid.addItem(self._make_item(index))
        finally:
            self._syncing = False
        self._reindex()
        self.rendered = self._render_size()
        self.loader.request(self.path, range(self.total), self.rendered.width(), self.rendered.height())

    def clear(self, message=''):
        self.loader.cancel()
        self.path, self.total, self.images = None, 0, {}
        self._marked = set()
        self.turns, self.part_of = {}, {}
        self._syncing = True
        try:
            self.grid.clear()
        finally:
            self._syncing = False
        self._by_page = {}
        self.show_message(message)
        self._update_size_buttons()

    def show_message(self, text):
        self.message.setText(text)
        self.message.setVisible(bool(text))

    def _make_item(self, index):
        item = QListWidgetItem()
        item.setData(PAGE_ROLE, index)
        item.setIcon(self._icon(index))
        item.setToolTip(f'Página {index + 1}')
        item.setSizeHint(self.thumb + CELL_EXTRA)
        flags = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if self.mode == 'order':
            flags |= Qt.ItemIsDragEnabled  # sem ItemIsDropEnabled: soltar entre páginas, nunca "dentro" de uma
        item.setFlags(flags)
        return item

    def items(self):
        return [self.grid.item(row) for row in range(self.grid.count())]

    def _reindex(self):
        self._by_page = {}
        for item in self.items():
            self._by_page.setdefault(item.data(PAGE_ROLE), []).append(item)

    def _on_image(self, path, index, image):
        if path != self.path:
            return
        self.images[index] = QImage(image)
        icon = self._icon(index)
        for item in self._by_page.get(index, ()):
            item.setIcon(icon)

    def _icon(self, index, marked=None):
        """A miniatura da página como ela vai ficar: marcada para sair, girada ou na cor da parte."""
        marked = self._marked if marked is None else marked
        part = self.part_of.get(index)
        pill = None
        if self.mode == 'split':
            pill = PART_COLORS[part % len(PART_COLORS)] if part is not None else COLORS['faint']
        starts = self.mode == 'split' and part is not None and index > 0 and self.part_of.get(index - 1) != part
        return QIcon(
            _badge(
                self.images.get(index),
                index + 1,
                index in marked,
                self.thumb,
                turn=self.turns.get(index, 0),
                pill=pill,
                starts_part=starts,
            )
        )

    def repaint_badges(self, *_args):
        """O tema (ou o tamanho) mudou: as miniaturas e os números são redesenhados."""
        for item in self.items():
            index = item.data(PAGE_ROLE)
            item.setIcon(self._icon(index))
            item.setSizeHint(self.thumb + CELL_EXTRA)

    # ---- escolha -------------------------------------------------------------------------
    def selected_pages(self):
        return sorted(item.data(PAGE_ROLE) for item in self.grid.selectedItems())

    def order(self):
        return [item.data(PAGE_ROLE) for item in self.items()]

    def text(self):
        if self.mode == 'order':
            return format_page_ranges(self.order(), keep_order=True)
        if self.mode == 'split':
            return ', '.join(format_page_ranges(pages) for pages in self.parts())
        return format_page_ranges(self.selected_pages())

    def _emit(self):
        if not self._syncing and self.total:
            self.changed.emit(self.text())

    def _on_selection(self):
        if self.mode != 'select':
            return
        if self.marks_removal:
            self._update_marks()
        self._emit()

    def _update_marks(self):
        """Pinta de vermelho o número das páginas escolhidas (só as que mudaram, para não redesenhar tudo)."""
        marked = set(self.selected_pages())
        for item in self.items():
            index = item.data(PAGE_ROLE)
            if (index in marked) != (index in self._marked):
                item.setIcon(self._icon(index, marked))
        self._marked = marked

    def set_from_text(self, text):
        """O usuário digitou no campo: marca (ou reordena) as miniaturas, se o texto for válido. True se aplicou."""
        if not self.total or self.total > MAX_PAGES or self.mode == 'rotate':
            return False
        if self.mode == 'split':
            try:
                groups = parse_page_groups(text, self.total)
            except PageRangeError:
                return False
            self.show_groups(groups)
            return True
        try:
            pages = parse_page_ranges(text, self.total, allow_duplicates=self.mode == 'order') if text.strip() else []
        except PageRangeError:
            return False
        self._syncing = True
        try:
            if self.mode == 'select':
                wanted = set(pages)
                for item in self.items():
                    item.setSelected(item.data(PAGE_ROLE) in wanted)
            elif pages and pages != self.order():
                self.grid.clear()
                for index in pages:
                    self.grid.addItem(self._make_item(index))
                self._reindex()
        finally:
            self._syncing = False
        if self.marks_removal:
            self._update_marks()
        return True

    def act(self, action):
        """Botões da barra: Todas, Nenhuma, Ímpares, Pares (escolha) ou ←, →, Inverter, Restaurar (ordem)."""
        if not self.total:
            return
        if self.mode == 'rotate' and action in ('turn_left', 'turn_right', 'reset'):
            if action == 'reset':
                self.set_turns({})
                self.turnsChanged.emit({})
            else:
                self.turn(self.selected_pages() or range(self.total), -90 if action == 'turn_left' else 90)
            return
        if self.mode == 'split' and action in ('each', 'reset'):
            self._set_parts([[index] for index in range(self.total)] if action == 'each' else [range(self.total)])
            self._emit()
            return
        self._syncing = True
        try:
            if action in ('all', 'none', 'odd', 'even'):
                for item in self.items():
                    number = item.data(PAGE_ROLE) + 1
                    item.setSelected(
                        action == 'all'
                        or (action == 'odd' and number % 2 == 1)
                        or (action == 'even' and number % 2 == 0)
                    )
            elif action == 'reverse':
                self._rebuild(list(reversed(self.order())))
            elif action == 'reset':
                self._rebuild(list(range(self.total)))
            elif action in ('left', 'right'):
                self._move_selected(-1 if action == 'left' else 1)
        finally:
            self._syncing = False
        if self.marks_removal:
            self._update_marks()
        self._emit()

    # ---- Girar ---------------------------------------------------------------------------
    def turn(self, pages, degrees):
        """Gira estas páginas (soma ao giro que já tinham) e avisa a tela."""
        for index in pages:
            angle = (self.turns.get(index, 0) + degrees) % 360
            if angle:
                self.turns[index] = angle
            else:
                self.turns.pop(index, None)
        self._repaint(pages)
        self.turnsChanged.emit(dict(self.turns))

    def set_turns(self, turns):
        """Os giros vindos das opções (sem avisar de volta)."""
        old = set(self.turns) | set(turns)
        self.turns = {index: angle % 360 for index, angle in turns.items() if angle % 360}
        self._repaint(old)

    def _repaint(self, pages):
        for index in pages:
            for item in self._by_page.get(index, ()):
                item.setIcon(self._icon(index))

    # ---- Dividir -------------------------------------------------------------------------
    def parts(self):
        """As páginas de cada parte, na ordem das partes."""
        grouped = {}
        for index in range(self.total):
            if index in self.part_of:
                grouped.setdefault(self.part_of[index], []).append(index)
        return [grouped[key] for key in sorted(grouped)]

    def show_groups(self, groups):
        """Mostra as partes (listas de páginas) nas cores, sem avisar a tela: vindas do campo ou das opções."""
        self._set_parts(groups)

    def _set_parts(self, groups):
        self.part_of = {}
        for number, pages in enumerate(groups):
            for index in pages:
                self.part_of.setdefault(index, number)
        self._repaint(range(self.total))  # a cor e a barra de começo de parte dependem das vizinhas

    def starts(self):
        """As páginas onde uma parte começa (fora a primeira)."""
        return [index for index in range(1, self.total) if self.part_of.get(index) != self.part_of.get(index - 1)]

    def toggle_cut(self, index):
        """Clique numa página: uma parte nova começa nela (ou, se já começava, junta com a anterior)."""
        if not self.total or index <= 0:
            return
        cuts = set(self.starts()) if len(self.part_of) == self.total else set()
        cuts ^= {index}
        bounds = [0, *sorted(cuts), self.total]
        self._set_parts([range(start, end) for start, end in zip(bounds, bounds[1:])])
        self._emit()

    def _rebuild(self, order, selected=()):
        self.grid.clear()
        for position, index in enumerate(order):
            item = self._make_item(index)
            self.grid.addItem(item)
            item.setSelected(position in selected)
        self._reindex()

    def _move_selected(self, step):
        rows = sorted(self.grid.row(item) for item in self.grid.selectedItems())
        if not rows or (step < 0 and rows[0] == 0) or (step > 0 and rows[-1] == self.grid.count() - 1):
            return
        order = self.order()
        for row in rows if step < 0 else reversed(rows):
            order[row], order[row + step] = order[row + step], order[row]
        self._rebuild(order, {row + step for row in rows})

    def remove_selected(self):
        """Tira as páginas escolhidas da nova ordem (Organizar: páginas fora da lista são descartadas)."""
        rows = {self.grid.row(item) for item in self.grid.selectedItems()}
        if not rows or len(rows) >= self.grid.count():
            return
        self._syncing = True
        try:
            self._rebuild([index for row, index in enumerate(self.order()) if row not in rows])
        finally:
            self._syncing = False
        self._emit()
