import json,shutil
from pathlib import Path
ROOT=Path(__file__).parent
APP=Path('C:/Users/jback/Downloads/a/AI-SI-TSI')
target=APP/'podglad_tsi_live.ps1'
backup=APP/'archiwum/podglad_przed_20261101.ps1'
backup.parent.mkdir(exist_ok=True)
if target.exists() and not backup.exists():shutil.copy2(target,backup)
target.write_text((ROOT/'podglad_tsi_current.ps1').read_text(encoding='utf-8'),encoding='utf-8-sig')
(APP/'podglad_tsi_config.json').write_text(json.dumps(dict(training_root=str(ROOT/'tsi_rebuild_20261028')),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
(APP/'PODGLAD_NAUKI_TSI.bat').write_bytes(b'@echo off\r\nchcp 65001 >nul\r\npowershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0podglad_tsi_live.ps1"\r\nif errorlevel 1 pause\r\n')
print(str(APP/'PODGLAD_NAUKI_TSI.bat'))
