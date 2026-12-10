"""Montagem da tela padrão das ferramentas de PDF e o ajuste dela ao tamanho da janela (densidade).

Aqui só se criam e arrumam os widgets: os cartões de arquivos e de opções, os campos de cada opção e a barra de
botões. O comportamento (arquivos, prévia, execução) fica em rdf.qt.tool_page, cuja ToolPage herda de ToolPageUi.
"""

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QTreeWidget,
    QVBoxLayout,
    QWidget,
)

from rdf.pdftools import jobs
from rdf.qt import icons
from rdf.qt.area_picker import AreaPicker
from rdf.qt.crop_picker import CropPicker
from rdf.qt.layouts import FlowLayout
from rdf.qt.live_preview import LivePreview
from rdf.qt.page_picker import PagePicker
from rdf.qt.widgets import BackButton, DropIcon, SmoothScrollArea, SpinBox, ToolTile

PREVIEW_SIZE = (230, 300)  # o menor tamanho da prévia; numa janela grande ela cresce com a lista (até 40% do cartão)
PREVIEW_MAX_HEIGHT = 640
OPTIONS_WIDTH = 380
OPTIONS_NARROW = 300
NARROW_BELOW = 960  # abaixo desta largura a prévia some e as opções ficam mais estreitas
SHORT_BELOW = 640  # abaixo desta altura a descrição da ferramenta some e a lista baixa mostra uma linha só
PICKER_HINTS = {
    'remove': 'Clique nas páginas que serão removidas (Ctrl+A marca todas).',
    'extract': 'Clique nas páginas que vão para o novo PDF (Ctrl+A marca todas).',
}


def make_card():
    card = QFrame()
    card.setObjectName('card')
    return card


def small_button(text):
    button = QPushButton(text)
    button.setProperty('size', 'small')
    return button


class _OrderedTree(QTreeWidget):
    """Lista de arquivos que se reordena arrastando (Unir, Imagem para PDF). Arquivos vindos de fora (Explorer)
    continuam indo para a tela, que os adiciona."""

    reordered = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDropIndicatorShown(True)

    def dragEnterEvent(self, event):
        if event.source() is self:
            super().dragEnterEvent(event)
        else:
            event.ignore()  # arquivos do Explorer: quem trata é a tela

    def dragMoveEvent(self, event):
        if event.source() is self:
            super().dragMoveEvent(event)
        else:
            event.ignore()

    def dropEvent(self, event):
        if event.source() is not self:
            event.ignore()
            return
        super().dropEvent(event)
        self.reordered.emit()


