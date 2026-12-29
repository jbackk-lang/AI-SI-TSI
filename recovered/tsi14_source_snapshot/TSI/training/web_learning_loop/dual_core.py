"""One module, two independent cores, one learned router for each answer."""
import torch
import re
from torch import nn
from full_text_source import restore_full_text
from source_spans import SOURCE_PATTERN

class DualCoreTSI(nn.Module):
    def __init__(self,core_checkpoint):
        super().__init__()
        self.cores=nn.ModuleList([restore_full_text(core_checkpoint),restore_full_text(core_checkpoint)])
        self.router=nn.Linear(8,2)
        nn.init.zeros_(self.router.weight);nn.init.zeros_(self.router.bias)
        self._tokenizer=self.cores[0]._tokenizer
        self.config=dict(core_checkpoint['config'])
    def forward(self,tokens,prefixes,groups,return_branches=False,chosen_core=None):
        if chosen_core is not None:
            if self.training:raise ValueError('Fixed routing is inference only')
            if chosen_core not in (0,1):raise ValueError('Invalid core')
            result=self.cores[chosen_core](tokens,prefixes,groups)
            return (*result,{'chosen_core':chosen_core}) if return_branches else result
        results=[core(tokens,prefixes,groups) for core in self.cores]
        probabilities=[r[1].softmax(-1) for r in results]
        query=torch.arange(tokens.shape[0],device=tokens.device)
        first=[r[0][query,prefixes-1] for r in results]
        entropy=[-(v.exp()*v).sum(-1,keepdim=True) for v in first]
        features=torch.cat(probabilities+entropy,-1).detach()
        logweights=self.router(features).log_softmax(-1)
        if self.training:
            # Differentiable routing trains both cores; evaluation takes one route.
            lp=torch.logsumexp(torch.stack([r[0] for r in results],1)+logweights[:,:,None,None],1)
            selection=torch.logsumexp(torch.stack([r[1].log_softmax(-1) for r in results],1)+logweights[:,:,None],1)
        else:
            chosen=logweights.argmax(-1)
            lp=torch.stack([r[0] for r in results],1)[query,chosen]
            selection=torch.stack([r[1] for r in results],1)[query,chosen]
        if return_branches:return lp,selection,{'logp':[r[0] for r in results],'selection':[r[1] for r in results],'route_probabilities':logweights.exp(),'chosen_core':logweights.argmax(-1)}
        return lp,selection
    @torch.inference_mode()
    def answer(self,prompt,max_new_tokens=110,core_number=None):
        """One prompt, one output, one route selected before any answer token."""
        if not isinstance(prompt,str) or not prompt.strip():raise ValueError('Empty prompt')
        if max_new_tokens<=0:raise ValueError('Output token budget must be positive')
        if core_number is not None and core_number not in (1,2):raise ValueError('Expected core number 1 or 2')
        tok=self._tokenizer;encoded=tok.encode(prompt)
        bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[BOS]','[USER]','[ASSISTANT]','[EOS]']]
        ids=[bos,user]+encoded.ids+[assistant];prefix=len(ids)
        if prefix>=self.config['context']:raise ValueError('Prompt leaves no room for output; no silent truncation')
        spans=[]
        for match in SOURCE_PATTERN.finditer(prompt):
            sid=int(match[1])
            if sid not in (1,2):raise ValueError('This experiment supports source identifiers S1 and S2')
            spans.append((sid,match.start(2),match.end(2)))
        groups=[0]*prefix
        for i,(a,z) in enumerate(encoded.offsets):
            for sid,start,end in spans:
                if z>start and a<end:groups[i+1]=sid
        self.eval();device=next(self.parameters()).device;generated=[];chosen=None if core_number is None else core_number-1;route_probabilities=None;source=None;ended=False
        for _ in range(min(max_new_tokens,self.config['context']-prefix)):
            x=torch.tensor([ids],device=device);g=torch.tensor([groups+[0]*(len(ids)-prefix)],device=device);p=torch.tensor([prefix],device=device)
            if chosen is None:
                lp,selection,info=self(x,p,g,return_branches=True);chosen=int(info['chosen_core'][0]);route_probabilities=info['route_probabilities'][0].tolist()
            else:lp,selection=self(x,p,g,chosen_core=chosen)
            if source is None:source=int(selection[0].argmax())
            index=int(lp[0,-1].argmax())
            if index==eos:ended=True;break
            ids.append(index);generated.append(index)
        return {'text':tok.decode(generated),'core_number':chosen+1,'route_probabilities':route_probabilities,'selected_source':source,'source_block_count':len(spans),'route_fixed_for_entire_answer':True,'ended_with_eos':ended}
    def checkpoint(self,template,step):
        return {'format':'tsi_dual_core_v1','config':template['config'],'retained_construction':template['retained_construction'],'tokenizer_json':template['tokenizer_json'],'weights':self.state_dict(),'step':step,'core_count':2,'initialization':'identical independent clones; no manual roles or weight noise','routing':'learned from prefix only, one fixed core per answer; soft during training'}

def restore_dual(checkpoint):
    if checkpoint.get('format')!='tsi_dual_core_v1':raise ValueError('Unsupported dual-core format')
    def core_cp(index):
        prefix=f'cores.{index}.'
        return {'format':'tsi_full_text_h512_v1','config':checkpoint['config'],'retained_construction':checkpoint['retained_construction'],'tokenizer_json':checkpoint['tokenizer_json'],'weights':{k[len(prefix):]:v for k,v in checkpoint['weights'].items() if k.startswith(prefix)}}
    model=DualCoreTSI(core_cp(0))
    model.load_state_dict(checkpoint['weights'],strict=True)
    return model.eval()
