"""Novidades da versão: o trecho do docs/CHANGELOG.md (que vai junto no executável) e quando mostrar o aviso.

Depois de uma atualização, a tela inicial avisa uma vez "RDF atualizado para a versão X", com as novidades dela. Uma
instalação nova (sem preferências gravadas) não avisa nada: só guarda a versão em uso. Sem Qt e sem rede.
"""

from pathlib import Path

from rdf.core import config
from rdf.core.updates import is_newer

CHANGELOG = ('docs', 'CHANGELOG.md')


def section(text, version):
    """O texto da seção "## <versão>" (até a próxima "## "), sem o título. Vazio se a versão não estiver lá."""
    lines, inside = [], False
    for line in str(text).splitlines():
        if line.startswith('## '):
            if inside:
                break
            title = line[3:].strip()
            inside = title == version or title.startswith(f'{version} ')  # "## 4.2.0 - Título da versão"
            continue
        if inside:
            lines.append(line)
    return '\n'.join(lines).strip()


def title(text, version):
    """O título que vem depois da versão ("## 4.2.0 - Título" -> "Título"). Vazio se não houver."""
    for line in str(text).splitlines():
        if line.startswith(f'## {version} '):
            return line[3 + len(version) :].strip(' -–')
    return ''


def read_changelog(path=None):
    path = Path(path) if path else config.resource_path(*CHANGELOG)
    try:
        return path.read_text(encoding='utf-8')
    except OSError:
        return ''


def notes(version, path=None):
    """As novidades da versão em Markdown, lidas do CHANGELOG embutido. Vazio se não achar."""
    return section(read_changelog(path), version)


def version_to_announce(prefs, version):
    """A versão a anunciar na tela inicial ("RDF atualizado para..."), ou None. Guarda a versão em uso nas
    preferências, então cada versão é anunciada uma vez só.

    Sem versão guardada: se as preferências já existiam, quem usava era uma versão anterior a este aviso (atualizou);
    se não existiam, é a primeira vez que o RDF abre neste computador (nada a anunciar)."""
    last = prefs.get('last_version')
    announce = is_newer(version, last) if last else prefs.existed
    if last != version:
        prefs.set('last_version', version)
    return version if announce else None
