"""Tela inicial da 4.2: arquivos soltos nela abrem a ferramenta escolhida, e o aviso de versão atualizada."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import _source  # noqa: F401  (coloca a raiz do projeto no sys.path)

HAS_QT = importlib.util.find_spec('PySide6') is not None

if HAS_QT:
    import fitz
    from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, Qt, QUrl
    from PySide6.QtGui import QDragEnterEvent, QDropEvent

    from rdf import APP_VERSION
    from rdf.core import settings
    from rdf.pdftools import suggest
    from rdf.qt import motion, theme
    from rdf.qt.__main__ import create_app
    from rdf.qt.updater import WhatsNewDialog
    from rdf.qt.window import MainWindow


def make_pdf(path, pages=1):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with fitz.open() as document:
        for number in range(pages):
            document.new_page().insert_text((50, 50), f'p{number + 1}')
        document.save(path)
    return path


@unittest.skipUnless(HAS_QT, 'PySide6 não instalado')
class WindowCase(unittest.TestCase):
    prefs_data = None

    @classmethod
    def setUpClass(cls):
        cls.app = create_app([])

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.prefs = settings.reset(self.prefs_data)
        self.addCleanup(settings.reset)
        self.addCleanup(theme.apply, None, 'claro')
        patch = mock.patch.object(motion, '_enabled', False)
        patch.start()
        self.addCleanup(patch.stop)
        self.window = MainWindow()
        self.window.resize(1300, 760)
        self.window.show()
        self.addCleanup(self.close_window)

    def close_window(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self.app.sendPostedEvents(None, QEvent.DeferredDelete)

    @staticmethod
    def mime(paths):
        data = QMimeData()
        data.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
        return data


class HomeDropTests(WindowCase):
    def test_dragging_files_over_the_home_shows_the_hint_and_dropping_hands_them_over(self):
        home = self.window.home
        pdf = make_pdf(self.tmp / 'a.pdf')
        received = []
        home.filesDropped.connect(received.append)
        data = self.mime([pdf])
        enter = QDragEnterEvent(QPoint(40, 200), Qt.CopyAction, data, Qt.LeftButton, Qt.NoModifier)
        home.dragEnterEvent(enter)
        self.assertTrue(enter.isAccepted())
        self.assertFalse(home.drop_hint.isHidden())
        drop = QDropEvent(QPointF(40, 200), Qt.CopyAction, data, Qt.LeftButton, Qt.NoModifier)
        with mock.patch.object(self.window, 'choose_tool_for', return_value=None) as choose:
            home.dropEvent(drop)
            self.assertTrue(drop.isAccepted())
            self.assertEqual(received, [])  # nada dentro do arrastar: no Windows o Explorer ficaria travado
            self.app.processEvents()
        self.assertTrue(home.drop_hint.isHidden())
        self.assertEqual([[Path(path) for path in paths] for paths in received], [[pdf]])
        choose.assert_called_once()  # e a janela pergunta qual ferramenta

    def test_text_dragged_from_another_app_is_not_taken(self):
        home = self.window.home
        data = QMimeData()
        data.setText('só um texto')
        enter = QDragEnterEvent(QPoint(40, 200), Qt.CopyAction, data, Qt.LeftButton, Qt.NoModifier)
        enter.ignore()
        home.dragEnterEvent(enter)
        self.assertFalse(enter.isAccepted())
        self.assertTrue(home.drop_hint.isHidden())
        self.assertFalse(home.search.edit.acceptDrops())  # um arquivo nunca vira texto na busca

    def test_dropping_on_the_home_opens_the_chosen_tool_with_the_files(self):
        files = [make_pdf(self.tmp / 'a.pdf'), make_pdf(self.tmp / 'b.pdf', 2)]
        with mock.patch.object(self.window, 'choose_tool_for', return_value='merge') as choose:
            self.assertEqual(self.window.open_dropped([str(path) for path in files]), 'merge')
        found = choose.call_args.args[0]
        self.assertEqual(found.suggested[0], 'merge')
        self.assertEqual(self.window.current_id, 'merge')
        page = self.window.pages['merge']
        self.assertEqual([Path(path) for path in page.files], files)

    def test_a_folder_dropped_goes_to_a_one_file_tool(self):
        make_pdf(self.tmp / 'lote' / 'unico.pdf', 3)
        with mock.patch.object(self.window, 'choose_tool_for', return_value='split'):
            self.window.open_dropped([str(self.tmp / 'lote')])
        self.assertEqual([Path(path).name for path in self.window.pages['split'].files], ['unico.pdf'])

    def test_print_opens_merge_through_the_print_path(self):
        pdf = str(make_pdf(self.tmp / 'a.pdf'))
        with (
            mock.patch.object(self.window, 'choose_tool_for', return_value=suggest.PRINT),
            mock.patch.object(self.window, 'open_print_with', return_value=True) as print_with,
        ):
            self.window.open_dropped([pdf])
        print_with.assert_called_once_with([pdf])

    def test_the_renamer_receives_the_files_like_its_own_drop(self):
        from rdf.qt.renamer import RenamerPage

        pdf = make_pdf(self.tmp / 'folha.pdf')
        with (
            mock.patch.object(self.window, 'choose_tool_for', return_value='renamer'),
            mock.patch.object(RenamerPage, 'add_candidates') as add,
        ):
            self.window.open_dropped([str(pdf)])
        self.assertEqual(self.window.current_id, 'renamer')
        self.assertEqual(add.call_args.args[0], [pdf])

    def test_cancelling_the_menu_opens_nothing(self):
        pdf = str(make_pdf(self.tmp / 'a.pdf'))
        with mock.patch.object(self.window, 'choose_tool_for', return_value=None):
            self.assertIsNone(self.window.open_dropped([pdf]))
        self.assertIsNone(self.window.current_id)

    def test_files_the_rdf_cannot_open_get_a_message(self):
        program = self.tmp / 'programa.exe'
        program.write_bytes(b'MZ')
        with (
            mock.patch.object(self.window, 'show_notice') as notice,
            mock.patch.object(self.window, 'choose_tool_for') as choose,
        ):
            self.assertIsNone(self.window.open_dropped([str(program)]))
        choose.assert_not_called()
        self.assertIn('Nenhum arquivo compatível', notice.call_args.args[1])

    def test_a_tool_busy_with_a_task_is_not_interrupted(self):
        page = self.window.open_tool('compress')
        self.window.show_home()
        pdf = str(make_pdf(self.tmp / 'a.pdf'))
        page.running = True
        self.addCleanup(setattr, page, 'running', False)
        with (
            mock.patch.object(self.window, 'choose_tool_for', return_value='compress'),
            mock.patch.object(self.window, 'show_notice') as notice,
        ):
            self.window.open_dropped([pdf])
        self.assertIn('tarefa em andamento', notice.call_args.args[1])
        self.assertEqual(page.files, [])

    def test_ctrl_o_on_the_home_picks_files_first_and_then_the_tool(self):
        pdf = str(make_pdf(self.tmp / 'pasta' / 'a.pdf'))
        with (
            mock.patch('rdf.qt.window.QFileDialog.getOpenFileNames', return_value=([pdf], '')) as dialog,
            mock.patch.object(self.window, 'open_dropped', return_value='compress') as dropped,
        ):
            self.window.home.openFilesRequested.emit()
            self.assertEqual(self.window.open_files_dialog(), 'compress')
        self.assertEqual(dialog.call_count, 2)
        self.assertIn('Todos os suportados', dialog.call_args.args[3])
        dropped.assert_called_with([pdf])
        self.assertEqual(settings.current().get('last_folder'), str(self.tmp / 'pasta'))
        with mock.patch('rdf.qt.window.QFileDialog.getOpenFileNames', return_value=([], '')):
            self.assertIsNone(self.window.open_files_dialog())  # desistiu: nada abre

    def test_the_menu_lists_the_suggestions_first_and_the_rest_in_a_submenu(self):
        files = [str(make_pdf(self.tmp / 'a.pdf')), str(make_pdf(self.tmp / 'b.pdf'))]
        menu = self.window.drop_menu(suggest.suggest(files))
        actions = [action for action in menu.actions() if not action.isSeparator()]
        self.assertEqual(actions[0].text(), '2 PDFs: o que fazer?')
        self.assertFalse(actions[0].isEnabled())
        self.assertEqual([action.data() for action in actions[1:4]], ['merge', suggest.PRINT, 'renamer'])
        self.assertEqual(actions[2].text(), 'Imprimir')
        others = actions[-1].menu()
        self.assertEqual(actions[-1].text(), 'Outras ferramentas')
        self.assertIn('rotate', [action.data() for action in others.actions()])


class ModalCleanupTests(WindowCase):
    def test_dialogs_and_menus_do_not_pile_up_in_the_window(self):
        """Cada diálogo ou menu aberto era guardado na janela até o app fechar (um novo a cada vez)."""
        from PySide6.QtWidgets import QDialog, QMenu

        class QuietMenu(QMenu):  # o exec de um QMenu puro não dá para trocar com mock: só numa subclasse
            def exec(self, *args):
                return None

        pdf = str(make_pdf(self.tmp / 'a.pdf'))
        self.app.sendPostedEvents(None, QEvent.DeferredDelete)
        before = (len(self.window.findChildren(QDialog)), len(self.window.findChildren(QMenu)))
        with (
            mock.patch.object(QDialog, 'exec', return_value=0),
            mock.patch('rdf.qt.home.QMenu', QuietMenu),
            mock.patch('rdf.qt.window.QMenu', QuietMenu),
        ):
            for _ in range(3):
                self.window.show_shortcuts()
                self.window.show_about()
                self.window.show_settings()
                self.window.show_whats_new()
                self.window.home.show_help_menu()
                self.window.home.show_theme_menu()
                self.assertIsNone(self.window.choose_tool_for(suggest.suggest([pdf])))
        self.app.sendPostedEvents(None, QEvent.DeferredDelete)
        after = (len(self.window.findChildren(QDialog)), len(self.window.findChildren(QMenu)))
        self.assertEqual(after, before)


class WhatsNewFreshTests(WindowCase):
    def test_a_fresh_install_shows_no_notice(self):
        self.assertTrue(self.window.home.whats_new_banner.isHidden())
        self.assertIsNone(self.window.announced_version)
        self.assertEqual(settings.current().get('last_version'), APP_VERSION)


class WhatsNewAfterUpdateTests(WindowCase):
    prefs_data = {'last_version': '4.0.0'}

    def test_the_home_says_the_rdf_was_updated_and_shows_the_notes(self):
        banner = self.window.home.whats_new_banner
        self.assertFalse(banner.isHidden())
        self.assertIn(APP_VERSION, banner.title.text())
        seen = {}

        def fake_exec(dialog):
            seen['title'] = dialog.windowTitle()
            seen['notes'] = dialog.notes.toPlainText()
            return 0

        with mock.patch.object(WhatsNewDialog, 'exec', fake_exec):
            banner.action_button.click()
        self.assertEqual(seen['title'], 'Novidades do RDF')
        self.assertTrue(seen['notes'].strip())
        self.assertTrue(banner.isHidden())  # já viu: o aviso sai

    def test_the_notice_is_shown_once(self):
        self.assertEqual(settings.current().get('last_version'), APP_VERSION)
        second = MainWindow()
        self.addCleanup(second.deleteLater)
        self.assertTrue(second.home.whats_new_banner.isHidden())

    def test_the_help_menu_always_has_the_notes(self):
        texts = [action.text() for action in self.window.home.help_menu().actions()]
        self.assertIn('Novidades desta versão', texts)


if __name__ == '__main__':
    unittest.main()
