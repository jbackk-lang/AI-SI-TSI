"""Prepare real Polish source QA, preserving spans, provenance and whole text."""
import collections,hashlib,json,torch
from pathlib import Path
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent;S=W/'data/poquad-20261026';R=W/'data/poquad-reader-20261026';R.mkdir(exist_ok=True)
assert not (R/'manifest.json').exists(),'Preserve prepared corpus'
cp=torch.load(W/'neural-span-reader-20261026-v5/candidate.pt',map_location='cpu',weights_only=True);tok=Tokenizer.from_str(cp['tokenizer_json']);limit=cp['config']['context'];del cp
dev=json.loads((S/'poquad-dev.json').read_text(encoding='utf-8'))['data'];devtitles={a['title'] for a in dev};counts=collections.Counter();outputs={s:(R/(s+'.jsonl')).open('w',encoding='utf-8') for s in ['train','dev','held']};seen={s:set() for s in outputs};contexts={s:set() for s in outputs};totals=collections.Counter();generative=collections.Counter()
@__import__('functools').lru_cache(maxsize=4096)
def encode(context):return tok.encode(context)
def process(article,official):
 title=article['title'];split='train' if official=='train' else ('dev' if int(hashlib.sha256(title.encode()).hexdigest()[:8],16)%2==0 else 'held')
 for paragraph in article['paragraphs']:
  context=paragraph['context'];src=encode(context);source_digest=hashlib.sha256(context.encode()).hexdigest()
  for qa in paragraph['qas']:
   counts[official+'_raw_questions']+=1
   if official=='train' and title in devtitles:counts['excluded_train_article_overlap']+=1;continue
   question=qa['question'];prefix=3+len(src.ids)+len(tok.encode('\nPytanie: ').ids)+len(tok.encode(question).ids)
   if prefix>limit:counts[split+'_whole_context_overflow']+=1;continue
   missing=bool(qa.get('is_impossible',False));references=[];spans=[];verbal=[]
   if not missing:
    for answer in qa.get('answers',[]):
     text=answer.get('text','');start=answer.get('answer_start');end=start+len(text) if isinstance(start,int) else -1
     if not text or start is None or context[start:end]!=text:counts['invalid_annotation_span']+=1;continue
     positions=[i for i,(a,b) in enumerate(src.offsets) if b>start and a<end]
     if not positions:continue
     reconstructed=context[src.offsets[positions[0]][0]:src.offsets[positions[-1]][1]].strip()
     if reconstructed!=text:counts['non_reconstructible_answer']+=1;continue
     references.append(text);spans.append([start,end])
     gen=answer.get('generative_answer')
     if isinstance(gen,str) and gen.strip() and prefix+len(tok.encode(gen).ids)+1<=limit:verbal.append(gen)
    if not references:counts['rejected_no_valid_reference']+=1;continue
   key=(source_digest,question)
   if key in seen[split]:counts['duplicate_question']+=1;continue
   seen[split].add(key);contexts[split].add(source_digest)
   row=dict(id=hashlib.sha256((split+context+question).encode()).hexdigest(),title=title,url=article.get('url'),context=context,question=question,missing=missing,answer=references[0] if references else None,answer_span=spans[0] if spans else None,answer_references=references,reference_spans=spans,generative_answer=verbal[0] if verbal else None,source_dataset='CLARIN-PL/PoQuAD',original_split=official,license='CC-BY-4.0')
   outputs[split].write(json.dumps(row,ensure_ascii=False)+'\n');totals[split]+=1;counts[split+'_unanswerable' if missing else split+'_answerable']+=1
   if verbal:generative[split]+=1
train=json.loads((S/'poquad-train.json').read_text(encoding='utf-8'))['data']
for article in train:process(article,'train')
for article in dev:process(article,'dev')
for stream in outputs.values():stream.close()
assert not contexts['train']&contexts['dev'] and not contexts['train']&contexts['held'] and not contexts['dev']&contexts['held'],'Context leakage between splits'
manifest=dict(source='https://huggingface.co/datasets/clarin-pl/poquad',source_manifest='../poquad-20261026/SOURCE_MANIFEST.json',license='CC-BY-4.0',prepared_rows=dict(totals),with_human_generative_target=dict(generative),filters=dict(counts),entire_source_context_preserved=True,answer_guided_cropping=False,article_titles_separated=True,max_native_tokens=limit,trained=False)
(R/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');(R/'ATTRIBUTION.md').write_text((S/'ATTRIBUTION.md').read_text(encoding='utf-8')+'\nPrepared subsets exclude context overflow, invalid spans, and article overlap. No source passage is cropped around its reference answer.\n',encoding='utf-8');print(json.dumps(manifest,ensure_ascii=False),flush=True)
