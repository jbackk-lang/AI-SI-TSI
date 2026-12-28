"""Read-only generation observer: never turns generated replies into training data."""
import argparse,json,time,torch
from pathlib import Path
from native_generator import Generator
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--run',required=True);parser.add_argument('--max-seconds',type=int,default=9000);args=parser.parse_args();R=(W/args.run).resolve();assert R.is_relative_to(W)
O=R/'actual-replies';O.mkdir(exist_ok=True);torch.set_num_threads(1)
def inspect(path,label):
 cp=torch.load(path,map_location='cpu',weights_only=True);model=Generator(**cp['config']);model.load_state_dict({k.removeprefix('backbone.'):v for k,v in cp['weights'].items() if k.startswith('backbone.')});model.eval();tok=Tokenizer.from_str(cp['tokenizer_json']);out=[]
 def answer(text):
  ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(text).ids+[tok.token_to_id('[ASSISTANT]')]
  if len(ids)>=model.config['context']:return dict(text='',termination='context_overflow')
  generated=[];ended=False
  with torch.inference_mode():
   for _ in range(min(128,model.config['context']-len(ids))):
    token=int(model(torch.tensor([ids]))[0,-1].argmax())
    if token==tok.token_to_id('[EOS]'):ended=True;break
    ids.append(token);generated.append(token)
  return dict(text=tok.decode(generated),termination='model_eos' if ended else 'budget_or_context')
 for question in ['Cześć, masz czas porozmawiać?','Chcę napisać opowiadanie o ratowaniu drzewa. Jak zacząć?','Czym jest programowanie? Wyjaśnij prosto.','O której jest moje spotkanie?']:
  reply=answer(question);out.append(dict(kind='free',user=question,**reply))
 history=[]
 for question in ['Mam na imię Ewa. Jutro pojadę do Gdańska.','Zmieniłam termin na pojutrze.','Jak mam na imię i jaki plan teraz obowiązuje?']:
  prompt='\n'.join([p for turn in history for p in ['Użytkownik: '+turn['user'],'TSI: '+turn['assistant']]]+['Użytkownik: '+question]);reply=answer(prompt);history.append(dict(user=question,assistant=reply['text']));out.append(dict(kind='actual_conversation',user=question,**reply))
 result=dict(checkpoint=str(path.relative_to(W)),label=label,solver_used=False,reply_replacement=False,added_to_training=False,outputs=out)
 (O/(label+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 lines=['# Rzeczywiste odpowiedzi TSI — '+label,'','Surowy generator; odpowiedzi nie sa poprawiane ani dodawane do treningu.','']
 for row in out:lines+=['Ty: '+row['user'],'TSI: '+(row['text'] or '[pusto]'),'Zakonczenie: '+row['termination'],'']
 (O/(label+'.md')).write_text('\n'.join(lines),encoding='utf-8');print(json.dumps(dict(observed=label,turns=len(out))),flush=True)
inspect(W/'neural-span-reader-20261026-v5/candidate.pt','reference')
start=time.monotonic();last=0
while time.monotonic()-start<args.max_seconds:
 path=R/'latest-training.pt'
 if path.exists():
  try:
   cp=torch.load(path,map_location='cpu',weights_only=True);step=int(cp.get('natural_qa_step',0));del cp
   if step>=last+200:inspect(path,'step-'+str(step));last=step
  except (OSError,EOFError):pass
 if (R/'result.json').exists():
  inspect(R/'candidate.pt','selected-final');break
 time.sleep(10)
