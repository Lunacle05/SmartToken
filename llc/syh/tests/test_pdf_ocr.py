"""PDF OCR boundary tests use real PDFs; only external subprocesses are faked."""
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

from syh.src import materials
from syh.src.contracts import ContractError
from syh.tests.test_materials import attachment, form_pdf, pdf, png


def scanned_pdf(pages=1, text='HOMEWORK REVENUE 42'):
    from PIL import Image
    picture = Image.open(io.BytesIO(png(text))).convert('RGB')
    output = io.BytesIO()
    picture.save(output, format='PDF', save_all=True, append_images=[picture] * (pages - 1))
    return output.getvalue()


def mixed_pdf():
    from pypdf import PdfReader, PdfWriter
    writer = PdfWriter()
    writer.add_page(PdfReader(io.BytesIO(pdf(('Actual first-page instructions',)))).pages[0])
    writer.add_page(PdfReader(io.BytesIO(scanned_pdf())).pages[0])
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def fake_pdf_processes(*, ocr_text='扫描作业 42\n', render_error=None, ocr_error=None):
    raster = png('HOMEWORK REVENUE 42')

    def run(command, **options):
        if command[0] == sys.executable:
            if render_error:
                raise render_error
            if not options['input'].startswith(b'%PDF-') or options['timeout'] <= 0:
                raise AssertionError('Renderer requires PDF stdin and a process timeout')
            return subprocess.CompletedProcess(command, 0, stdout=raster)
        if command == ['tesseract', '--list-langs']:
            return subprocess.CompletedProcess(command, 0, stdout=b'eng\nchi_sim\n')
        if command[0:3] != ['tesseract', 'stdin', 'stdout']:
            raise AssertionError('Unexpected external command')
        if not options['input'].startswith(b'\x89PNG\r\n\x1a\n') or options['timeout'] <= 0:
            raise AssertionError('OCR requires PNG stdin and a process timeout')
        if command[-2:] != ['-l', 'eng+chi_sim']:
            raise AssertionError('OCR must use configured verified language data')
        if ocr_error:
            raise ocr_error
        return subprocess.CompletedProcess(command, 0, stdout=ocr_text.encode('utf-8'))

    return run


@unittest.skipUnless(importlib.util.find_spec('pypdf') and importlib.util.find_spec('PIL'),
                     'PDF/Pillow dependencies unavailable')
class PDFOCRTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {'SMARTTOKEN_OCR_LANGUAGES': 'eng+chi_sim'})
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def extract(self, data):
        return materials.extract_materials([attachment('assignment.pdf', data)])

    def test_text_pdf_avoids_external_processes_and_reports_page_coverage(self):
        with patch.object(materials.subprocess, 'run', side_effect=AssertionError('text needs no OCR')):
            result = self.extract(pdf(('First instructions', 'Second instructions')))
        self.assertEqual(result['extracted_text_chars'], 37)
        self.assertEqual(result['sources'][0]['text_coverage'], {
            'unit': 'page', 'total': 2, 'with_text': 2, 'native_text': 2, 'ocr_text': 0,
            'without_text': 0, 'status': 'all_pages_have_text',
        })

    def test_scanned_pdf_provides_actual_ocr_text_with_page_and_review_status(self):
        with patch.object(materials.shutil, 'which', return_value='tesseract'):
            with patch.object(materials.subprocess, 'run', side_effect=fake_pdf_processes()):
                result = self.extract(scanned_pdf())
        source = result['sources'][0]
        body = json.loads(result['context_text'].splitlines()[1])
        self.assertEqual(body['sources'][0]['segments'][0]['text'], '扫描作业 42\n')
        self.assertEqual(result['extracted_text_chars'], 8)
        self.assertEqual(source['references'][0]['page'], 1)
        self.assertEqual(source['references'][0]['extraction_status'], 'ocr_text_unverified')
        self.assertEqual(source['text_coverage']['ocr_text'], 1)
        self.assertEqual(source['ocr_languages'], ['eng', 'chi_sim'])
        self.assertEqual(source['extraction_method'], 'pypdf-text+tesseract-ocr')
        self.assertTrue(result['requires_review'])
        for warning in ('OCR_TEXT_UNVERIFIED', 'PDF_VISUAL_LAYOUT_UNVERIFIED', 'PDF_NON_TEXT_CONTENT_UNVERIFIED'):
            self.assertIn(warning, result['warnings'])
        self.assertNotIn('PDF_PAGE_WITHOUT_TEXT', result['warnings'])

    def test_mixed_pdf_keeps_native_text_when_ocr_dependency_is_unavailable(self):
        with patch.object(materials.shutil, 'which', return_value=None):
            result = self.extract(mixed_pdf())
        self.assertIn('Actual first-page instructions', result['context_text'])
        self.assertEqual(result['sources'][0]['references'][1]['extraction_status'], 'ocr_unavailable')
        self.assertEqual(result['sources'][0]['text_coverage']['without_text'], 1)
        self.assertEqual(result['sources'][0]['text_coverage']['status'], 'partial')
        self.assertIn('PDF_OCR_UNAVAILABLE', result['warnings'])
        self.assertIn('PDF_PAGE_WITHOUT_TEXT', result['warnings'])

    def test_mixed_pdf_preserves_native_text_after_render_or_ocr_timeout(self):
        for failure in ('render_error', 'ocr_error'):
            with self.subTest(failure=failure):
                with patch.object(materials.shutil, 'which', return_value='tesseract'):
                    with patch.object(materials.subprocess, 'run', side_effect=fake_pdf_processes(
                            **{failure: subprocess.TimeoutExpired('local-process', 15)})):
                        result = self.extract(mixed_pdf())
                self.assertIn('Actual first-page instructions', result['context_text'])
                self.assertIn('PDF_OCR_TIMEOUT', result['warnings'])
                self.assertEqual(result['sources'][0]['text_coverage']['status'], 'partial')

    def test_language_probe_timeout_never_sends_unverified_languages_to_later_page(self):
        delegate = fake_pdf_processes()
        probes = 0

        def recover_language_probe(command, **options):
            nonlocal probes
            if command == ['tesseract', '--list-langs']:
                probes += 1
                if probes == 1:
                    raise subprocess.TimeoutExpired(command, 5)
            return delegate(command, **options)

        with patch.object(materials.shutil, 'which', return_value='tesseract'):
            with patch.object(materials.subprocess, 'run', side_effect=recover_language_probe):
                result = self.extract(scanned_pdf(pages=2))
        self.assertEqual(result['sources'][0]['references'][0]['extraction_status'], 'ocr_timeout')
        self.assertEqual(result['sources'][0]['references'][1]['extraction_status'], 'ocr_text_unverified')
        self.assertEqual(result['sources'][0]['ocr_languages'], ['eng', 'chi_sim'])
        self.assertEqual(result['extracted_text_chars'], 8)

    def test_missing_ocr_on_all_scanned_pages_has_actionable_unavailable_message(self):
        with patch.object(materials.shutil, 'which', return_value=None):
            with self.assertRaises(ContractError) as caught:
                self.extract(scanned_pdf())
        self.assertEqual(caught.exception.code, 'MATERIAL_EMPTY_TEXT')
        self.assertIn('unavailable', str(caught.exception))
        self.assertIn('searchable PDF', str(caught.exception))

    def test_oversized_source_image_is_not_rasterized(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import NameObject, NumberObject
        writer = PdfWriter()
        writer.add_page(PdfReader(io.BytesIO(mixed_pdf())).pages[0])
        writer.add_page(PdfReader(io.BytesIO(scanned_pdf())).pages[0])
        image = next(iter(writer.pages[1]['/Resources']['/XObject'].values())).get_object()
        image[NameObject('/Width')] = NumberObject(100_000)
        output = io.BytesIO()
        writer.write(output)
        with patch.object(materials.subprocess, 'run', side_effect=AssertionError('unsafe image cannot rasterize')):
            result = self.extract(output.getvalue())
        self.assertIn('Actual first-page instructions', result['context_text'])
        self.assertIn('PDF_OCR_PIXEL_LIMIT', result['warnings'])
        self.assertEqual(result['sources'][0]['text_coverage']['without_text'], 1)

    def test_ninth_scanned_page_is_not_fabricated_or_ocr_processed(self):
        with patch.object(materials.shutil, 'which', return_value='tesseract'):
            with patch.object(materials.subprocess, 'run', side_effect=fake_pdf_processes()) as runner:
                result = self.extract(scanned_pdf(pages=9))
        self.assertEqual(sum(call.args[0][0] == sys.executable for call in runner.call_args_list), 8)
        source = result['sources'][0]
        self.assertEqual(source['text_coverage']['ocr_text'], 8)
        self.assertEqual(source['text_coverage']['without_text'], 1)
        self.assertEqual(source['references'][-1]['page'], 9)
        self.assertEqual(source['references'][-1]['extraction_status'], 'ocr_page_limit')
        self.assertIn('PDF_OCR_PAGE_LIMIT', result['warnings'])
        body = json.loads(result['context_text'].splitlines()[1])
        self.assertEqual(body['sources'][0]['segments'][-1]['text'], '')

    def test_empty_scan_fails_informatively_without_placeholder_content(self):
        with patch.object(materials.shutil, 'which', return_value='tesseract'):
            with patch.object(materials.subprocess, 'run', side_effect=fake_pdf_processes(ocr_text='\n')):
                with self.assertRaises(ContractError) as caught:
                    self.extract(scanned_pdf())
        self.assertEqual(caught.exception.code, 'MATERIAL_EMPTY_TEXT')
        self.assertIn('OCR', str(caught.exception))

    def test_total_raster_pixel_budget_leaves_remaining_page_explicitly_unread(self):
        with patch.object(materials, 'MAX_PDF_OCR_TOTAL_PIXELS', 144_000, create=True):
            with patch.object(materials.shutil, 'which', return_value='tesseract'):
                with patch.object(materials.subprocess, 'run', side_effect=fake_pdf_processes()) as runner:
                    result = self.extract(scanned_pdf(pages=2))
        self.assertEqual(sum(call.args[0][0] == sys.executable for call in runner.call_args_list), 1)
        self.assertEqual(result['sources'][0]['text_coverage']['without_text'], 1)
        self.assertIn('PDF_OCR_PIXEL_LIMIT', result['warnings'])

    def test_invalid_renderer_output_is_not_sent_to_ocr(self):
        delegate = fake_pdf_processes()

        def invalid_render(command, **options):
            if command[0] == sys.executable:
                return subprocess.CompletedProcess(command, 0, stdout=b'not-a-PNG')
            if command[1] != '--list-langs':
                raise AssertionError('Invalid raster must never reach OCR')
            return delegate(command, **options)

        with patch.object(materials.shutil, 'which', return_value='tesseract'):
            with patch.object(materials.subprocess, 'run', side_effect=invalid_render):
                result = self.extract(mixed_pdf())
        self.assertIn('Actual first-page instructions', result['context_text'])
        self.assertIn('PDF_OCR_FAILED', result['warnings'])

    def test_nested_image_xobject_remains_unverified(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import DictionaryObject, NameObject, NumberObject, DecodedStreamObject
        writer = PdfWriter()
        writer.add_page(PdfReader(io.BytesIO(form_pdf(b'BT /F1 12 Tf 20 200 Td (Nested caption) Tj ET', nested=True))).pages[0])
        outer = writer.pages[0]['/Resources']['/XObject']['/Form1']
        inner = outer['/Resources']['/XObject']['/Nested']
        image = DecodedStreamObject()
        image.set_data(b'\x00\x00\x00')
        image.update({NameObject('/Type'): NameObject('/XObject'), NameObject('/Subtype'): NameObject('/Image'),
                      NameObject('/Width'): NumberObject(1), NameObject('/Height'): NumberObject(1),
                      NameObject('/ColorSpace'): NameObject('/DeviceRGB'), NameObject('/BitsPerComponent'): NumberObject(8)})
        inner['/Resources'][NameObject('/XObject')] = DictionaryObject({NameObject('/I1'): writer._add_object(image)})
        output = io.BytesIO()
        writer.write(output)
        result = self.extract(output.getvalue())
        self.assertIn('Nested caption', result['context_text'])
        self.assertIn('PDF_NON_TEXT_CONTENT_UNVERIFIED', result['warnings'])
        self.assertTrue(result['requires_review'])

    @unittest.skipUnless(shutil.which('tesseract') and importlib.util.find_spec('pypdfium2'),
                         'local Tesseract/PDFium unavailable')
    def test_real_scanned_pdf_ocr_extracts_text_and_keeps_page_review(self):
        with patch.dict(os.environ, {'SMARTTOKEN_OCR_LANGUAGES': 'eng'}):
            result = self.extract(scanned_pdf())
        self.assertIn('42', result['context_text'])
        self.assertEqual(result['sources'][0]['references'][0]['page'], 1)
        self.assertEqual(result['sources'][0]['text_coverage']['ocr_text'], 1)
        self.assertIn('OCR_TEXT_UNVERIFIED', result['warnings'])
        self.assertIn('PDF_VISUAL_LAYOUT_UNVERIFIED', result['warnings'])
        self.assertTrue(result['requires_review'])


@unittest.skipUnless(importlib.util.find_spec('pypdfium2') and importlib.util.find_spec('PIL'),
                     'PDFium/Pillow dependencies unavailable')
class PDFRasterProcessTests(unittest.TestCase):
    def test_real_renderer_outputs_bounded_readable_page_image(self):
        from PIL import Image, ImageStat
        helper = Path(materials.__file__).with_name('_pdf_raster.py')
        completed = subprocess.run([sys.executable, str(helper), '0', '150000', '1000'],
                                   input=scanned_pdf(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   timeout=15, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr.decode(errors='replace'))
        with Image.open(io.BytesIO(completed.stdout)) as picture:
            self.assertLessEqual(picture.width * picture.height, 150_000)
            self.assertLessEqual(max(picture.size), 1000)
            self.assertGreater(ImageStat.Stat(picture.convert('L')).stddev[0], 10)

    def test_real_renderer_rejects_invalid_page_without_source_disclosure(self):
        helper = Path(materials.__file__).with_name('_pdf_raster.py')
        completed = subprocess.run([sys.executable, str(helper), '99', '150000', '1000'],
                                   input=scanned_pdf(text='PRIVATE ASSIGNMENT'), stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, timeout=15, check=False)
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, b'')
        self.assertNotIn(b'PRIVATE', completed.stderr)


if __name__ == '__main__':
    unittest.main()
