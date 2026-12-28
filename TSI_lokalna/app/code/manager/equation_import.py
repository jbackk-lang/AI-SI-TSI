"""Bounded local material import; no automatic execution of OCR text."""
from pathlib import Path
import base64,io,json,sys,subprocess,tempfile,zipfile,xml.etree.ElementTree as ET

def extract(r):
 name=r.get('name','');ext=Path(name).suffix.lower()
 if ext not in ('.pdf','.txt','.md','.docx','.png','.jpg','.jpeg','.webp'):raise ValueError('PDF, TXT, MD, DOCX, PNG, JPG lub WEBP / PDF, TXT, MD, DOCX, PNG, JPG or WEBP.')
 try:data=base64.b64decode(r.get('content',''),validate=True)
 except (ValueError,TypeError):raise ValueError('Niepoprawny plik. / Invalid file.')
 if not 0<len(data)<=8*1024*1024:raise ValueError('Plik musi mieć do 8 MB. / File must be at most 8 MB.')
 page=int(r.get('page',1));pages=None;method='text';text=''
 if ext in ('.txt','.md'):
  try:text=data.decode('utf-8-sig')
  except UnicodeDecodeError:text=data.decode('cp1250')
 elif ext=='.docx':
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   if sum(v.file_size for v in z.infolist())>32*1024*1024:raise ValueError('DOCX po rozpakowaniu przekracza 32 MB. / Expanded DOCX exceeds 32 MB.')
   root=ET.fromstring(z.read('word/document.xml'));ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
   # Keep OMML math tokens alongside text; layout must still be reviewed.
   text='\n'.join(''.join(el.text or '' for el in paragraph.iter() if el.tag.endswith('}t')) for paragraph in root.findall('.//w:p',ns))
 elif ext=='.pdf':
  from pypdf import PdfReader
  reader=PdfReader(io.BytesIO(data));pages=len(reader.pages)
  if not 1<=page<=pages:raise ValueError('Nie ma tej strony PDF. / PDF page does not exist.')
  text=reader.pages[page-1].extract_text() or '';method='pdf_text'
 if ext in ('.png','.jpg','.jpeg','.webp') or ext=='.pdf' and not text.strip():
  if ext!='.pdf':
   from PIL import Image
   with Image.open(io.BytesIO(data)) as im:
    if im.width*im.height>20_000_000 or max(im.size)>4096:raise ValueError('Zmniejsz zdjęcie do 4096 px i 20 MP. / Resize image to 4096 px and 20 MP.')
  with tempfile.TemporaryDirectory(prefix='tsi-equation-') as folder:
   path=Path(folder)/('material'+ext);path.write_bytes(data)
   worker=Path(__file__).with_name('windows_ocr.ps1')
   result=subprocess.run(['C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(worker),'-ImagePath',str(path.resolve()),'-PageIndex',str(page-1)],capture_output=True,text=True,encoding='utf-8',timeout=40)
   if result.returncode:raise ValueError('Lokalny OCR nie odczytał pliku. Sprawdź język OCR Windows lub wklej tekst. / Local OCR could not read the file. Check Windows OCR language or paste text.')
   text=json.loads(result.stdout)['text'];method='windows_ocr'
 if len(text)>80000:raise ValueError('Wybrany materiał przekracza 80 000 znaków. / Selected material exceeds 80,000 characters.')
 if not text.strip():raise ValueError('Brak czytelnego tekstu. / No readable text.')
 return {'status':'extracted','text':text,'name':Path(name.replace('\\','/')).name,'page':page if ext=='.pdf' else None,'pages':pages,'method':method,'review_required':True}

if __name__=='__main__':
 try:print(json.dumps(extract(json.load(sys.stdin)),ensure_ascii=True))
 except Exception as e:print(json.dumps({'error':str(e)},ensure_ascii=True))
