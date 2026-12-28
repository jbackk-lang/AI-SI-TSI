"""PDF opening and table extraction adapted from local TSI-MUZ/muz/adapter/pdf_import.py. Bank transaction interpretation is not imported."""
from pathlib import Path
import re

class PdfError(ValueError):
    pass

class PdfPasswordNeeded(PdfError):
    pass

class PdfScanned(PdfError):
    pass

def _open(path, password):
    try:
        import pdfplumber
    except ImportError as exc:
        raise PdfError('do czytania PDF potrzebna jest biblioteka pdfplumber (run.bat instaluje ja sam)') from exc
    try:
        return pdfplumber.open(str(path), password=password or '')
    except Exception as exc:
        name = (exc.__class__.__name__ + ' ' + repr(exc) + ' ' + repr(getattr(exc, 'args', ''))).lower()
        if 'password' in name or 'encrypt' in name or 'pdfpassword' in name:
            raise PdfPasswordNeeded(f'{Path(path).name}: PDF zabezpieczony hasłem') from None
        raise PdfError(f'{Path(path).name}: nie da się otworzyć PDF ({exc.__class__.__name__})') from None

def _tables(pdf) -> list[list[str]]:
    rows = []
    for page in pdf.pages:
        for t in page.extract_tables() or []:
            for r in t:
                cells = [re.sub('\\s+', ' ', c or '').strip() for c in r]
                if sum((1 for c in cells if c)) >= 3:
                    rows.append(cells)
    return rows
