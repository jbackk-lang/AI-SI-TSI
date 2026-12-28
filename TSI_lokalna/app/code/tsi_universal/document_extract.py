"""Isolated local extraction, partial batch success, per-page provenance."""
from pathlib import Path
import sys,json,hashlib,zipfile,os,subprocess
sys.path.insert(0,str(Path(__file__).parent/'modules'))
extra=Path(__file__).parent/'.python-extra-path'
if extra.exists():sys.path.append(extra.read_text(encoding='utf-8-sig').strip())
from si_docs import load
def extract(path):
    path=Path(path);paragraphs=[];warnings=[];formulas=[]
    if path.suffix.lower()=='.doc':
        process=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(Path(__file__).parent/'doc_legacy_reader.ps1')],env=dict(os.environ,TSI_DOCUMENT_INPUT=str(path.resolve())),capture_output=True,text=True,encoding='utf-8',timeout=40)
        try:result=json.loads(process.stdout.lstrip('\ufeff'))
        except ValueError:raise ValueError('Czytnik DOC jest niedostępny. Zapisz plik jako DOCX lub TXT.')
        if result.get('error'):raise ValueError(result['error'])
        paragraphs=[[f'{path.name}, akapit {i}',text] for i,text in enumerate(result['text'].splitlines(),1) if text.strip()];reader=result['reader'];formulas=result.get('formulas',[])
    elif path.suffix.lower()=='.pdf':
        from muz_pdf_reader import _open,_tables
        with _open(path,None) as pdf:
            if len(pdf.pages)>400:raise ValueError('PDF przekracza 400 stron.')
            for i,page in enumerate(pdf.pages,1):
                text=page.extract_text() or ''
                if text.strip():paragraphs.append([f'{path.name}, strona {i}',text])
                else:warnings.append(f'Strona {i}: brak tekstu; skan wymaga OCR.')
                for table in _tables(type('PageGroup',(),{'pages':[page]})()):
                    paragraphs.append([f'{path.name}, strona {i}, tabela',' | '.join(table)])
        if not paragraphs:raise ValueError('PDF nie zawiera odczytywalnego tekstu; skan wymaga OCR.')
        reader='TSI-MUZ/pdfplumber'
    else:
        if path.suffix.lower()=='.docx':
            with zipfile.ZipFile(path) as z:
                if sum(i.file_size for i in z.infolist())>32*1024*1024:raise ValueError('Rozpakowany DOCX przekracza 32 MB.')
                from document_math import docx_paragraphs
                paragraphs,formulas=docx_paragraphs(z.read('word/document.xml'),path.name)
            reader='TSI/DOCX-OMML'
        else:paragraphs=load(path);reader='TSI/si_docs'
    if not paragraphs:raise ValueError('Dokument nie zawiera tekstu.')
    if sum(len(t) for _,t in paragraphs)>2000000:raise ValueError('Tekst dokumentu przekracza 2 mln znaków.')
    return {'name':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'paragraphs':paragraphs,'reader':reader,'warnings':warnings,'formulas':formulas}
if __name__=='__main__':
    request=json.load(sys.stdin);rows=[]
    for filename in request['paths']:
        try:rows.append({'status':'ok',**extract(filename)})
        except Exception as exc:rows.append({'status':'error','name':Path(filename).name,'error':str(exc)})
    print(json.dumps({'files':rows},ensure_ascii=True))
