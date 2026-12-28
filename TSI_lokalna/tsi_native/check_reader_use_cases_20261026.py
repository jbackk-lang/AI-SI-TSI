"""Concrete post-training checks; prints the actual learned source selections."""
import argparse,json,hashlib,torch
from pathlib import Path
from try_neural_source_reader import load
from neural_span_reader import read_source
W=Path(__file__).resolve().parent
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--run',default='neural-span-reader-20261026-v4');args=parser.parse_args();folder=(W/args.run).resolve();assert folder.is_relative_to(W)
 assert (folder/'result.json').exists(),'Wait for final qualification';assert not (folder/'use-cases.json').exists()
 torch.set_num_threads(2);model,tok=load(folder/'candidate.pt')
 cases=[
 ('Ewa ma zielony plecak. Adam ma czerwony plecak.','Jakiego koloru jest plecak Ewy?','zielony'),
 ('Ewa ma czerwony plecak. Adam ma zielony plecak.','Jakiego koloru jest plecak Ewy?','czerwony'),
 ('Zielony plecak ma Ewa. Czerwony plecak ma Adam.','Jakiego koloru jest plecak Ewy?','zielony'),
 ('Ewa ma plecak. Adam ma czerwony plecak.','Jakiego koloru jest plecak Ewy?',None),
 ('Adam ma niebieski rower. Ewa ma czerwony rower.','Jakiego koloru jest rower Ewy?','czerwony'),
 ('Piotr ma żółty parasol. Zosia ma zielony parasol.','Jakiego koloru jest parasol Zosi?','zielony'),
 ('Ewa ma fioletowy kask. Adam ma czarny kask.','Jakiego koloru jest kask Ewy?','fioletowy'),
 ('Ewa ma zielony plecak. Adam ma czerwony parasol.','Jakiego koloru jest parasol Adama?','czerwony'),
 ]
 train=json.loads((folder/'data.json').read_text(encoding='utf-8'))['train'];assert not ({(c,q) for c,q,_ in cases}&{(r['context'],r['question']) for r in train})
 out=[]
 for context,question,expected in cases:
  reply=read_source(model,tok,context,question);correct=reply['status']=='unknown' if expected is None else reply['status']=='answered' and reply['answer'].casefold()==expected.casefold()
  row=dict(context=context,question=question,expected=expected,**reply,correct=correct);out.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
 result=dict(correct=sum(r['correct'] for r in out),total=len(out),outputs=out,exact_context_question_pairs_absent_from_training=True,checkpoint_sha256=hashlib.sha256((folder/'candidate.pt').read_bytes()).hexdigest());(folder/'use-cases.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
