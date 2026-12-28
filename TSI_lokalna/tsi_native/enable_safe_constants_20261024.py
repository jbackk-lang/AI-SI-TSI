from pathlib import Path
import ast,shutil,subprocess
roots=[Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app/code/manager'))),Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/integrated_math/code/manager')))]
for root in roots:
 for name in ['geometry_inverse.py','geometry_measurements.py']:
  path=root/name;backup=root/'archive-before-formula-constants-20261024'/name;backup.parent.mkdir(exist_ok=True)
  if not backup.exists():shutil.copy2(path,backup)
  text=path.read_text(encoding='utf-8')
  if name=='geometry_inverse.py':
   old="names={'pi':s.pi,**(names or {})};restrictions=[]";new="names={'pi':s.pi,'e':s.E,'E':s.E,**(names or {})};restrictions=[]"
  else:
   old="if not match or not(match['co'] or match['pi']):raise ValueError('Podaj liczbę albo współczynnik pi, np. 12,5 lub 4*pi.')"
   new="""if not match or not(match['co'] or match['pi']):
        from academic import expression as constant_expression
        result=constant_expression(text)
        if result.free_symbols or result.is_real is not True or result.is_finite is not True or abs(result)>10**12:raise ValueError('Podaj skończoną liczbę rzeczywistą bez niewiadomych / Enter a finite real number without unknowns.')
        return result"""
  assert old in text;text=text.replace(old,new,1);ast.parse(text);path.write_text(text,encoding='utf-8')
python=(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'python/python.exe'))
for root in roots:
 command="import sympy as s;from geometry_measurements import number;from geometry_inverse import expression;assert number('4*pi')==4*s.pi;assert number('sqrt(2)')==s.sqrt(2);assert number('e')==s.E;assert expression('e')[0]==s.E;\ntry:number('x+1')\nexcept ValueError:pass\nelse:raise AssertionError('variable accepted')\nprint('5/5: pi, sqrt, e and variable rejection')"
 subprocess.run([python,'-X','utf8','-B','-c',command],cwd=root,check=True)