class ToolPageUi:
    """Montagem e densidade da ToolPage. Mixin: usa os atributos e os métodos que ela define."""

    # ---- montagem ------------------------------------------------------------------------
    def _build_files_card(self):
        card = make_card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 18)
        layout.setSpacing(14)
        layout.addLayout(self._build_header())
        self.files_stack = QStackedWidget()
        layout.addWidget(self.files_stack)
        self.files_stack.addWidget(self._build_empty())
        self.files_stack.addWidget(self._build_listing())
        return card

    def _build_header(self):
        """Topo da tela: Voltar, o ícone e o nome da ferramenta (fica sempre à vista, com ou sem arquivos)."""
        tool = self.tool
        row = QHBoxLayout()
        row.setSpacing(12)
        self.back_button = BackButton()
        self.back_button.clicked.connect(self.backRequested)
        row.addWidget(self.back_button, 0, Qt.AlignVCenter)
        divider = QFrame()
        divider.setObjectName('vline')
        divider.setFixedSize(1, 28)
        row.addWidget(divider, 0, Qt.AlignVCenter)
        self.header_tile = ToolTile(tool, 38, solid=False)
        row.addWidget(self.header_tile, 0, Qt.AlignVCenter)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        self.title_label = QLabel(tool.title)
        self.title_label.setObjectName('cardTitle')
        self.title_label.setAccessibleName(f'Ferramenta: {tool.title}')
        self.title_label.setToolTip(tool.description)  # a descrição continua a um passar de mouse na janela baixa
        self.lead_label = QLabel(tool.description)
        self.lead_label.setObjectName('hint')
        self.lead_label.setWordWrap(True)
        texts.addWidget(self.title_label)
        texts.addWidget(self.lead_label)
        row.addLayout(texts, 1)
        return row

    def _build_empty(self):
        tool = self.tool
        self.dropzone = QFrame()
        self.dropzone.setObjectName('dropzone')
        # Sem alinhar o layout inteiro (setAlignment): isso encolhia os textos à largura "sugerida" e os com quebra de
        # linha ficavam numa coluna estreita ou um por cima do outro. Os textos ocupam a largura toda, centralizados.
        layout = QVBoxLayout(self.dropzone)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(6)
        layout.addStretch(1)
        self.drop_icon = DropIcon()
        layout.addWidget(self.drop_icon, 0, Qt.AlignHCenter)
        layout.addSpacing(10)
        drop = QLabel(f'Arraste {self.kind_label} aqui')
        drop.setObjectName('cardTitle')
        layout.addWidget(drop, 0, Qt.AlignHCenter)
        or_label = QLabel('ou')
        or_label.setObjectName('hint')
        layout.addWidget(or_label, 0, Qt.AlignHCenter)
        singular = self.kind_label if tool.multiple else self.kind_label[:-1]
        self.pick_button = QPushButton(f'Selecionar {singular}')
        self.pick_button.setProperty('variant', 'primary')
        self.pick_button.setMinimumWidth(190)
        self.pick_button.setToolTip('Atalho: Ctrl+O')
        self.pick_button.clicked.connect(self.add_dialog)
        layout.addWidget(self.pick_button, 0, Qt.AlignHCenter)
        hint = QLabel(
            'Você pode escolher vários arquivos de uma vez.'
            if tool.multiple
            else 'Esta ferramenta trabalha com um arquivo por vez.'
        )
        if tool.any_format and tool.inputs == 'pdf':
            hint.setText(hint.text() + '\nAceita PDF, imagens, textos, HTML e documentos do Word, Excel e PowerPoint.')
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignCenter)
        hint.setObjectName('hint')
        layout.addWidget(hint)
        layout.addStretch(1)
        return self.dropzone

    def _build_listing(self):
        tool = self.tool
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.counter = QLabel('')
        self.counter.setObjectName('cardTitle')
        self.bar_buttons = QWidget()
        # Os botões quebram de linha quando nem embaixo do contador cabem (Unir PDF numa janela de 780 px: seis
        # botões numa fileira só ficavam uns por cima dos outros).
        buttons = FlowLayout(self.bar_buttons, 8, Qt.AlignRight)
        self.add_button = small_button('')
        self.add_button.setToolTip('Atalho: Ctrl+O')
        self.add_button.clicked.connect(self.add_dialog)
        icons.set_themed_icon(self.add_button, 'add', 'ink', 16)
        buttons.addWidget(self.add_button)
        if tool.mode == 'combine' or tool.ordered:
            self.up_button, self.down_button = small_button(''), small_button('')
            icons.set_themed_icon(self.up_button, 'up', 'ink', 16)
            icons.set_themed_icon(self.down_button, 'down', 'ink', 16)
            self.up_button.setAccessibleName('Mover para cima')
            self.down_button.setAccessibleName('Mover para baixo')
            self.up_button.setToolTip('Mover para cima')
            self.down_button.setToolTip('Mover para baixo')
            self.up_button.clicked.connect(lambda: self.move(-1))
            self.down_button.clicked.connect(lambda: self.move(1))
            buttons.addWidget(self.up_button)
            buttons.addWidget(self.down_button)
            self.sort_button = small_button('A→Z')
            self.sort_button.setToolTip('Ordenar por nome ("folha 2" antes de "folha 10")')
            self.sort_button.setAccessibleName('Ordenar por nome')
            self.sort_button.clicked.connect(self.sort_by_name)
            buttons.addWidget(self.sort_button)
        self.remove_button = small_button('Remover')
        self.remove_button.setToolTip('Atalho: Delete')
        icons.set_themed_icon(self.remove_button, 'trash', 'ink', 16)
        self.remove_button.clicked.connect(self.remove_selected)
        self.clear_button = small_button('')
        self.clear_button.clicked.connect(self.clear_files)
        buttons.addWidget(self.remove_button)
        buttons.addWidget(self.clear_button)
        if not tool.multiple:
            # Com um arquivo só, "Remover" e "Limpar tudo" faziam a mesma coisa: fica um botão, que sempre funciona (o
            # "Remover" dependia de o arquivo estar selecionado na lista), e sobra altura para as páginas.
            self.remove_button.hide()
            icons.set_themed_icon(self.clear_button, 'trash', 'ink', 16)
            self.clear_button.setToolTip('Tirar o arquivo (atalho: Delete)')
        self.bar = QGridLayout()
        self.bar.setHorizontalSpacing(8)
        self.bar.setVerticalSpacing(8)
        self.bar.setColumnStretch(0, 1)
        layout.addLayout(self.bar)
        self.arrange_bar(narrow=False)

        body = QHBoxLayout()
        body.setSpacing(14)
        self.reorderable = tool.mode == 'combine' or tool.ordered
        self.tree = _OrderedTree() if self.reorderable else QTreeWidget()
        if self.reorderable:
            self.tree.reordered.connect(self.sync_order_from_tree)
            self.tree.setToolTip('Arraste os arquivos para mudar a ordem')
        self.show_kind = tool.any_format and tool.inputs == 'pdf'  # a lista mostra o tipo: PDF, Imagem, Word...
        labels = ['Arquivo'] + (['Tipo'] if self.show_kind else [])
        labels += ['Dimensões' if tool.inputs == 'image' else 'Páginas', 'Tamanho']
        self.tree.setColumnCount(len(labels))
        self.tree.setHeaderLabels(labels)
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.tree.setSortingEnabled(False)
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, header.ResizeMode.Stretch)
        for column in range(1, len(labels)):
            header.setSectionResizeMode(column, header.ResizeMode.ResizeToContents)
        self.tree.setAccessibleName('Arquivos escolhidos')
        self.tree.itemSelectionChanged.connect(self.on_select)
        # Delete tira arquivos só com a lista em foco. Valendo na tela inteira, ele roubava a tecla das miniaturas e
        # da tarja: na Tarja, apagar a área escolhida tirava o arquivo da lista, e no Organizar a página não saía.
        remove_key = QShortcut(QKeySequence(Qt.Key_Delete), self.tree, activated=self.remove_selected)
        remove_key.setContext(Qt.WidgetShortcut)
        # Miniaturas, corte e tarja ocupam o lugar da prévia: a lista dos arquivos fica baixa, com linhas inteiras.
        self.compact_tree = bool(tool.page_picker or tool.crop_picker or tool.area_picker or tool.live_preview)
        if tool.page_picker:
            # Uma página por miniatura ocupa o lugar da prévia: a lista do arquivo fica baixa, as páginas embaixo.
            column = QVBoxLayout()
            column.setSpacing(10)
            column.addWidget(self.tree)
            self.picker = PagePicker(
                tool.page_picker[0], PICKER_HINTS.get(tool.id, ''), marks_removal=tool.id == 'remove'
            )
            column.addWidget(self.picker, 1)
            body.addLayout(column, 1)
        elif tool.crop_picker:
            # A página grande, para escolher o corte com o mouse, ocupa o lugar da prévia pequena.
            column = QVBoxLayout()
            column.setSpacing(10)
            column.addWidget(self.tree)
            self.crop = CropPicker()
            column.addWidget(self.crop, 1)
            body.addLayout(column, 1)
        elif tool.area_picker:
            column = QVBoxLayout()
            column.setSpacing(10)
            column.addWidget(self.tree)
            self.areas = AreaPicker()
            column.addWidget(self.areas, 1)
            body.addLayout(column, 1)
        elif tool.live_preview:
            # A página grande com a marca d'água (ou o número) como vai sair, no lugar da prévia pequena.
            column = QVBoxLayout()
            column.setSpacing(10)
            column.addWidget(self.tree)
            self.live = LivePreview(tool.live_preview)
            self.live.positionChosen.connect(self._on_position_chosen)
            column.addWidget(self.live, 1)
            body.addLayout(column, 1)
        else:
            body.addWidget(self.tree, 1)

        self.preview_side = QWidget()
        side = QVBoxLayout(self.preview_side)
        side.setContentsMargins(0, 0, 0, 0)
        side.setSpacing(8)
        self.preview = QLabel()
        self.preview.setFixedSize(*PREVIEW_SIZE)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setObjectName('previewBox')
        self.preview_caption = QLabel('')
        self.preview_caption.setObjectName('hint')
        self.preview_caption.setAlignment(Qt.AlignCenter)
        self.preview_caption.setWordWrap(True)
        self.preview_caption.setMaximumWidth(PREVIEW_SIZE[0])
        side.addWidget(self.preview)
        side.addWidget(self.preview_caption)
        side.addStretch(1)
        body.addWidget(self.preview_side, 0, Qt.AlignTop)
        if self.has_big_page:
            self.preview_side.hide()  # as miniaturas (ou a página do corte) já mostram as páginas
        layout.addLayout(body, 1)
        self.fit_compact_tree()
        return page

    @property
    def has_big_page(self):
        """Miniaturas, corte, tarja ou prévia ao vivo: a tela já mostra as páginas, sem a prévia pequena."""
        return any(part is not None for part in (self.picker, self.crop, self.areas, self.live))

    def fit_compact_tree(self):
        """A lista baixa mostra linhas inteiras: uma (ferramenta de um arquivo só, ou um arquivo na lista) ou duas.
        Com uma altura fixa em pixels, a segunda linha aparecia cortada ao meio. Numa janela baixa, sem os títulos das
        colunas: a linha se explica sozinha ("folha.pdf  PDF  3  120 KB"), e a altura vai para as páginas."""
        if not self.compact_tree:
            return
        rows = min(2, max(1, len(self.files))) if self.tool.multiple and not self.short else 1
        if self.tree.topLevelItemCount():
            row = self.tree.sizeHintForRow(0)
        else:
            row = self.tree.fontMetrics().height() + 16  # o espaçamento das linhas no tema (7 px em cima e embaixo)
        self.tree.setHeaderHidden(self.short)
        header = 0 if self.short else self.tree.header().sizeHint().height()
        self.tree.setFixedHeight(header + rows * row + 2 * self.tree.frameWidth() + 2)

    def arrange_bar(self, narrow):
        """Textos dos botões: curtos na janela estreita. Onde a barra fica (ao lado do contador ou embaixo dele)
        depende de caber, não só da largura da janela: veja fit_bar."""
        multiple = self.tool.multiple
        self.add_button.setText(
            ('Adicionar' if narrow else 'Adicionar mais') if multiple else ('Trocar' if narrow else 'Trocar arquivo')
        )
        self.clear_button.setText(('Limpar' if narrow else 'Limpar tudo') if multiple else 'Remover')
        for button in self.bar_buttons.findChildren(QPushButton):
            button.setMinimumWidth(button.sizeHint().width())  # nunca menor que o próprio texto
        self._bar_stacked = None  # os botões mudaram de tamanho: confere de novo onde a barra cabe
        self.fit_bar()

    def fit_bar(self):
        """Contador e botões na mesma linha quando cabem; senão, os botões descem para a linha de baixo (as setas e
        os ícones deixam a barra do Unir PDF larga: numa janela média os botões ficavam cortados). Vale também na
        janela estreita: lá a barra descia sempre, e uma linha a mais tirava altura das páginas."""
        card = getattr(self, 'files_card', None)
        available = card.contentsRect().width() - 36 if card is not None else 10**6  # margens internas do cartão
        needed = self.counter.sizeHint().width() + self.bar.horizontalSpacing() + self.bar_buttons.sizeHint().width()
        stacked = needed > available
        if stacked == getattr(self, '_bar_stacked', None):
            return
        self._bar_stacked = stacked
        self.bar.removeWidget(self.counter)
        self.bar.removeWidget(self.bar_buttons)
        if stacked:
            self.bar.addWidget(self.counter, 0, 0, 1, 2)
            self.bar.addWidget(self.bar_buttons, 1, 0, 1, 2, Qt.AlignRight)
        else:
            self.bar.addWidget(self.counter, 0, 0)
            self.bar.addWidget(self.bar_buttons, 0, 1, Qt.AlignRight)

    def _build_options_card(self):
        tool = self.tool
        card = make_card()
        card.setFixedWidth(OPTIONS_WIDTH)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)
        title = QLabel('Opções')
        title.setObjectName('cardTitle')
        layout.addWidget(title)

        scroll = SmoothScrollArea()
        content = QWidget()
        content.setObjectName('optionsContent')
        form = QVBoxLayout(content)
        form.setContentsMargins(0, 0, 8, 0)
        form.setSpacing(14)
        for widget in self.build_extra_options():
            form.addWidget(widget)
        if not tool.options:
            note = QLabel(self.empty_options_text())
            note.setObjectName('pageLead')
            note.setWordWrap(True)
            form.addWidget(note)
        for option in tool.options:
            frame, getter, signal = self._build_option(option)
            form.addWidget(frame)
            self.getters[option.key] = getter
            self.option_frames[option.key] = (frame, option)
            signal.connect(lambda *_: self.update_visibility())
            signal.connect(lambda *_: self._on_option_changed())
        form.addStretch(1)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        self.update_visibility()

        self.run_button = QPushButton(tool.action)
        self.run_button.setProperty('variant', 'primary')
        self.run_button.setMinimumHeight(46)
        self.run_button.setToolTip('Atalho: Ctrl+Enter')
        self.run_button.clicked.connect(self.on_run_clicked)
        layout.addWidget(self.run_button)
        for extra in self.build_action_extras():
            layout.addWidget(extra)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.message = QLabel('')
        self.message.setWordWrap(True)
        self.message.setProperty('tone', 'info')
        layout.addWidget(self.message)
        self.open_folder_button = QPushButton('Abrir pasta')
        self.open_folder_button.clicked.connect(lambda: self.open_path(self.output_folder))
        self.open_file_button = QPushButton('Abrir arquivo')
        self.open_file_button.setProperty('variant', 'success')
        self.open_file_button.clicked.connect(lambda: self.open_path(self.output_file))
        self.again_button = QPushButton('Começar de novo')
        self.again_button.setProperty('variant', 'quiet')
        self.again_button.setToolTip('Limpa a lista para processar outros arquivos')
        self.again_button.clicked.connect(self.start_over)
        result_row = QHBoxLayout()
        result_row.setSpacing(8)
        for button in (self.open_file_button, self.open_folder_button):
            button.hide()
            result_row.addWidget(button, 1)
        layout.addLayout(result_row)
        self.again_button.hide()
        layout.addWidget(self.again_button)
        return card

    def build_action_extras(self):
        """Botões que uma tela própria põe logo abaixo do botão de ação (a padrão não tem nenhum)."""
        return []

    def empty_options_text(self):
        """O aviso no lugar das opções, para as ferramentas que não têm nenhuma."""
        return f'Nenhum ajuste necessário. Adicione {self.kind_label} e clique em "{self.tool.action}".'

    def build_extra_options(self):
        """Campos que só uma tela própria precisa, no topo das opções (a padrão não tem nenhum)."""
        return []

    def _build_option(self, option):
        frame = QWidget()
        column = QVBoxLayout(frame)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(5)
        if option.kind == 'bool':
            widget = QCheckBox(option.label)
            widget.setChecked(bool(option.default))
            getter, signal = widget.isChecked, widget.toggled
            column.addWidget(widget)
        else:
            label = QLabel(option.label)
            label.setObjectName('fieldLabel')
            column.addWidget(label)
            default = '' if option.default is None else option.default
            if option.kind == 'choice':
                widget = QComboBox()
                widget.addItems(list(option.choices))
                widget.setCurrentText(str(default))
                getter, signal = widget.currentText, widget.currentTextChanged
            elif option.kind == 'int':
                widget = SpinBox()
                widget.setRange(0, 100000)
                widget.setValue(int(default or 0))
                getter, signal = widget.value, widget.valueChanged
            else:
                widget = QLineEdit(str(default))
                if option.kind == 'password':
                    widget.setEchoMode(QLineEdit.Password)
                getter, signal = widget.text, widget.textChanged
            column.addWidget(widget)
        if option.kind != 'bool':
            label.setBuddy(widget)  # o leitor de tela lê o rótulo ao entrar no campo; Alt+letra não é usado
            widget.setAccessibleName(option.label)
        self.widgets[option.key] = widget  # telas próprias podem precisar mudar os campos por código
        if option.help:
            hint = QLabel(option.help)
            hint.setObjectName('hint')
            hint.setWordWrap(True)
            column.addWidget(hint)
        return frame, getter, signal

    def update_visibility(self):
        current = {key: getter() for key, getter in self.getters.items()}
        for frame, option in self.option_frames.values():
            frame.setVisible(jobs.option_visible(option, current))
        mode = self.tool.page_picker[0] if self.tool.page_picker else ''
        if self.picker is not None and mode in ('select', 'order') and self.tool.page_picker[1] in self.option_frames:
            _frame, option = self.option_frames[self.tool.page_picker[1]]
            self.picker.setVisible(jobs.option_visible(option, current))

    # ---- densidade -----------------------------------------------------------------------
    def resizeEvent(self, event):
        super().resizeEvent(event)
        short = self.height() < SHORT_BELOW
        if short != self.short:
            # Janela baixa: a página do corte, da tarja e as miniaturas ficam com a altura que sobra.
            self.short = short
            self.lead_label.setVisible(not short)
            self.fit_compact_tree()
        narrow = self.width() < NARROW_BELOW
        if narrow != self.narrow:
            self.narrow = narrow
            self.back_button.set_compact(narrow)
            # As miniaturas e a página do corte já mostram as páginas: a prévia pequena nunca volta nelas.
            self.preview_side.setVisible(not narrow and not self.has_big_page)
            self.fit_preview()
            self.arrange_bar(narrow)
            self.options_card.setFixedWidth(OPTIONS_NARROW if narrow else OPTIONS_WIDTH)

    def eventFilter(self, watched, event):
        if watched is self.files_card and event.type() == QEvent.Resize:
            self.fit_bar()
        elif watched is self.tree and event.type() == QEvent.Resize:
            self.fit_preview()
        return super().eventFilter(watched, event)
