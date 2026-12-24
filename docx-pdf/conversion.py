"""Convert a DOCX copy to PDF without overwriting either existing file."""
from pathlib import Path
import errno
import os
import shutil
import signal
import stat
import subprocess
import tempfile
from zipfile import ZipFile, BadZipFile


def source_file(value):
    source=Path(value).expanduser().absolute()
    if source.suffix.lower()!='.docx' or not source.is_file():
        raise ValueError('Select a local DOCX file to convert.')
    try:
        with ZipFile(source) as archive:
            if not {'[Content_Types].xml','word/document.xml'}.issubset(archive.namelist()):
                raise ValueError('This file is not a readable Word DOCX document.')
    except BadZipFile:
        raise ValueError('This file is not a readable DOCX document, or it is password-protected.') from None
    return source


def publish_pdf(temporary,source):
    mode=stat.S_IMODE(source.stat().st_mode)&0o666
    temporary.chmod(mode)
    index=1
    while True:
        name=source.stem+('' if index==1 else f' ({index})')+'.pdf'
        destination=source.parent/name
        try:
            # Exclusive creation: an existing PDF is never replaced, even if
            # multiple conversions finish simultaneously.
            os.link(temporary,destination)
            return destination
        except FileExistsError:
            index+=1
        except OSError as exc:
            if exc.errno not in (errno.EPERM,errno.EOPNOTSUPP,errno.ENOSYS):raise
            try:fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,mode)
            except FileExistsError:
                index+=1;continue
            try:
                with os.fdopen(fd,'wb') as output, temporary.open('rb') as incoming:
                    shutil.copyfileobj(incoming,output)
                    output.flush();os.fsync(output.fileno())
                return destination
            except Exception:
                destination.unlink(missing_ok=True)
                raise


def convert(value,timeout=180):
    source=source_file(value)
    office='/usr/bin/libreoffice' if Path('/usr/bin/libreoffice').is_file() else shutil.which('libreoffice')
    if not office:raise RuntimeError('LibreOffice is missing. Install libreoffice-writer and try again.')
    # The isolated profile avoids attaching to or closing an existing Writer
    # session. A temporary output folder prevents LibreOffice overwriting PDFs.
    with tempfile.TemporaryDirectory(prefix='.docx-to-pdf-',dir=source.parent) as work:
        work=Path(work);output=work/'output';output.mkdir()
        incoming=work/'input';incoming.mkdir()
        copy=incoming/source.name
        shutil.copy2(source,copy)
        profile=work/'profile'
        command=[office,'-env:UserInstallation='+profile.as_uri(),'--headless','--nologo',
                 '--nodefault','--norestore','--convert-to','pdf:writer_pdf_Export',
                 '--outdir',str(output),str(copy)]
        process=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                 text=True,start_new_session=True)
        try:log,_=process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:os.killpg(process.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                process.communicate()
            raise RuntimeError('The conversion timed out. The original DOCX was kept.') from None
        pdfs=list(output.glob('*.pdf'))
        if process.returncode or len(pdfs)!=1:
            detail=(log or '').strip()[-700:]
            raise RuntimeError('LibreOffice could not convert this document.'+('\n'+detail if detail else ''))
        with pdfs[0].open('rb') as stream:
            if stream.read(5)!=b'%PDF-':raise RuntimeError('The converter did not produce a valid PDF file.')
        return publish_pdf(pdfs[0],source)
