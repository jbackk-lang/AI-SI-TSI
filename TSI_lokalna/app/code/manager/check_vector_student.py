from vector_teacher import *

def main():
 torch.set_num_threads(1)
 protocol=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'))
 enc=FrozenFeatures(TSISystem().reasoning.base.model);results={}
 targets={0:[1,-1],1:[1,1],2:[-1,1]}
 for mode in ['without_vector_teacher','with_vector_teacher']:
  model=Student();model.load_state_dict(torch.load(RUN/(mode+'.pt'),weights_only=True)['weights']);model.eval();tests={}
  for name,rows in [('train',protocol['train']),('final',protocol['final'])]:
   records=[]
   for start in range(0,len(rows),64):
    batch=rows[start:start+64];x,l=enc.batch([r['text'] for r in batch])
    with torch.no_grad():pred=model.both(x,l)[1].argmax(-1)-1
    for r,p in zip(batch,pred.tolist()):
     expected=targets[r['label']];records.append(dict(text=r['text'],expected=expected,predicted=p,correct=p==expected))
   tests[name]=dict(n=len(records),correct=sum(r['correct'] for r in records),rows=records)
  results[mode]=tests
 save_json(DEST/'vector_head_check.json',results)
 with (DEST/'WYNIKI.md').open('a',encoding='utf-8') as f:
  f.write('\nDodatkowo sprawdzono oba znaki wektora naraz (pomiar po wyborze modeli):\n\n')
  for mode,t in results.items():f.write(f"- {mode}: trening {t['train']['correct']}/{t['train']['n']}, nowe konstrukcje {t['final']['correct']}/{t['final']['n']}. W wariancie bez nauczyciela głowica wektorowa nie była uczona.\n")
 print(json.dumps({m:{k:[v['correct'],v['n']] for k,v in tests.items()} for m,tests in results.items()}))

if __name__=='__main__':main()
