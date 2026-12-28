from pathlib import Path
W=Path(__file__).resolve().parent
old=(W/'train_entry_evidence_20261025.py').read_text(encoding='utf-8')
text=old.split('# Verify the summary',1)[0]
changes={
 "R=W/'entry-evidence-training-20261025-v1'":"R=W/'source-uncertainty-training-20261025-v1'",
 "P=W/'boundary-entry-address-20261025-v1';parent=json.loads((P/'address-result.json')":"P=W/'entry-evidence-training-20261025-v1';parent=json.loads((P/'result.json')",
 'attach_entry_evidence(runtime)':'upgrade_entry_evidence_scope(runtime)',
 'from entry_memory_runtime import restore_entry_runtime,attach_entry_evidence,':'from entry_memory_runtime import restore_entry_runtime,attach_entry_evidence,upgrade_entry_evidence_scope,',
 'recent=original_new+prior_pairs':'recent=original_new+prior_pairs\nfor row in train+dev+held+recent:row[\'evidence_scope\']=True',
 "Only 74304 evidence-summary projection weights; original encoders, address and decoder frozen":"Only 74496 scope-aware evidence projection weights; original encoders, address and decoder frozen",
 "Learn responses from relevant fact mean, variance and support; contrast agreement, absence and alternative definitions":"Enable gradients for absent evidence in explicitly source-bound tasks; decisive-token and contrastive uncertainty rehearsal",
 'max_seconds=360,max_steps=64':'max_seconds=420,max_steps=96',
 'assert sum(p.numel() for p in projection.parameters())==74304':'assert sum(p.numel() for p in projection.parameters())==74496',
 "if row['prompt'] not in cached_inputs:":"key=row['prompt'],row.get('evidence_scope',False)\n if key not in cached_inputs:",
 'entry_evidence_features(source,decoder.entry_address,x,p)':'entry_evidence_features(source,decoder.entry_address,x,p,include_scope=True,evidence_scope=row.get(\'evidence_scope\',False))',
 "cached_inputs[row['prompt']]=memory.detach(),summary.detach(),coverage.detach()":"cached_inputs[key]=memory.detach(),summary.detach(),coverage.detach()",
 "return g,pad,ids,gold,start,cached_inputs[row['prompt']]":"return g,pad,ids,gold,start,cached_inputs[key]",
 "max_new_tokens=32)['text']":"max_new_tokens=32,evidence_scope=row.get('evidence_scope',False))['text']",
}
for a,b in changes.items():
 assert text.count(a)==1,(a,text.count(a));text=text.replace(a,b)
start=text.index('def nll(row):');end=text.index('def generate(',start)
text=text[:start]+'''def nll(row):
 z,g=logits(row);ce=F.cross_entropy(z,g,reduction='none');weights=torch.ones_like(ce)
 first_word=len(tok.encode(row['answer'].split()[0]).ids);weights[:first_word]=3.;weights[0]=6.
 alternatives=[v for v in choice_ids.values() if v!=int(g[0])]
 margin=F.softplus(.75+torch.logsumexp(z[0,alternatives],0)-z[0,g[0]])
 return (ce*weights).sum()/weights.sum()+.15*margin
''' +text[end:]
(W/'train_source_uncertainty_20261025.py').write_text(text+(W/'source_uncertainty_tail_20261025.py').read_text(encoding='utf-8'),encoding='utf-8')
print('Prepared source-scoped uncertainty training with decisive-token loss.')
