from representation_study import *

def main():
 torch.set_num_threads(1)
 protocol=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'))
 report=json.loads((DEST/'report.json').read_text(encoding='utf-8'))
 teacher=TaskRouter(256);teacher.load_state_dict(torch.load(HERE/'compositional_consolidation_artifacts/candidate.pt',weights_only=True)['weights']);teacher.eval()
 memory=TSISystem().reasoning.base.model;enc=FrozenFeatures(memory);results={}
 for mode in protocol['modes']:
  model=RepresentationStudent(teacher,memory,mode);model.load_state_dict(torch.load(RUN/(mode+'.pt'),weights_only=True)['weights']);model.eval()
  train=measure(model,enc,protocol['data']['train']);cosines=[]
  with torch.no_grad():
   for start in range(0,len(protocol['data']['train']),64):
    texts=[r['text'] for r in protocol['data']['train'][start:start+64]]
    x,l,original=model.batch(texts,enc)
    valid=torch.arange(x.shape[1])[None,:]<l[:,None]
    cosines.extend(nn.functional.cosine_similarity(x,original,dim=-1)[valid].tolist())
  h=report['results'][mode]['history'];peak=max(h,key=lambda r:r['dev'])
  results[mode]=dict(train_correct=train['correct'],train_n=train['n'],mean_input_cosine_to_original=sum(cosines)/len(cosines),dev_peak=peak)
 save_json(DEST/'diagnostics.json',results)
 with (DEST/'WYNIKI.md').open('a',encoding='utf-8') as f:
  f.write('\nDodatkowa diagnostyka wybranych modeli (po zamknięciu wyboru):\n\n')
  for mode,r in results.items():
   p=r['dev_peak'];f.write(f"- {mode}: trening {r['train_correct']}/{r['train_n']}; średni cosinus nowych wektorów względem pierwotnych {r['mean_input_cosine_to_original']:.4f}. Szczyt DEV podczas nauki {p['dev']}/{p['dev_n']}, utracone wcześniejsze odpowiedzi w tym kroku {p['old_lost']}.\n")
  f.write('\n192 zdania końcowe pochodzą z dwóch rodzin konstrukcji, a więc nie są 192 niezależnymi sposobami wypowiedzi. Trzy warianty porównano przy jednej szybkości uczenia; nie rozstrzyga to, co osiągnęłyby po oddzielnym doborze parametrów treningu.\n')
 print(json.dumps(results))

if __name__=='__main__':main()
