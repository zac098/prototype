"""Novidades depois de atualizar (rdf/core/whatsnew.py): o trecho do histórico e quando avisar."""

import json
import tempfile
import unittest
from pathlib import Path

import _source  # noqa: F401  (coloca a raiz do projeto no sys.path)
from rdf import APP_VERSION
from rdf.core import settings, whatsnew

CHANGELOG = """# Histórico de alterações

## 4.2.0 - Arraste os arquivos para a tela inicial

### Novidades
- Soltar arquivos na tela inicial.

## 4.1.0 - Abre mais rápido

- Instalador menor.

## 4.0.2
- Imprimir no Edge.
"""


class SectionTests(unittest.TestCase):
    def test_the_section_of_the_version_and_nothing_else(self):
        text = whatsnew.section(CHANGELOG, '4.2.0')
        self.assertIn('Soltar arquivos', text)
        self.assertNotIn('Instalador menor', text)
        self.assertNotIn('## 4.2.0', text)  # sem o título da versão
        self.assertTrue(text.startswith('### Novidades'))
        self.assertEqual(whatsnew.section(CHANGELOG, '4.0.2'), '- Imprimir no Edge.')

    def test_a_version_that_is_not_there_is_empty(self):
        self.assertEqual(whatsnew.section(CHANGELOG, '9.9.9'), '')
        self.assertEqual(whatsnew.section(CHANGELOG, '4.1'), '')  # "4.1" não é a "4.1.0"

    def test_the_title_after_the_version(self):
        self.assertEqual(whatsnew.title(CHANGELOG, '4.2.0'), 'Arraste os arquivos para a tela inicial')
        self.assertEqual(whatsnew.title(CHANGELOG, '4.0.2'), '')

    def test_notes_come_from_the_file_and_a_missing_file_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'CHANGELOG.md'
            path.write_text(CHANGELOG, encoding='utf-8')
            self.assertIn('Instalador menor', whatsnew.notes('4.1.0', path))
            self.assertEqual(whatsnew.notes('4.1.0', Path(tmp) / 'nao-existe.md'), '')

    def test_this_version_has_its_notes_in_the_real_changelog(self):
        """O app mostra esta seção depois de atualizar (e o autoteste do executável confere que ela foi junto)."""
        self.assertTrue(whatsnew.notes(APP_VERSION), f'falta a seção "## {APP_VERSION}" em docs/CHANGELOG.md')


class AnnounceTests(unittest.TestCase):
    def prefs_file(self, data=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'preferencias.json'
        if data is not None:
            path.write_text(json.dumps(data), encoding='utf-8')
        return settings.Settings.from_file(path)

    def test_a_fresh_install_announces_nothing_but_remembers_the_version(self):
        prefs = self.prefs_file()
        self.assertFalse(prefs.existed)
        self.assertIsNone(whatsnew.version_to_announce(prefs, '4.2.0'))
        self.assertEqual(json.loads(prefs.path.read_text(encoding='utf-8'))['last_version'], '4.2.0')

    def test_coming_from_a_version_before_this_notice_announces(self):
        """A 4.1.0 não guardava a versão, mas já gravava as preferências: quem as tem atualizou."""
        prefs = self.prefs_file({'version': 1, 'theme': 'escuro'})
        self.assertTrue(prefs.existed)
        self.assertEqual(whatsnew.version_to_announce(prefs, '4.2.0'), '4.2.0')
        self.assertIsNone(whatsnew.version_to_announce(prefs, '4.2.0'))  # uma vez só

    def test_an_update_announces_once(self):
        prefs = self.prefs_file({'last_version': '4.2.0'})
        self.assertEqual(whatsnew.version_to_announce(prefs, '4.3.0'), '4.3.0')
        self.assertIsNone(whatsnew.version_to_announce(prefs, '4.3.0'))
        reopened = settings.Settings.from_file(prefs.path)
        self.assertIsNone(whatsnew.version_to_announce(reopened, '4.3.0'))

    def test_going_back_to_an_older_version_announces_nothing(self):
        prefs = self.prefs_file({'last_version': '5.0.0'})
        self.assertIsNone(whatsnew.version_to_announce(prefs, '4.2.0'))
        self.assertEqual(prefs.get('last_version'), '4.2.0')

    def test_preferences_only_in_memory_never_announce(self):
        """Os testes da interface usam preferências em memória: nada de aviso por acaso."""
        prefs = settings.Settings()
        self.assertIsNone(whatsnew.version_to_announce(prefs, APP_VERSION))
        self.assertEqual(prefs.get('last_version'), APP_VERSION)


if __name__ == '__main__':
    unittest.main()
