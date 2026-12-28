"""Request-local prefix memory and one output stream for a trained role bridge."""
import threading
import torch

class BridgeDialogueRuntime:
    def __init__(self,model,readout,bridge,generator=None,tokenizer=None):
        self.model=model;self.readout=readout;self.bridge=bridge
        self.generator=generator;self.output_tokenizer=tokenizer
        if generator is not None and tokenizer is None:raise ValueError('Native generator needs its own tokenizer')
        self.lock=threading.RLock()
    @torch.inference_mode()
    def answer(self,prompt,max_new_tokens=100):
        if not isinstance(prompt,str) or not prompt.strip():raise ValueError('Empty prompt')
        if not isinstance(max_new_tokens,int) or isinstance(max_new_tokens,bool) or max_new_tokens<1:raise ValueError('Invalid output budget')
        with self.lock:
            self.model.eval();self.readout.eval();self.bridge.eval()
            if self.generator is not None:self.generator.eval()
            tok=self.output_tokenizer if self.generator is not None else self.model._tokenizer
            bos,user,assistant,eos=[tok.token_to_id(x) for x in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
            ids=[bos,user]+tok.encode(prompt).ids+[assistant];prefix=len(ids)
            output_model=self.generator if self.generator is not None else self.model
            if prefix>=output_model.config['context']:raise ValueError('Context overflow; no silent truncation')
            device=next(self.bridge.parameters()).device
            if next(self.model.parameters()).device!=device or next(self.readout.parameters()).device!=device:raise ValueError('Model, bridge and readout must share a device')
            if self.generator is not None and next(self.generator.parameters()).device!=device:raise ValueError('Native generator must share the bridge device')
            previous=self.model.coupling_enabled
            try:
                self.model.coupling_enabled=False
                source_tok=self.model._tokenizer
                source_ids=[source_tok.token_to_id('[BOS]'),source_tok.token_to_id('[USER]')]+source_tok.encode(prompt).ids+[source_tok.token_to_id('[ASSISTANT]')]
                source_prefix=len(source_ids)
                if source_prefix>=self.model.config['context']:raise ValueError('Analysis context overflow')
                x=torch.tensor([source_ids],device=device);p=torch.tensor([source_prefix],device=device)
                first=self.model.cores[0].represent(x,p,torch.zeros_like(x))[1]
                second=self.model.cores[1].represent(x,p,torch.zeros_like(x))[1]
                mask=torch.ones(1,source_prefix,dtype=torch.bool,device=device);mask[:,:2]=False;mask[:,-1]=False
                slots,_=self.bridge.encode(first,second,mask)
                output=[];ended=False
                for _ in range(min(max_new_tokens,output_model.config['context']-prefix)):
                    x=torch.tensor([ids],device=device)
                    h=self.generator.encode(x) if self.generator is not None else self.model.cores[1].represent(x,p,torch.zeros_like(x))[1]
                    mixed=self.bridge.decode(h,slots)
                    logits=self.generator.output(mixed) if self.generator is not None else self.readout(mixed)
                    token=int(logits[0,-1].argmax())
                    if token==eos:ended=True;break
                    ids.append(token);output.append(token)
                return {'text':tok.decode(output),'ended_with_eos':ended,'truncated':not ended,'analysis_cores':[1,2],'output_core':None if self.generator is not None else 2,'output_generator':'native' if self.generator is not None else 'core_two','first_core_prefix_only':True,'prefix_tokens':prefix,'role_slots':list(self.bridge.roles)}
            finally:self.model.coupling_enabled=previous

