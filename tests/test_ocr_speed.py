"""Leitura do cabeçalho sem trabalho à toa: para na primeira leitura completa e não lê a página inteira de uma folha.

Nas 20 folhas reais de teste, isso levou a análise de 63 s para 16 s com os mesmos resultados (matrícula, nome e
mês iguais em todas). Aqui o Tesseract é simulado, então a suíte roda sem ele.
"""

import errno
import os
import unittest
from unittest import mock

import pytesseract
from PIL import Image

import _source  # coloca a raiz do projeto no sys.path
from rdf.core import config, ocr
from test_ocr_behavior import FakeTesseract, TempDirTestCase, make_pdf, ocr_data

COMPLETE = 'Folha de ponto MARÇO/2026 Chapa/Nome 123456 MARIA FICTICIA SOUZA Admissão 01/01/2020'
NO_MONTH = 'Chapa/Nome 123456 MARIA FICTICIA SOUZA Admissão 01/01/2020'


class HeaderEarlyExitTests(TempDirTestCase):
    def analyze(self, replies):
        fake = FakeTesseract([ocr_data(text) for text in replies])
        path = make_pdf(self.tmp / 'folha.pdf')
        with (
            fake.patch('image_to_data'),
            fake.patch('image_to_string'),
            mock.patch.object(ocr, '_document_search_text', return_value='') as page_text,
        ):
            parsed, method, conf = ocr.analyze_pdf(path, 0, {'header': [], 'fast_page': None})
        return parsed, method, conf, fake.calls, page_text

    def test_a_complete_first_reading_stops_right_away(self):
        parsed, method, _conf, calls, page_text = self.analyze([COMPLETE])
        self.assertEqual(parsed[:3], ('123456', 'MARIA FICTICIA SOUZA', 'março'))
        self.assertEqual(method, 'OCR')
        self.assertEqual(len(calls), 1)
        page_text.assert_not_called()

    def test_a_variant_that_completes_the_reading_skips_the_rest(self):
        # 1ª leitura sem o mês; a 1ª variação traz o mês: nada mais é lido (nem o rodapé, nem a página inteira)
        parsed, _method, _conf, calls, page_text = self.analyze([NO_MONTH, COMPLETE])
        self.assertEqual(parsed[2], 'março')
        self.assertEqual(len(calls), 2)
        page_text.assert_not_called()

    def test_the_month_of_one_reading_completes_another(self):
        parsed, _method, _conf, calls, _page_text = self.analyze([NO_MONTH, 'MARÇO/2026 sem cabeçalho', COMPLETE])
        self.assertEqual(parsed[:3], ('123456', 'MARIA FICTICIA SOUZA', 'março'))
        self.assertLessEqual(len(calls), 3)

    def test_a_timesheet_header_already_read_skips_the_full_page_check(self):
        # topo lido sem o mês (incompleto); o rodapé não tem cabeçalho: não precisa ler a página inteira
        replies = [NO_MONTH, NO_MONTH, NO_MONTH, NO_MONTH, 'rodape qualquer']
        parsed, _method, _conf, _calls, page_text = self.analyze(replies)
        self.assertEqual(parsed[0], '123456')
        page_text.assert_not_called()

    def test_without_any_header_the_full_page_is_still_checked(self):
        _parsed, _method, _conf, _calls, page_text = self.analyze(['nada aqui'])
        page_text.assert_called()  # pode ser um atestado ou uma declaração


class TesseractThreadTests(unittest.TestCase):
    """Com mais de uma thread por Tesseract e várias leituras em paralelo, elas disputavam a CPU e o lote inteiro
    passava do tempo ("Tempo esgotado"): o valor que o sistema trouxer não pode desfazer o limite."""

    def test_each_tesseract_uses_one_thread_whatever_the_system_says(self):
        for system_value in (None, '1', '4', ''):
            with self.subTest(system_value=system_value), mock.patch.dict(os.environ):
                os.environ.pop('OMP_THREAD_LIMIT', None)
                if system_value is not None:
                    os.environ['OMP_THREAD_LIMIT'] = system_value
                config.configure_tesseract('/pasta/que/nao/existe')
                self.assertEqual(os.environ['OMP_THREAD_LIMIT'], '1')

    def test_the_tesseract_process_receives_the_limit(self):
        started = []

        def popen(args, **kwargs):
            started.append(dict(kwargs['env']))
            raise FileNotFoundError(errno.ENOENT, 'tesseract')

        with mock.patch.dict(os.environ, {'OMP_THREAD_LIMIT': '8'}):
            with self.assertLogs('rdf', 'INFO') as logs:
                config.configure_tesseract('/pasta/que/nao/existe')
            with (
                mock.patch('pytesseract.pytesseract.subprocess.Popen', side_effect=popen),
                self.assertRaises(pytesseract.TesseractNotFoundError),
            ):
                pytesseract.image_to_string(Image.new('RGB', (8, 8)))
        self.assertEqual(started[0]['OMP_THREAD_LIMIT'], '1')
        self.assertIn("OMP_THREAD_LIMIT='8'", logs.output[0])


if __name__ == '__main__':
    unittest.main()
