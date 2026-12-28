from pathlib import Path
import argparse, hashlib, json, zipfile

NAMES = {'timdr_ai_core.py','timdr_workflow.py','vector_workflow.py','assistant.py','engine_worker.py','self_validation.py','chronoprocess.py'}
SKIP = {'.git','.venv','venv','__pycache__','node_modules','site-packages','.pytest_cache'}

def main():
    ap=argparse.ArgumentParser(description='Wyszukaj pliki TSI bez przesylania calego projektu')
    ap.add_argument('root', type=Path, help='Katalog oryginalnego TSI')
    ap.add_argument('--names',nargs='*',default=sorted(NAMES),help='Poszukiwane nazwy plikow')
    ap.add_argument('--zip',dest='output',default='TSI_WYBRANE_PLIKI.zip')
    ap.add_argument('--max-mb',type=int,default=20,help='Limit pojedynczego pliku')
    args=ap.parse_args()
    root=args.root.resolve()
    if not root.is_dir(): ap.error('Nie znaleziono katalogu: '+str(root))
    found=[]; errors=[]
    import os
    for directory, dirs, files in os.walk(root):
        dirs[:]=[d for d in dirs if d not in SKIP]
        for name in files:
            if name.lower() not in {n.lower() for n in args.names}: continue
            path=Path(directory)/name
            try:
                size=path.stat().st_size
                if size>args.max_mb*1024*1024:
                    errors.append(f'Pominieto za duzy plik: {path} ({size} B)'); continue
                data=path.read_bytes()
                found.append((path.relative_to(root).as_posix(),data))
            except (OSError,PermissionError) as exc: errors.append(f'{path}: {exc}')
    manifest={'root':str(root),'files':[{'path':p,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for p,b in found], 'warnings':errors}
    with zipfile.ZipFile(args.output,'w',zipfile.ZIP_DEFLATED) as z:
        for path,data in found: z.writestr(path,data)
        z.writestr('MANIFEST.json',json.dumps(manifest,indent=2,ensure_ascii=False))
    print(f'Znaleziono {len(found)} plikow. Archiwum: {args.output}')
    for f in manifest['files']: print(f['path'],f['bytes'],'B')
    for e in errors: print('UWAGA:',e)
    print('Przed udostepnieniem sprawdz zawartosc ZIP pod katem sekretow i danych prywatnych.')
if __name__=='__main__': main()
