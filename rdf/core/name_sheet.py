"""Planilha (.xlsx) com os nomes identificados no lote do renomeador, sem interface.

Gravada só com a biblioteca padrão: um .xlsx é um zip de arquivos XML, e para uma tabela de texto bastam poucos.
Todas as células são texto: a matrícula "00123" continua "00123" (num CSV o Excel apagaria os zeros), e um nome que
comece com "=" não vira fórmula.
"""

import os
import re
import uuid
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from rdf.core.batch import fold

COLUMNS = (('chapa', 'Matrícula'), ('nome', 'Nome'), ('mes', 'Mês'))
DEFAULT_COLUMNS = tuple(key for key, _label in COLUMNS)
SHEET_NAME = 'Nomes identificados'
CONFIRMED = ('OK', 'CORRIGIDO', 'APROVADO')
_INVALID_XML = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f]')


def _identified(row):
    return bool(row) and not row.get('category') and bool(str(row.get('nome') or '').strip())


def has_identified_names(batch):
    """Há pelo menos uma folha com nome? (barato: a tela pergunta a cada mudança de seleção)"""
    return any(_identified(batch.rows.get(path)) for path in batch.files)


def identified_rows(batch):
    """Matrícula, nome e mês ({'chapa', 'nome', 'mes', 'review'}) das folhas com nome lido ou corrigido, em ordem de
    nome e mês. Atestados, declarações e arquivos sem nome ficam de fora. 'review' marca as que ainda não foram
    conferidas (a planilha não as distingue; a janela de opções avisa quantas são)."""
    rows = []
    for path in batch.files:
        row = batch.rows.get(path)
        if not _identified(row):
            continue
        rows.append(
            {
                'chapa': str(row.get('chapa') or '').strip(),
                'nome': str(row['nome']).strip(),
                'mes': str(row.get('mes') or '').strip(),
                'review': str(row.get('status') or 'REVISAR') not in CONFIRMED,
            }
        )
    rows.sort(key=lambda item: (fold(item['nome']), fold(item['mes']), item['chapa']))
    return rows


def unreviewed_count(batch):
    """Quantas folhas com nome ainda estão a revisar (os dados delas podem estar errados)."""
    return sum(row['review'] for row in identified_rows(batch))


def column_widths(header, rows):
    """Largura de cada coluna (em caracteres) pelo texto mais longo, para nenhum nome ficar cortado."""
    widths = []
    for index, title in enumerate(header):
        longest = max([len(str(title)), *(len(str(values[index])) for values in rows)])
        widths.append(min(80, max(10, round(longest * 1.15) + 3)))
    return widths


def _column(index):
    letters = ''
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def _cell(reference, value, style=0):
    text = escape(_INVALID_XML.sub('', str(value)))
    space = ' xml:space="preserve"' if text != text.strip() else ''
    style_attr = f' s="{style}"' if style else ''
    return f'<c r="{reference}" t="inlineStr"{style_attr}><is><t{space}>{text}</t></is></c>'


def _sheet_xml(header, rows, widths):
    last = f'{_column(len(header) - 1)}{len(rows) + 1}'
    lines = []
    for number, values in enumerate([header, *rows], 1):
        style = 1 if number == 1 else 0
        cells = ''.join(_cell(f'{_column(i)}{number}', value, style) for i, value in enumerate(values))
        lines.append(f'<row r="{number}">{cells}</row>')
    cols = ''.join(f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>' for i, width in enumerate(widths, 1))
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        '</sheetView></sheetViews>'
        f'<cols>{cols}</cols><sheetData>{"".join(lines)}</sheetData>'
        f'<autoFilter ref="A1:{last}"/>'
        '</worksheet>'
    )


_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/xl/workbook.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
    '<Override PartName="/xl/worksheets/sheet1.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
    '<Override PartName="/xl/styles.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
    '</Types>'
)
_ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="xl/workbook.xml"/>'
    '</Relationships>'
)
_WORKBOOK_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
    'Target="worksheets/sheet1.xml"/>'
    '<Relationship Id="rId2" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    '</Relationships>'
)
_STYLES = (  # estilo 0: normal; estilo 1: negrito (o cabeçalho)
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
    '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
    '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
    '<fills count="2"><fill><patternFill patternType="none"/></fill>'
    '<fill><patternFill patternType="gray125"/></fill></fills>'
    '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
    '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
    '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
    '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
    '</styleSheet>'
)


def write_xlsx(path, header, rows, widths=None, sheet_name=SHEET_NAME):
    """Grava a planilha de uma aba. Grava num temporário e só então troca pelo destino: um erro no meio não deixa
    um arquivo pela metade (nem estraga uma planilha que já estava lá)."""
    path = Path(path)
    widths = widths or column_widths(header, rows)
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{escape(sheet_name[:31], {chr(34): "&quot;"})}" sheetId="1" r:id="rId1"/></sheets>'
        '<definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">'
        f"'{escape(sheet_name[:31])}'!$A$1:${_column(len(header) - 1)}${len(rows) + 1}"
        '</definedName></definedNames>'
        '</workbook>'
    )
    temp = path.with_name(f'.{path.stem}.{uuid.uuid4().hex[:8]}.rdf-tmp')
    try:
        with zipfile.ZipFile(temp, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('[Content_Types].xml', _CONTENT_TYPES)
            archive.writestr('_rels/.rels', _ROOT_RELS)
            archive.writestr('xl/workbook.xml', workbook)
            archive.writestr('xl/_rels/workbook.xml.rels', _WORKBOOK_RELS)
            archive.writestr('xl/styles.xml', _STYLES)
            archive.writestr('xl/worksheets/sheet1.xml', _sheet_xml(header, rows, widths))
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return path


def write_name_sheet(batch, path, columns=DEFAULT_COLUMNS):
    """Grava a planilha dos nomes identificados do lote, só com as colunas escolhidas ('chapa', 'nome', 'mes'), sempre
    nessa ordem. Independe do que está marcado para o nome dos arquivos. Devolve quantas linhas (sem o cabeçalho)."""
    chosen = [(key, label) for key, label in COLUMNS if key in columns]
    if not chosen:
        raise ValueError('Escolha ao menos uma coluna para a planilha.')
    rows = [tuple(row[key] for key, _label in chosen) for row in identified_rows(batch)]
    write_xlsx(path, tuple(label for _key, label in chosen), rows)
    return len(rows)
