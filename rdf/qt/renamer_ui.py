"""Montagem da tela do renomeador e o ajuste dela ao tamanho da janela (densidade).

Aqui só se criam e arrumam os widgets. O comportamento (entrada de arquivos, análise, ações, exportação e sessão)
fica em rdf.qt.renamer, cuja RenamerPage herda de RenamerUi.
"""

from PySide6.QtCore import QEvent, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeWidget,
    QVBoxLayout,
)

from rdf.core.batch import FILTERS, status_tone
from rdf.core.config import OUTPUT_FORMATS
from rdf.qt import icons
from rdf.qt.layouts import ResponsiveRow, flow_widget, invalidate_layout
from rdf.qt.preview import PreviewView
from rdf.qt.theme import COLORS
from rdf.qt.widgets import BackButton, DropIcon

COLUMNS = ('Arquivo original', 'Novo nome', 'Leitura', 'Confiança', 'Status')


PILL_TONES = {  # (texto, fundo) da pílula de status
    'ok': ('tone_ok', 'tone_ok_bg'),
    'approved': ('tone_approved', 'tone_approved_bg'),
    'review': ('tone_review', 'tone_review_bg'),
    'error': ('tone_error', 'tone_error_bg'),
    'pending': ('tone_pending', 'tone_pending_bg'),
}
STATUS_LABELS = {'NAO RECONHECIDO': 'NÃO RECONHECIDO', 'PENDENTE': 'PENDENTE'}


def pill_tone(status):
    return 'pending' if (status or '').strip().upper() == 'PENDENTE' else status_tone(status)


class StatusDelegate(QStyledItemDelegate):
    """O status como uma pílula colorida: OK verde, aprovado azul, revisar amarelo, erro vermelho, pendente cinza."""

    @staticmethod
    def _font(option):
        font = QFont(option.font)  # cópia: a fonte da opção é temporária
        font.setBold(True)
        font.setPointSizeF(max(7.0, font.pointSizeF() * 0.82))
        return font

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        status = opt.text
        opt.text = ''
        opt.backgroundBrush = QBrush()  # o fundo colorido da linha fica atrás da pílula, não dentro dela
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        if not status:
            return
        label = STATUS_LABELS.get(status.upper(), status.upper())
        foreground, background = PILL_TONES[pill_tone(status)]
        font = self._font(option)
        metrics = QFontMetrics(font)
        height = metrics.height() + 6
        width = min(opt.rect.width() - 8, metrics.horizontalAdvance(label) + 18)
        rect = QRectF(opt.rect.x() + 4, opt.rect.center().y() - height / 2 + 1, width, height)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(COLORS[background]))
        painter.drawRoundedRect(rect, height / 2, height / 2)
        painter.setFont(font)
        painter.setPen(QColor(COLORS[foreground]))
        painter.drawText(rect, Qt.AlignCenter, metrics.elidedText(label, Qt.ElideRight, int(width) - 10))
        painter.restore()

    def sizeHint(self, option, index):
        status = str(index.data() or '')
        label = STATUS_LABELS.get(status.upper(), status.upper())
        metrics = QFontMetrics(self._font(option))
        return QSize(metrics.horizontalAdvance(label) + 30, metrics.height() + 16)


NARROW_BELOW = 1100  # abaixo desta largura: sem as colunas Leitura/Confiança, botões e prévia mais enxutos
SHORT_BELOW = 580
DIVIDER_GAP = 16  # espaço de cada lado das divisórias da barra de cima (DENSE_DIVIDER_GAP quando ela aperta)
DENSE_DIVIDER_GAP = 8


def make_card(padding=18):
    card = QFrame()
    card.setObjectName('card')
    layout = QVBoxLayout(card)
    layout.setContentsMargins(padding, padding, padding, padding)
    return card, layout


def small_button(text, tooltip=None):
    button = QPushButton(text)
    button.setProperty('size', 'small')
    if tooltip:
        button.setToolTip(tooltip)
    return button


