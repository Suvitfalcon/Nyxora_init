"""Bounded extraction. Failed/skipped reads never mean 'no secrets'."""
from pathlib import Path
import os
from .scanner import MAX_TEXT

EXTENSIONS = {'.py','.js','.jsx','.ts','.tsx','.json','.yaml','.yml','.toml','.ini','.cfg','.conf','.config','.properties','.java','.cs','.go','.rb','.php','.sh','.ps1','.sql','.xml','.env','.txt','.ipynb','.tf','.tfvars','.kt','.swift','.html','.css','.md','.c','.cpp','.h','.pem','.key','.log','.pdf','.docx'}
NAMES = {'.npmrc','.pypirc','Dockerfile','credentials','config'}
SKIP = {'.git','.venv','venv','node_modules','dist','build','.next','__pycache__','.pytest_cache','.idea','coverage'}
MAX_FILES = 5000

class ScanSkipped(Exception):
    pass

def eligible(path: Path):
    return (path.suffix.lower() in EXTENSIONS or path.name in NAMES or path.name.startswith('.env')) and not any(p in SKIP for p in path.parts)

def files_in(folder: Path):
    def failed(error):
        raise error
    for base, dirs, files in os.walk(folder, followlinks=False, onerror=failed):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not (Path(base)/d).is_symlink() and not getattr(Path(base)/d,'is_junction',lambda:False)())
        for name in sorted(files):
            p = Path(base)/name
            if eligible(p) and not p.is_symlink():
                yield p

def extract(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ScanSkipped('File unavailable or symbolic link')
    limit = 5_000_000 if path.suffix.lower() in ('.pdf','.docx') else 1_000_000
    if path.stat().st_size > limit:
        raise ScanSkipped('File exceeds size limit')
    try:
        suffix = path.suffix.lower()
        if suffix == '.pdf':
            import logging
            logger=logging.getLogger('pypdf')
            if not any(isinstance(h,logging.NullHandler) for h in logger.handlers):
                logger.addHandler(logging.NullHandler())
            logger.propagate=False
            from pypdf import PdfReader
            reader = PdfReader(path)
            if reader.is_encrypted:
                raise ScanSkipped('Encrypted PDF is not supported')
            if len(reader.pages)>100:
                raise ScanSkipped('PDF exceeds 100 pages')
            parts=[]
            for page in reader.pages:
                parts.append(page.extract_text() or '')
                if sum(map(len,parts))>MAX_TEXT:
                    raise ScanSkipped('Extracted text exceeds limit')
            text='\n'.join(parts)
            if not text.strip():
                raise ScanSkipped('PDF has no extractable text; OCR is not included')
        elif suffix == '.docx':
            import zipfile
            with zipfile.ZipFile(path) as archive:
                if sum(x.file_size for x in archive.infolist())>20_000_000:
                    raise ScanSkipped('DOCX expanded size exceeds limit')
            from docx import Document
            doc=Document(path)
            parts=[p.text for p in doc.paragraphs]
            for table in doc.tables:
                parts.extend(' | '.join(c.text for c in row.cells) for row in table.rows)
            for section in doc.sections:
                parts.extend(p.text for p in section.header.paragraphs)
                parts.extend(p.text for p in section.footer.paragraphs)
            text='\n'.join(parts)
        else:
            raw=path.read_bytes()
            if len(raw)>limit:
                raise ScanSkipped('File grew beyond size limit')
            if raw.startswith((b'\xff\xfe',b'\xfe\xff')):
                text=raw.decode('utf-16')
            else:
                if b'\x00' in raw:
                    raise ScanSkipped('Binary file')
                text=raw.decode('utf-8-sig')
        if len(text)>MAX_TEXT:
            raise ScanSkipped('Text exceeds 256,000 characters')
        return text
    except ImportError:
        raise ScanSkipped('Document support not installed; run start_windows.bat') from None
    except ScanSkipped:
        raise
    except Exception:
        raise ScanSkipped('Could not safely extract text') from None
