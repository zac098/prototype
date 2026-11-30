"""Ferramentas para os arquivos soltos na tela inicial: as mais prováveis primeiro, depois as outras que aceitam.

Sem Qt e sem abrir os arquivos (só olha a extensão): a escolha aparece na hora, mesmo com muitos arquivos.
"""

from dataclasses import dataclass
from pathlib import Path

from rdf.pdftools import formats
from rdf.pdftools.registry import TOOLS

PRINT = 'imprimir'  # não é uma ferramenta: abre "Unir PDF" com os arquivos, onde está o botão Imprimir
MAX_SUGGESTED = 5
# O que o renomeador lê (rdf.core.io_files.INPUT_EXTENSIONS, que carrega o PyMuPDF; um teste confere que são iguais).
RENAMER_EXTENSIONS = frozenset({'.pdf', '.png', '.jpg', '.jpeg', '.bmp', '.tif', '.tiff', '.webp'})

# Ordem de preferência para cada situação; fica só o que aceita os arquivos.
ORDER_IMAGES = ('images-to-pdf', 'renamer', 'merge', 'ocr', 'compress')
ORDER_MANY = ('merge', PRINT, 'renamer', 'compress', 'ocr')
ORDER_ONE_PDF = (PRINT, 'compress', 'split', 'remove', 'rotate')
ORDER_ONE_DOCUMENT = (PRINT, 'compress', 'ocr')  # Word, Excel, texto...: imprimir ou virar PDF


@dataclass(frozen=True)
class Suggestion:
    files: tuple  # os arquivos aceitos (pastas viram os arquivos dentro delas, sem entrar em subpastas)
    suggested: tuple  # ids das ferramentas (ou PRINT), da mais provável para a menos
    others: tuple  # as outras ferramentas que também aceitam os arquivos, na ordem da tela inicial


def expand(paths):
    """Os arquivos que o RDF aceita, na ordem em que vieram (pastas: os arquivos de dentro, em ordem alfabética)."""
    files = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            try:
                inside = sorted((item for item in path.iterdir() if item.is_file()), key=lambda p: p.name.lower())
            except OSError:
                inside = []
            files.extend(str(item) for item in inside if formats.is_supported(item))
        elif formats.is_supported(path) and str(path) not in files:
            files.append(str(path))
    return files


def accepts(tool, files):
    """A ferramenta trabalha com estes arquivos? (todos, na quantidade certa)"""
    count = len(files)
    if not count or count < tool.min_files or (not tool.multiple and count > 1):
        return False
    extensions = {formats.extension(path) for path in files}
    if tool.special:
        return extensions <= RENAMER_EXTENSIONS
    if tool.inputs == 'image':
        return extensions <= formats.IMAGE_EXTENSIONS
    if not tool.any_format:
        return extensions == {'.pdf'}
    return extensions <= formats.ALL_EXTENSIONS


def _order(files):
    extensions = {formats.extension(path) for path in files}
    if extensions <= formats.IMAGE_EXTENSIONS:
        return ORDER_IMAGES
    if len(files) > 1:
        return ORDER_MANY
    return ORDER_ONE_PDF if extensions == {'.pdf'} else ORDER_ONE_DOCUMENT


def suggest(paths):
    files = tuple(expand(paths))
    if not files:
        return Suggestion((), (), ())
    compatible = [tool.id for tool in TOOLS if accepts(tool, files)]
    suggested = tuple(item for item in _order(files) if item == PRINT or item in compatible)[:MAX_SUGGESTED]
    others = tuple(item for item in compatible if item not in suggested)
    return Suggestion(files, suggested, others)


def describe(files):
    """'3 PDFs', '1 imagem', '2 documentos' ou '5 arquivos' (tipos misturados)."""
    count = len(files)
    extensions = {formats.extension(path) for path in files}
    if extensions == {'.pdf'}:
        return '1 PDF' if count == 1 else f'{count} PDFs'
    if extensions <= formats.IMAGE_EXTENSIONS:
        return '1 imagem' if count == 1 else f'{count} imagens'
    if not extensions & ({'.pdf'} | formats.IMAGE_EXTENSIONS):
        return '1 documento' if count == 1 else f'{count} documentos'
    return f'{count} arquivos'
