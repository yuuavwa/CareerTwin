import io
import unittest
from careertwin.imports import extract


class ParserTests(unittest.TestCase):
    def test_docx(self):
        from docx import Document
        doc=Document();doc.add_paragraph('中文季度总结：完成接口设计')
        buffer=io.BytesIO();doc.save(buffer)
        self.assertIn('中文季度总结',extract('resume.docx',buffer.getvalue()))

    def test_blank_pdf_fails_clearly(self):
        from pypdf import PdfWriter
        writer=PdfWriter();writer.add_blank_page(width=600,height=800)
        buffer=io.BytesIO();writer.write(buffer)
        with self.assertRaisesRegex(ValueError,'OCR'): extract('scan.pdf',buffer.getvalue())
