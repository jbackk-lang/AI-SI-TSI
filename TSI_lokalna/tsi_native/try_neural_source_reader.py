"""Interactive use of the learned TSI source reader, without reference answers."""
import argparse,hashlib
from pathlib import Path
import torch
from tokenizers import Tokenizer
from native_generator import Generator
from neural_span_reader import NeuralSpanReader,read_source,FrozenLemmaMatrix

def load(path):
 cp=torch.load(path,map_location='cpu',weights_only=True)
 if cp.get('format')!='tsi_native_span_reader_v1':raise ValueError('Unsupported reader checkpoint')
 model=NeuralSpanReader(Generator(**cp['config']),bidirectional=cp.get('bidirectional',False),lexical_matrix=cp.get('lexical_matrix',False));model.load_state_dict(cp['weights']);model.eval()
 if cp.get('lemma_features'):
  root=Path(__file__).resolve().parent;lexicon=(root/cp['lexicon_relative_path']).resolve()
  if not lexicon.is_relative_to(root):raise ValueError('Lexicon outside research workspace')
  if hashlib.sha256(lexicon.read_bytes()).hexdigest()!=cp['lexicon_sha256']:raise ValueError('Lexicon hash mismatch')
  model.lemma_matrix=FrozenLemmaMatrix(lexicon)
 return model,Tokenizer.from_str(cp['tokenizer_json'])

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--checkpoint',type=Path,default=Path(__file__).parent/'neural-span-reader-20261026-v5/candidate.pt');parser.add_argument('--text');parser.add_argument('--question');args=parser.parse_args()
 torch.set_num_threads(2)
 if not args.checkpoint.exists():raise SystemExit('Brak zapisanych wag czytnika. Trening musi najpierw zapisać model.')
 model,tok=load(args.checkpoint)
 while True:
  context=args.text or input('Tekst źródłowy (pusty kończy): ').strip()
  if not context:break
  question=args.question or input('Pytanie: ').strip()
  if not question:
   print('Podaj pytanie dotyczace tekstu.')
   if args.text:break
   continue
  try:
   result=read_source(model,tok,context,question)
   if result['status']=='answered':
    a,b=result['source_span'];print('TSI:',result['answer']);print('Wskazanie w tekście:',context[:a]+'【'+context[a:b]+'】'+context[b:])
   else:print('TSI: model wskazał brak odpowiedzi w dostarczonym tekście.')
  except ValueError as error:print(str(error))
  if args.text or args.question:break

if __name__=='__main__':main()
