import tempfile
import unittest
from pathlib import Path
import fitz
from PIL import Image

import _source  # coloca a raiz do projeto no sys.path
from rdf.core.io_files import validate_input_content


class ContentValidationTests(unittest.TestCase):
    def test_rejects_mp4_renamed_as_pdf(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'video.pdf'
            path.write_bytes(b'\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp41isom')
            with self.assertRaisesRegex(ValueError, 'vídeo MP4'):
                validate_input_content(path)

    def test_rejects_arbitrary_content_renamed_as_pdf(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'falso.pdf'
            path.write_bytes(b'isto nao e um pdf')
            with self.assertRaisesRegex(ValueError, 'não é um PDF válido'):
                validate_input_content(path)

    def test_accepts_real_pdf(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'real.pdf'
            document = fitz.open()
            document.new_page()
            document.save(path)
            document.close()
            self.assertEqual(validate_input_content(path), 'PDF')

    def test_accepts_pdf_with_bytes_before_the_header(self):
        # Alguns scanners gravam bytes antes do %PDF-; os leitores (e o PyMuPDF) abrem o arquivo normalmente
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'scanner.pdf'
            document = fitz.open()
            document.new_page()
            path.write_bytes(b'LIXO DO SCANNER\r\n' + document.tobytes())
            document.close()
            self.assertEqual(validate_input_content(path), 'PDF')

    def test_still_rejects_text_that_only_mentions_the_header(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'falso.pdf'
            path.write_bytes(b'um texto qualquer que cita %PDF-1.7 mas nao e um PDF')
            with self.assertRaisesRegex(ValueError, 'inválido ou corrompido'):
                validate_input_content(path)

    def test_accepts_png_with_png_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'imagem.png'
            Image.new('RGB', (2, 2), 'white').save(path, 'PNG')
            self.assertEqual(validate_input_content(path), 'PNG')

    def test_accepts_valid_png_content_named_jpeg(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'imagem.jpeg'
            Image.new('RGB', (2, 2), 'white').save(path, 'PNG')
            self.assertEqual(validate_input_content(path), 'PNG')

    def test_rejects_non_image_named_jpeg(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'falso.jpeg'
            path.write_bytes(b'not an image')
            with self.assertRaisesRegex(ValueError, 'não é uma imagem válida'):
                validate_input_content(path)
