from full_coverage import *

def main():
 torch.set_num_threads(1)
 protocol=json.loads((HERE/'polish_contextual_artifacts/protocol.json').read_text(encoding='utf-8'))
 active=json.loads((HERE/'active_manager.json').read_text(encoding='utf-8'));assert active['model_kind']=='learned_ensemble'
 cp=torch.load(active['checkpoint'],weights_only=True);logits=torch.load(HERE/'ensemble_selection_artifacts/logits.pt',weights_only=True)
 current=logits['base']['dev']+cp['alpha']*logits['residual']['dev']+cp['beta']*logits['other']['dev']
 vectors=torch.load(HERE/'polish_contextual_artifacts/features.pt',weights_only=True)
 train=torch.nn.functional.normalize(vectors['train']['x'],dim=-1);dev=torch.nn.functional.normalize(vectors['dev']['x'],dim=-1)
 rows=[]
 for i,(row,pred) in enumerate(zip(protocol['dev'],current.argmax(-1))):
  if int(pred)==row['label']:continue
  similarity=train@dev[i];neighbors=[]
  for value,index in zip(*similarity.topk(4)):
   example=protocol['train'][int(index)];neighbors.append(dict(text=example['text'],expected=LABELS[example['label']],cosine=float(value)))
  rows.append(dict(text=row['text'],expected=LABELS[row['label']],predicted=LABELS[int(pred)],nearest_train=neighbors))
 save_json(OUT/'ensemble_selection/development_errors.json',dict(rows=rows,scope='Disclosed DEV only. Frozen encoder cosine is diagnostic, not a routing rule.'))
 print(json.dumps(rows,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
