from pathlib import Path
import sys,json,argparse,torch
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent;sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from fact_answer_rubric import correct_answer
parser=argparse.ArgumentParser();parser.add_argument('checkpoint');parser.add_argument('output');args=parser.parse_args()
torch.set_num_threads(1)
cp=torch.load(W/args.checkpoint,weights_only=True,map_location='cpu')
source=restore_joint(cp['encoder_checkpoint'] if 'encoder_checkpoint' in cp else torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu')).eval()
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config']);decoder.load_state_dict(cp['generator_weights'])
runtime=DirectDecoderRuntime(source,decoder,Tokenizer.from_str(cp['tokenizer_json']))
pairs=[]
for color1,color2 in [('czerwony','zielony'),('zielony','czerwony')]:
 for reverse in [False,True]:
  context=f'Jan ma {color2} plecak, a Ania {color1}.' if reverse else f'Ania ma {color1} plecak, a Jan {color2}.'
  pairs.append([{'prompt':context+f' Spotkanie jest o 18. Jakiego koloru jest plecak {owner}?','answer':f'Plecak {owner} jest {color}.','role':'ownership'} for owner,color in [('Ani',color1),('Jana',color2)]])
for old,new in [(9,19),(19,9)]:
 context=f'Spotkanie było zaplanowane na {old}, ale zmieniono godzinę na {new}. '
 pairs.append([{'prompt':context+q,'answer':a,'role':'time'} for q,a in [('O której jest teraz spotkanie?',f'Spotkanie jest o {new}.'),('Podaj poprzednią godzinę.',f'Poprzednia godzina to {old}.')]])
for color in ['czerwony','zielony']:
 pairs.append([{'prompt':f'Ania ma {color} plecak. '+extra+'Jakiego koloru jest plecak Ani?','answer':f'Plecak Ani jest {color}.','role':'irrelevant_fact'} for extra in ['', 'Spotkanie jest o 9. Jan czyta książkę. ']])
results=[]
for index,pair in enumerate(pairs,1):
 rows=[]
 for row in pair:
  answer=runtime.answer(row['prompt']);rows.append({**row,'generated':answer['text'],'correct':correct_answer(row,answer['text'],answer['ended_with_eos'])})
 results.append({'pair':index,'both_correct':all(r['correct'] for r in rows),'outputs':rows})
 print(json.dumps({'pair':index,'both_correct':results[-1]['both_correct']},ensure_ascii=False),flush=True)
report={'checkpoint':args.checkpoint,'correct':sum(r['correct'] for pair in results for r in pair['outputs']),'total':16,'consistent_pairs':sum(p['both_correct'] for p in results),'pairs_total':8,'pairs':results,'scope':'Contrastive diagnostic: owner binding, color swaps, fact order, current versus previous time, irrelevant facts. Not a broad logic benchmark.'}
(W/args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='pairs'},ensure_ascii=False),flush=True)
