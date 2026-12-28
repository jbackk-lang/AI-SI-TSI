"""Conservation and persistence checks for the final source-aware variant."""
from pathlib import Path
import hashlib,json,sys,torch
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from question_matrix_dual import restore_question_matrix
from source_spans import SOURCE_PATTERN
torch.set_num_threads(2)
automatic='--auto' in sys.argv
path=W/('dual-final-router-v1' if automatic else 'dual-conditional-source-v1')/'coupled.pt';model=restore_question_matrix(torch.load(path,weights_only=True));tok=model._tokenizer
def pack_prompt(prompt):
    e=tok.encode(prompt);ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+e.ids+[tok.token_to_id('[ASSISTANT]')]
    x=torch.tensor([ids]);p=torch.tensor([len(ids)]);g=torch.zeros_like(x)
    for match in SOURCE_PATTERN.finditer(prompt):
        for i,(a,z) in enumerate(e.offsets):
            if z>match.start(2) and a<match.end(2):g[0,i+1]=int(match[1])
    return x,p,g
checks=[]
for prompt in ['Wyjaśnij różnicę między pytaniem a odpowiedzią.','Źródła:\n[S1] Ada ma mapę.\nPytanie: Co ma Ada?','Źródła:\n[S1] Ada ma mapę.\n[S2] Marek ma bilet.\nPytanie: Co ma Ada?']:
    x,p,g=pack_prompt(prompt)
    with torch.inference_mode():
        _,h,q,source,present,old=model.reader_features(x,p,g);sel=model.question_reader(q,source,present,old)
        lp,_,aux=model.source_decode(h,sel,x,g,prefixes=p,return_aux=True)
        attention=aux['attention'];gain=model.source_position.log_prior_gain.clamp(-2,3).exp()
        desired=(sel[:,1:]*gain).masked_fill(~present,-1e4).softmax(-1)*present
        actual=torch.stack([attention.masked_fill((g!=sid)[:,None],0).sum(-1) for sid in [1,2]],-1)
        assert torch.allclose(actual,desired[:,None].expand_as(actual),atol=1e-6)
        assert float(attention.masked_select((g==0)[:,None].expand_as(attention)).abs().max())==0
        if not present.any():
            native=model.cores[1].base.output(h).softmax(-1)
            assert torch.allclose(lp.exp(),native,atol=1e-6)
            assert float(aux['copy_weight'].abs().max())==0
        checks.append({'source_count':int(present.sum()),'attention_matches_tempered_source_distribution':True,'no_attention_to_non_sources':True,'native_distribution_preserved_without_sources':True if not bool(present.any()) else None})
base=W/('dual-routed-confirmation-v1' if automatic else 'dual-final-confirmation-v1');report=json.loads((base/'report.json').read_text(encoding='utf-8'))
lost={}
for group in ['independent_new_facts','original_mixed_sources','old_language']:
    before=json.loads((base/('initial_coupled-'+group+'.json')).read_text(encoding='utf-8'));after=json.loads((base/('coupled-'+group+'.json')).read_text(encoding='utf-8'))
    lost[group]=sum(a['exact'] and not b['exact'] for a,b in zip(before,after));assert lost[group]==0
case=json.loads((base/'coupled-independent_new_facts.json').read_text(encoding='utf-8'))[0]
assert model.answer(case['prompt'],max_new_tokens=90,core_number=None if automatic else 2)['text']==case['text']
audit={'checks':checks,'previously_correct_lost':lost,'saved_model_reproduces_confirmation':True,'coupling_enabled':model.coupling_enabled,'learned_strength':float(model.sync_logit.detach().sigmoid()),'source_attention_mode':model.source_attention_mode,'parameters':sum(p.numel() for p in model.parameters()),'checkpoint_bytes':path.stat().st_size,'checkpoint_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'source_feedback_norm':float(model.source_feedback.weight.detach().norm()),'position_matrix_norm':float(model.source_position.bias_table.detach().norm()),'deployed':False}
(base/'audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8');print(json.dumps(audit),flush=True)