def vertical_line():
    line = QFrame()
    line.setFixedWidth(1)
    line.setObjectName('vline')
    return line


class RenamerUi:
    """Montagem e densidade da RenamerPage. Mixin: usa os atributos e os métodos que ela define."""

    # ---- montagem ------------------------------------------------------------------------
    def _build_toolbar(self):
        card, layout = make_card(14)
        row = QHBoxLayout()
        row.setSpacing(0)
        layout.addLayout(row)
        self.toolbar_gaps = []  # os espaços dos dois lados de cada divisória (veja set_toolbar_dense)

        # Voltar fica dentro do cartão, à esquerda das etapas (sem coluna vazia na janela).
        self.back_button = BackButton()
        self.back_button.clicked.connect(self.backRequested)
        lead = QVBoxLayout()
        lead.addSpacing(22)  # alinha com o primeiro botão das etapas (abaixo do título de cada uma)
        lead.addWidget(self.back_button, 0, Qt.AlignTop)
        lead.addStretch(1)
        row.addLayout(lead)
        self._add_divider(row)

        step1 = QVBoxLayout()
        step1.setSpacing(6)
        step1.addWidget(self._caption('1 · Adicionar'))
        self.select_files_btn = QPushButton('Adicionar arquivos')
        self.select_files_btn.clicked.connect(self.select_files)
        self.select_folder_btn = QPushButton('Selecionar pasta')
        self.select_folder_btn.clicked.connect(self.select_folder)
        icons.set_themed_icon(self.select_files_btn, 'add', 'ink', 16)
        icons.set_themed_icon(self.select_folder_btn, 'folder', 'ink', 16)
        step1.addWidget(self.select_files_btn)
        step1.addWidget(self.select_folder_btn)

        step2 = QVBoxLayout()
        step2.setSpacing(6)
        step2.addWidget(self._caption('2 · Analisar'))
        self.analyze_btn = QPushButton('Iniciar análise')
        self.analyze_btn.setProperty('variant', 'primary')
        self.analyze_btn.clicked.connect(lambda: self.start_analysis())
        self.verify_btn = QPushButton('Verificar selecionados')
        self.verify_btn.clicked.connect(lambda: self.start_analysis(selected_only=True))
        icons.set_themed_icon(self.analyze_btn, 'ocr', 'on_brand', 16)
        icons.set_themed_icon(self.verify_btn, 'check', 'ink', 16)
        step2.addWidget(self.analyze_btn)
        step2.addWidget(self.verify_btn)

        step3 = QVBoxLayout()
        step3.setSpacing(6)
        # O título diz o que os três botões fazem (só "Folha", "Atestado" e "Declaração" não tinham verbo), e eles só
        # ficam ativos com arquivos selecionados, como o "Verificar selecionados".
        step3.addWidget(self._caption('3 · Aprovar os selecionados como'))
        approve_row = QHBoxLayout()
        approve_row.setSpacing(6)
        self.approve_btn = QPushButton('Folha')
        self.approve_btn.clicked.connect(self.approve_selected)
        self.approve_atestado_btn = QPushButton('Atestado')
        self.approve_atestado_btn.clicked.connect(lambda: self.approve_as_category('Atestados'))
        self.approve_declaracao_btn = QPushButton('Declaração')
        self.approve_declaracao_btn.clicked.connect(lambda: self.approve_as_category('Declarações'))
        self.approve_buttons = (self.approve_btn, self.approve_atestado_btn, self.approve_declaracao_btn)
        for button, kind in zip(self.approve_buttons, ('folha de ponto', 'atestado', 'declaração')):
            button.setToolTip(f'Aprovar os arquivos selecionados como {kind}')
            button.setAccessibleName(f'Aprovar os selecionados como {kind}')  # o leitor de tela lê a ação inteira
            approve_row.addWidget(button, 1)
        export_row = QHBoxLayout()
        export_row.setSpacing(6)
        self.export_btn = QPushButton('Exportar arquivos')
        self.export_btn.setProperty('variant', 'success')
        self.export_btn.clicked.connect(self.export)
        self.format_combo = QComboBox()
        self.format_combo.addItems(list(OUTPUT_FORMATS))
        self.format_combo.setToolTip('Formato dos arquivos exportados')
        self.format_combo.setAccessibleName('Formato dos arquivos exportados')
        self.format_combo.textActivated.connect(self.on_format_changed)
        icons.set_themed_icon(self.export_btn, 'download', 'on_brand', 16)
        export_row.addWidget(self.export_btn, 1)
        export_row.addWidget(self.format_combo)
        step3.addLayout(approve_row)
        step3.addLayout(export_row)

        self.toolbar_card = card
        self.toolbar_dense = False
        self._toolbar_need = None  # largura que a barra pede com a margem normal dos botões (veja fit_toolbar)
        # Todos os botões da barra com a mesma altura: as três etapas ficam alinhadas.
        self.toolbar_buttons = (
            self.select_files_btn,
            self.select_folder_btn,
            self.analyze_btn,
            self.verify_btn,
            self.approve_btn,
            self.approve_atestado_btn,
            self.approve_declaracao_btn,
            self.export_btn,
            self.format_combo,
        )
        for widget in self.toolbar_buttons:
            widget.setFixedHeight(40)
        for step in (step1, step2):
            step.addStretch(1)
        self.steps = (step1, step2, step3)
        for position, step in enumerate(self.steps):
            if position:
                self._add_divider(row)
            row.addLayout(step, 3 if position == 2 else 2)
        return card

    def _add_divider(self, row):
        gaps = [QSpacerItem(DIVIDER_GAP, 0, QSizePolicy.Fixed, QSizePolicy.Minimum) for _ in range(2)]
        row.addItem(gaps[0])
        row.addWidget(vertical_line())
        row.addItem(gaps[1])
        self.toolbar_gaps += gaps

    @staticmethod
    def _caption(text):
        label = QLabel(text)
        label.setObjectName('caption')
        return label

    def _build_list_card(self):
        card, layout = make_card(16)
        layout.setSpacing(8)
        title = QLabel('Arquivos do lote')
        title.setObjectName('cardTitle')
        self.filter_combo = QComboBox()
        self.filter_combo.addItems(list(FILTERS))
        self.filter_combo.setToolTip('Mostrar só os arquivos neste estado')
        self.filter_combo.setAccessibleName('Filtrar por estado')
        self.filter_combo.textActivated.connect(self.on_filter_changed)
        self.edit_btn = small_button('Editar dados', 'Corrigir matrícula, nome e mês do arquivo selecionado')
        self.edit_btn.clicked.connect(self.edit_selected)
        self.search_edit = QLineEdit()
        self.search_edit.setObjectName('filterEdit')
        self.search_edit.setPlaceholderText('Buscar no lote…')
        self.search_edit.setToolTip('Filtra por nome do arquivo, novo nome, matrícula ou nome lido (Ctrl+L)')
        self.search_edit.setAccessibleName('Buscar no lote')
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setMinimumWidth(120)  # encolhe até aqui para os botões caberem na mesma linha
        self.search_edit.setMaximumWidth(260)
        self.search_edit.textChanged.connect(self.on_search_changed)
        self.next_btn = small_button(
            'Próximo a revisar', 'Selecionar o próximo arquivo que precisa de conferência (F3)'
        )
        self.next_btn.clicked.connect(self.select_next_attention)
        self.sheet_btn = small_button('Planilha', 'Gerar uma planilha (Excel) com os nomes identificados no lote')
        self.sheet_btn.setAccessibleName('Gerar planilha com os nomes identificados')
        self.sheet_btn.clicked.connect(self.export_name_sheet)
        # Título e controles na mesma linha quando cabem; senão, os controles descem para baixo do título e quebram de
        # linha (numa janela média, o título "Arquivos do lote" e o "Próximo a revisar" apareciam cortados).
        title.setMinimumWidth(title.sizeHint().width())
        self.list_controls = flow_widget(
            [self.search_edit, self.filter_combo, self.next_btn, self.edit_btn, self.sheet_btn], spacing=8
        )
        self.list_head = ResponsiveRow(title, self.list_controls)
        layout.addWidget(self.list_head)
        for sequence, handler in (('Ctrl+L', self.focus_search), ('F3', self.select_next_attention)):
            QShortcut(QKeySequence(sequence), self, activated=handler, context=Qt.WidgetWithChildrenShortcut)
        self.summary_label = QLabel('')
        self.summary_label.setObjectName('summary')
        self.summary_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.summary_label.setWordWrap(True)  # numa janela estreita com fonte larga, "0 bloqueados" saía cortado
        layout.addWidget(self.summary_label)

        naming = QHBoxLayout()
        naming.setSpacing(12)
        label = QLabel('Nome final:')
        label.setObjectName('fieldLabel')
        naming.addWidget(label)
        self.chapa_check = QCheckBox('Matrícula/Chapa')
        self.nome_check = QCheckBox('Nome')
        self.mes_check = QCheckBox('Mês da folha')
        for check in (self.chapa_check, self.nome_check, self.mes_check):
            check.setChecked(True)
            check.clicked.connect(self.on_naming_changed)
            naming.addWidget(check)
        naming.addStretch(1)
        self.order_hint = QLabel('Ordem: Matrícula - Nome - Mês')
        self.order_hint.setObjectName('hint')
        self.order_hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        naming.addWidget(self.order_hint)
        layout.addLayout(naming)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(len(COLUMNS))
        self.tree.setHeaderLabels(list(COLUMNS))
        self.status_delegate = StatusDelegate(self.tree)
        self.tree.setItemDelegateForColumn(4, self.status_delegate)
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        # Corta no meio: num nome longo continuam visíveis a matrícula (começo) e o mês (fim), o que se confere
        self.tree.setTextElideMode(Qt.ElideMiddle)
        self.tree.setAlternatingRowColors(False)
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.Interactive)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        for column in (2, 3, 4):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        self.tree.setColumnWidth(0, 220)
        self.tree.setAccessibleName('Arquivos do lote')
        self.tree.itemSelectionChanged.connect(self.on_selection_changed)
        self.tree.itemDoubleClicked.connect(lambda *_: self.edit_selected())
        self.tree.customContextMenuRequested.connect(self.show_context_menu)
        for keys, handler in (
            ((Qt.Key_Delete,), self.remove_selected),
            ((Qt.Key_Return, Qt.Key_Enter, Qt.Key_F2), self.edit_selected),
        ):
            for key in keys:
                QShortcut(QKeySequence(key), self.tree, activated=handler, context=Qt.WidgetShortcut)
        self.list_stack = QStackedWidget()
        self.list_stack.addWidget(self._build_empty_state())
        self.list_stack.addWidget(self.tree)
        layout.addWidget(self.list_stack, 1)
        self.tip_label = QLabel(
            'Dica: selecione vários arquivos com Shift ou Ctrl. Clique com o botão direito para mais ações.'
        )
        self.tip_label.setObjectName('hint')
        self.tip_label.setWordWrap(True)
        layout.addWidget(self.tip_label)
        return card

    def _build_empty_state(self):
        """Lote vazio: um convite para arrastar os documentos, no lugar de uma tabela em branco."""
        zone = QFrame()
        zone.setObjectName('dropzone')
        # Sem alinhar o layout inteiro (setAlignment): isso o encolhia à largura "sugerida" e os textos com quebra de
        # linha ficavam um por cima do outro. Os textos ocupam a largura toda, centralizados; as pilhas de cima e de
        # baixo centralizam na vertical.
        layout = QVBoxLayout(zone)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(8)
        self.empty_layout = layout
        layout.addStretch(1)
        self.empty_icon = DropIcon()
        layout.addWidget(self.empty_icon, 0, Qt.AlignHCenter)  # o mesmo convite das outras ferramentas
        title = QLabel('Arraste aqui as folhas de ponto, atestados e declarações')
        title.setObjectName('cardTitle')
        title.setWordWrap(True)
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        self.empty_title = title
        hint = QLabel('PDF ou imagens (JPG, PNG, TIFF, BMP, WEBP). Também dá para soltar uma pasta inteira.')
        hint.setObjectName('hint')
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignCenter)
        layout.addWidget(hint)
        self.empty_hint = hint
        add = QPushButton('Adicionar arquivos')
        add.setProperty('variant', 'primary')
        add.clicked.connect(self.select_files)
        folder = QPushButton('Selecionar pasta')
        folder.clicked.connect(self.select_folder)
        icons.set_themed_icon(add, 'add', 'on_brand', 16)
        icons.set_themed_icon(folder, 'folder', 'ink', 16)
        self.empty_buttons = (add, folder)
        # Os dois botões lado a lado, centralizados; se não couberem (fonte larga na janela mínima), um desce para
        # baixo do outro em vez de ficar espremido com o texto cortado.
        self.empty_row = flow_widget([add, folder], spacing=8, alignment=Qt.AlignHCenter)
        layout.addWidget(self.empty_row)
        steps = QLabel('1. Adicione  ·  2. Analise  ·  3. Confira e exporte com os nomes novos')
        steps.setObjectName('hint')
        steps.setWordWrap(True)
        steps.setAlignment(Qt.AlignCenter)
        layout.addWidget(steps)
        self.empty_steps = steps
        layout.addStretch(1)
        self.empty_zone = zone
        zone.installEventFilter(self)  # mostra o que couber na altura dela (veja fit_empty_state)
        return zone

    def fit_empty_state(self):
        """A lista vazia mostra o que cabe na altura dela: o título e os botões sempre; a dica, os passos e o ícone só
        se couberem, nessa ordem. Com um limite fixo de altura da janela, numa janela de 600 a 700 px eles voltavam
        e ficavam por cima dos botões."""
        zone, layout = self.empty_zone, self.empty_layout
        margins = layout.contentsMargins()
        width = max(1, zone.contentsRect().width() - margins.left() - margins.right())

        def height_of(widget):
            height = widget.heightForWidth(width) if widget.hasHeightForWidth() else -1
            if height < 0:  # o ícone diz que depende da largura, mas não sabe a conta (-1): vale o tamanho dele
                height = widget.sizeHint().height()
            return max(height, widget.minimumHeight())

        available = zone.contentsRect().height() - margins.top() - margins.bottom()
        used = height_of(self.empty_title) + layout.spacing() + height_of(self.empty_row)
        for widget in (self.empty_hint, self.empty_steps, self.empty_icon):
            needed = layout.spacing() + height_of(widget)
            fits = used + needed <= available
            widget.setVisible(fits)
            if fits:
                used += needed

    def _build_preview_card(self):
        card, layout = make_card(16)
        layout.setSpacing(8)
        title = QLabel('Prévia da página inteira')
        title.setObjectName('cardTitle')
        layout.addWidget(title)
        zoom_row = QHBoxLayout()
        zoom_row.setSpacing(6)
        self.zoom_label = QLabel('100%')
        self.zoom_label.setObjectName('hint')
        self.zoom_out_btn = small_button('−', 'Diminuir (Ctrl -)')
        self.zoom_in_btn = small_button('+', 'Aumentar (Ctrl +)')
        self.fit_btn = small_button('Ajustar', 'Ajustar a página à largura')
        self.zoom_out_btn.setAccessibleName('Diminuir o zoom')
        self.zoom_in_btn.setAccessibleName('Aumentar o zoom')
        self.zoom_out_btn.clicked.connect(lambda: self.preview.zoom_by(1 / 1.2))
        self.zoom_in_btn.clicked.connect(lambda: self.preview.zoom_by(1.2))
        self.fit_btn.clicked.connect(lambda: self.preview.fit())
        zoom_row.addStretch(1)
        zoom_row.addWidget(self.zoom_label)
        zoom_row.addWidget(self.zoom_out_btn)
        zoom_row.addWidget(self.zoom_in_btn)
        zoom_row.addWidget(self.fit_btn)
        layout.addLayout(zoom_row)
        nav = QHBoxLayout()
        nav.setSpacing(6)
        self.prev_page_btn = small_button('Página anterior')
        self.prev_page_btn.clicked.connect(lambda: self.change_page(-1))
        self.page_label = QLabel('Página 0 de 0')
        self.page_label.setObjectName('hint')
        self.page_label.setAlignment(Qt.AlignCenter)
        self.next_page_btn = small_button('Próxima página')
        self.next_page_btn.clicked.connect(lambda: self.change_page(1))
        nav.addWidget(self.prev_page_btn)
        nav.addWidget(self.page_label, 1)
        nav.addWidget(self.next_page_btn)
        layout.addLayout(nav)
        self.preview = PreviewView()
        self.preview.zoomChanged.connect(lambda zoom: self.zoom_label.setText(f'{zoom:.0%}'))
        layout.addWidget(self.preview, 1)
        for sequence, factor in (('Ctrl++', 1.2), ('Ctrl+=', 1.2), ('Ctrl+-', 1 / 1.2)):
            QShortcut(QKeySequence(sequence), self, activated=lambda f=factor: self.preview.zoom_by(f))
        return card

    def _build_footer(self):
        footer = QHBoxLayout()
        footer.setContentsMargins(2, 0, 2, 0)
        footer.setSpacing(12)
        self.status_label = QLabel('')
        self.status_label.setObjectName('status')
        self.status_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # texto longo não alarga a janela
        # Quebra de linha: o aviso do fim da análise (com o que fazer nos arquivos lentos) era cortado no meio de uma
        # palavra, até numa janela grande, e só aparecia inteiro passando o mouse.
        self.status_label.setWordWrap(True)
        # Cancelar e o progresso só valem durante a análise: fora dela, ficam escondidos e o aviso ganha a largura.
        self.cancel_btn = QPushButton('Cancelar análise')
        self.cancel_btn.clicked.connect(self.request_cancel_analysis)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.hide()
        self.open_export_btn = QPushButton('Abrir pasta exportada')
        self.open_export_btn.setProperty('variant', 'quiet')
        self.open_export_btn.clicked.connect(lambda: self.open_folder(self.last_export_folder))
        self.open_export_btn.hide()
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(210)
        self.progress.hide()
        footer.addWidget(self.status_label, 1)
        footer.addWidget(self.open_export_btn)
        footer.addWidget(self.cancel_btn)
        footer.addWidget(self.progress)
        return footer

    # ---- densidade -----------------------------------------------------------------------
    def resizeEvent(self, event):
        super().resizeEvent(event)
        density = (self.width() < NARROW_BELOW, self.height() < SHORT_BELOW)
        if density != self.density:
            self.apply_density(*density)
        self.fit_toolbar()  # a cada mudança de tamanho: o espaço da barra varia dentro da mesma densidade

    def set_toolbar_dense(self, dense):
        """A barra de cima com menos espaço em volta das divisórias e menos margem dentro dos botões, com os mesmos
        textos (as mensagens citam "Verificar selecionados" e "Exportar arquivos" pelo nome)."""
        if dense == self.toolbar_dense:
            return
        self.toolbar_dense = dense
        gap = DENSE_DIVIDER_GAP if dense else DIVIDER_GAP
        for spacer in self.toolbar_gaps:
            spacer.changeSize(gap, 0, QSizePolicy.Fixed, QSizePolicy.Minimum)
        for widget in self.toolbar_buttons:
            if isinstance(widget, QPushButton):
                widget.setProperty('dense', dense)
                widget.style().unpolish(widget)
                widget.style().polish(widget)
                widget.updateGeometry()
        invalidate_layout(self.toolbar_card.layout())

    def fit_toolbar(self):
        """Os botões da barra de cima nunca ficam cortados. Com a Segoe UI, a barra cabe na janela mínima (780 px) por
        poucos pixels; com uma fonte mais larga no lugar dela, "Declaração" e "Exportar arquivos" apareciam cortados.
        A conta usa o tamanho que cada botão pede, então vale com qualquer fonte e escala de tela."""
        margins = self.shell_layout.contentsMargins()
        available = self.width() - margins.left() - margins.right()
        if self._toolbar_need is None:  # medida com a margem normal, refeita quando os textos mudam
            self.set_toolbar_dense(False)
            invalidate_layout(self.toolbar_card.layout())  # os textos acabaram de mudar: sem isso, mediria os antigos
            self._toolbar_need = self.toolbar_card.minimumSizeHint().width()
        self.set_toolbar_dense(self._toolbar_need > available)

    def apply_density(self, narrow, short):
        self.density = (narrow, short)
        self._toolbar_need = None  # os textos curtos ("Adicionar", "Pasta") mudam a largura da barra
        self.back_button.set_compact(narrow)
        self.tree.setColumnHidden(2, narrow)
        self.tree.setColumnHidden(3, narrow)
        self.order_hint.setVisible(not narrow)
        self.edit_btn.setText('Editar' if narrow else 'Editar dados')
        self.update_next_label()  # "Próximo" na janela estreita, "Próximo a revisar" na larga
        self.search_edit.setMaximumWidth(150 if narrow else 260)
        self.tree.setColumnWidth(0, 130 if narrow else 220)
        self.tip_label.setVisible(not short)
        # Janela baixa: o convite da lista vazia com menos margem (o que ele mostra depende da altura dele: veja
        # fit_empty_state) e os botões da barra de cima um pouco mais baixos.
        side, top = (12 if narrow else 24), (6 if short else 16)  # na janela mínima, os dois botões cabem lado a lado
        self.empty_layout.setContentsMargins(side, top, side, top)
        for widget in self.toolbar_buttons:
            widget.setFixedHeight(34 if short else 40)
        self.select_files_btn.setText('Adicionar' if narrow else 'Adicionar arquivos')
        self.select_folder_btn.setText('Pasta' if narrow else 'Selecionar pasta')
        for button, (short_text, long_text) in zip(
            self.empty_buttons, (('Adicionar', 'Adicionar arquivos'), ('Pasta', 'Selecionar pasta'))
        ):
            button.setText(short_text if narrow else long_text)  # os mesmos textos curtos da barra de cima
        self.chapa_check.setText('Matrícula' if narrow else 'Matrícula/Chapa')
        self.mes_check.setText('Mês' if narrow else 'Mês da folha')
        self.prev_page_btn.setText('Anterior' if narrow else 'Página anterior')
        self.next_page_btn.setText('Próxima' if narrow else 'Próxima página')
        margins = self.shell_layout.contentsMargins()
        self.shell_layout.setContentsMargins(margins.left(), 10 if short else 22, margins.right(), margins.bottom())
        if narrow:
            total = max(self.splitter.width(), 1)
            self.splitter.setSizes([max(300, total - 330), 300])
        self.fit_empty_state()  # margens e textos dos botões mudaram

    def eventFilter(self, watched, event):
        if watched is getattr(self, 'empty_zone', None) and event.type() == QEvent.Resize:
            self.fit_empty_state()
        return super().eventFilter(watched, event)
