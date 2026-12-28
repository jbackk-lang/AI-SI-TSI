from pathlib import Path
W=Path(__file__).resolve().parent
s=(W/'copy_head.py').read_text(encoding='utf-8');s=s.replace("allowed=positions[None,:]<prefix[:,None]-1", "allowed=positions[None,:]<prefix[:,None]-2");s=s.replace("tokens[:,None,:].expand(-1,h.shape[1],-1)","torch.cat((tokens[:,1:],tokens[:,-1:]),dim=1)[:,None,:].expand(-1,h.shape[1],-1)")
(W/'copy_head_shift.py').write_text(s,encoding='utf-8')
s=(W/'train_copy.py').read_text(encoding='utf-8').replace("from copy_head import CopyHead","from copy_head_shift import CopyHead").replace("tok.encode(row['answer']).ids","tok.encode((' ' if row.get('kind') in ('source_definition','dialogue_grounded') else '')+row['answer']).ids").replace("range(1,501)","range(1,301)").replace(">300",">300")
(W/'train_copy_shift.py').write_text(s,encoding='utf-8')
