from pathlib import Path
import hashlib
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile
from xml.sax.saxutils import escape
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from conversion import convert,source_file


def make_docx(path,text):
    with ZipFile(path,'w') as archive:
        archive.writestr('[Content_Types].xml','''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>''')
        archive.writestr('_rels/.rels','''<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>''')
        archive.writestr('word/document.xml','''<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>'''+escape(text)+'''</w:t></w:r></w:p></w:body></w:document>''')


class ConversionTests(unittest.TestCase):
    def test_pdf_content_source_unchanged_and_collision(self):
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'A report with spaces.DOCX'
            make_docx(source,'DOCX conversion verification 2026')
            source.chmod(0o600)
            before=hashlib.sha256(source.read_bytes()).hexdigest()
            before_mtime=source.stat().st_mtime_ns
            output=convert(source)
            self.assertEqual(output,source.with_suffix('.pdf'))
            text=subprocess.check_output(['/usr/bin/pdftotext',str(output),'-'],text=True)
            self.assertIn('DOCX conversion verification 2026',text)
            self.assertEqual(output.stat().st_mode&0o777,0o600)
            pdf_before=output.read_bytes()
            second=convert(source)
            self.assertEqual(second.name,'A report with spaces (2).pdf')
            self.assertEqual(output.read_bytes(),pdf_before)
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(),before)
            self.assertEqual(source.stat().st_mtime_ns,before_mtime)
            self.assertFalse(list(source.parent.glob('.docx-to-pdf-*')))

    def test_reject_invalid_and_malformed(self):
        with tempfile.TemporaryDirectory() as temp:
            file=Path(temp)/'text.txt';file.write_text('hello')
            with self.assertRaises(ValueError):source_file(file)
            malformed=Path(temp)/'broken.docx';malformed.write_bytes(b'not a Word document')
            with self.assertRaises(ValueError):convert(malformed)
            self.assertEqual(malformed.read_bytes(),b'not a Word document')
            self.assertFalse(list(Path(temp).glob('*.pdf')))



    def test_provider_scope_and_pdf_submenu(self):
        import gi
        gi.require_version('Nautilus','3.0')
        spec=importlib.util.spec_from_file_location('docx_menu',Path(__file__).resolve().parents[1]/'nautilus-docx-pdf.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        class Info:
            def __init__(self,uri,directory=False):self.uri=uri;self.directory=directory
            def get_uri(self):return self.uri
            def is_directory(self):return self.directory
        provider=module.GlassDocxPdf()
        for uri,directory,expected in [('file:///tmp/report.DOCX',False,1),
                                       ('file:///tmp/report.pdf',False,0),
                                       ('file:///tmp/folder.docx',True,0),
                                       ('smb://host/report.docx',False,0)]:
            items=provider.get_file_items(None,[Info(uri,directory)])
            self.assertEqual(len(items),expected)
            if items:
                self.assertEqual(items[0].get_property('label'),'Convert')
                self.assertEqual(items[0].get_property('menu').get_items()[0].get_property('label'),'PDF')
        self.assertEqual(provider.get_file_items(None,[]),[])


if __name__=="__main__":unittest.main()
