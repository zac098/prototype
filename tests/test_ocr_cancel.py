"""Cancelar a análise na hora e o tempo de leitura por arquivo (rdf/core/ocr.py, rdf/core/analysis_runner.py).

Antes, um arquivo que não era folha de ponto, atestado nem declaração passava por todas as tentativas de resgate
(uns 50 Tesseracts, de 110 a 160 s), e cancelar esperava essas leituras terminarem (141 s medidos) com a janela
presa no cursor de espera. Os testes usam um processo de verdade que fica parado, no lugar do Tesseract.
"""

import importlib.util
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import fitz

import _source  # noqa: F401  (coloca a raiz do projeto no sys.path)
from rdf.core import analysis_runner, ocr

HAS_QT = importlib.util.find_spec('PySide6') is not None
if HAS_QT:
    from test_qt_renamer import RenamerCase, fake_analyzer
else:  # pragma: no cover - sem Qt, só os testes sem tela rodam
    RenamerCase = unittest.TestCase


def sleeper(seconds=30):
    """Um processo que demora, com as mesmas pontas (stdin, stdout, stderr) que o pytesseract abre no Tesseract."""
    return subprocess.Popen(
        [sys.executable, '-c', f'import time; time.sleep({seconds})'],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def image_only_pdf(path):
    """Uma página sem texto embutido: a análise precisa do Tesseract."""
    with fitz.open() as document:
        page = document.new_page(width=595, height=842)
        page.draw_rect(fitz.Rect(50, 50, 300, 120), color=(0, 0, 0), fill=(0.2, 0.2, 0.2))
        document.save(path)
    return str(path)


class InterruptibleTesseractTests(unittest.TestCase):
    def test_the_patch_replaces_the_wait_of_pytesseract(self):
        import pytesseract.pytesseract as internals

        self.assertIs(internals.timeout_manager, ocr._interruptible_wait)

    def test_cancelling_stops_a_running_reading_at_once(self):
        cancel = threading.Event()
        proc = sleeper()
        self.addCleanup(proc.kill)
        threading.Timer(0.3, cancel.set).start()
        started = time.monotonic()
        with self.assertRaises(ocr.AnalysisCancelled), ocr.reading_guard(cancel.is_set):
            with ocr._interruptible_wait(proc, 60):
                pass
        self.assertLess(time.monotonic() - started, 3)  # não espera os 30 s do processo
        self.assertIsNotNone(proc.poll())  # e o processo foi encerrado

    def test_running_out_of_time_stops_the_reading_too(self):
        proc = sleeper()
        self.addCleanup(proc.kill)
        started = time.monotonic()
        with self.assertRaises(ocr.ReadingTimeExceeded), ocr.reading_guard(budget=0.4):
            with ocr._interruptible_wait(proc, 60):
                pass
        self.assertLess(time.monotonic() - started, 3)
        self.assertIsNotNone(proc.poll())

    def test_a_reading_that_finishes_returns_normally(self):
        proc = subprocess.Popen(
            [sys.executable, '-c', 'import sys; sys.stderr.write("aviso")'],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        with ocr.reading_guard(lambda: False), ocr._interruptible_wait(proc, 60) as error_string:
            self.assertEqual(error_string, b'aviso')

    def test_without_a_guard_only_the_old_timeout_counts(self):
        proc = sleeper()
        self.addCleanup(proc.kill)
        with self.assertRaisesRegex(RuntimeError, 'timeout'), ocr._interruptible_wait(proc, 0.4):
            pass

    @unittest.skipUnless(hasattr(os, 'getpriority'), 'prioridade de processo do POSIX')
    def test_tesseract_runs_with_low_priority(self):
        proc = sleeper(5)
        self.addCleanup(proc.kill)
        ocr._lower_priority(proc)
        self.assertGreaterEqual(os.getpriority(os.PRIO_PROCESS, proc.pid), 10)

    def test_no_new_reading_starts_after_cancelling(self):
        reader = mock.Mock()
        with self.assertRaises(ocr.AnalysisCancelled), ocr.reading_guard(lambda: True):
            ocr._run_tesseract(reader, 'imagem')
        reader.assert_not_called()


class TimeBudgetTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def test_a_file_past_its_time_comes_back_as_not_identified(self):
        pdf = image_only_pdf(self.tmp / 'contrato.pdf')
        with ocr.reading_guard(budget=0.001):
            time.sleep(0.01)
            result = ocr.analyze_document(pdf)
        self.assertEqual(result['document_type'], 'Não identificado')
        self.assertEqual(result['method'], ocr.TIME_EXCEEDED_METHOD)
        self.assertIsNone(result['parsed'])

    def test_a_partial_reading_is_kept_when_time_runs_out(self):
        """O tempo acabou no resgate de uma folha mal lida: fica a melhor leitura até ali (para revisar)."""
        pdf = image_only_pdf(self.tmp / 'folha.pdf')
        weak = (('1234', 'FULANO', None, 'documento'), 0.5, 0)

        def read_then_run_out(_path, _page, _context, attempts):
            attempts.append(weak)
            raise ocr.ReadingTimeExceeded

        with mock.patch.object(ocr, '_read_headers', side_effect=read_then_run_out):
            parsed, method, conf = ocr.analyze_pdf(pdf, 0, {'header': [], 'fast_page': None})
        self.assertEqual(parsed[0], '1234')
        self.assertEqual((method, conf), ('OCR', 0.5))

    def test_cancelling_is_never_swallowed_by_the_document_search(self):
        pdf = image_only_pdf(self.tmp / 'documento.pdf')
        with mock.patch.object(ocr, '_image_to_string', side_effect=ocr.AnalysisCancelled):
            with self.assertRaises(ocr.AnalysisCancelled):
                ocr._document_search_text(pdf)
            with self.assertRaises(ocr.AnalysisCancelled):
                ocr._document_search_text_exhaustive(pdf)

    def test_without_a_guard_there_is_no_time_limit(self):
        ocr.check_guard()  # fora da análise (autoteste, chamadas diretas): nada a interromper


class RunnerTests(unittest.TestCase):
    def collect(self, files, analyze, cancel=None, budget=None):
        events = []
        analysis_runner.run_analysis(
            files,
            {},
            lambda path, result: {'path': path, **result},
            lambda kind, data: events.append((kind, data)),
            cancel or threading.Event(),
            analyze=analyze,
            workers=2,
            budget=budget,
        )
        return events

    def test_a_cancelled_reading_leaves_the_file_pending_not_in_error(self):
        cancel = threading.Event()

        def analyze(path, _page):
            if path == 'b':
                cancel.set()
                ocr.check_guard()  # a leitura em andamento é interrompida
            return {'method': 'OCR'}

        events = self.collect(['a', 'b'], analyze, cancel)
        kinds = [kind for kind, _data in events]
        self.assertNotIn('error', kinds)
        self.assertNotIn('b', [data['path'] for kind, data in events if kind == 'result'])
        self.assertEqual(kinds[-1], 'finished')

    def test_each_reading_gets_the_time_budget(self):
        seen = []

        def analyze(_path, _page):
            should_stop, deadline = ocr._guard.state
            seen.append(deadline - time.monotonic())
            return {'method': 'OCR'}

        self.collect(['a'], analyze, budget=7)
        self.assertTrue(6 < seen[0] <= 7)
        self.collect(['a'], analyze)
        self.assertTrue(ocr.READ_BUDGET_SECONDS - 1 < seen[1] <= ocr.READ_BUDGET_SECONDS)

    def test_a_real_failure_is_still_reported(self):
        def analyze(_path, _page):
            raise RuntimeError('arquivo quebrado')

        events = self.collect(['a'], analyze)
        self.assertIn('error', [kind for kind, _data in events])


@unittest.skipUnless(HAS_QT, 'PySide6 não instalado')
class RenamerScreenTests(RenamerCase):
    """A tela, com o leitor falso de test_qt_renamer."""

    def test_verify_selected_gets_more_reading_time(self):
        files = self.load('folha100.pdf', 'folha200.pdf')
        budgets = []
        original = analysis_runner.run_analysis

        def spy(*args, **kwargs):
            budgets.append(kwargs.get('budget'))
            return original(*args, **kwargs)

        with mock.patch.object(analysis_runner, 'run_analysis', side_effect=spy):
            self.analyze_all()
            self.select(files[0])
            self.page.start_analysis(selected_only=True)
            self.wait_until(lambda: not self.page.analysis_running)
        self.assertEqual(budgets, [ocr.READ_BUDGET_SECONDS, ocr.RECHECK_BUDGET_SECONDS])

    def test_the_status_says_how_many_files_ran_out_of_time(self):
        self.load('folha100.pdf', 'contrato.pdf')

        def analyze(path, page):
            if 'contrato' in path:
                return {
                    'category': None,
                    'document_type': 'x',
                    'parsed': None,
                    'method': ocr.TIME_EXCEEDED_METHOD,
                    'conf': 0,
                }
            return fake_analyzer(path, page)

        self.page.analyze_function = analyze
        self.analyze_all()
        status = self.page.status_label.text()
        self.assertIn('1 arquivo(s) passaram de', status)
        self.assertIn('Verificar selecionados', status)


if __name__ == '__main__':
    unittest.main()
