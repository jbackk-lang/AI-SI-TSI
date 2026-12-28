"""Two input encoders connected directly to one cross-attention decoder."""
import threading
import torch
from source_role_groups import source_role_groups

class DirectDecoderRuntime:
    def __init__(self,encoders,decoder,tokenizer):
        self.encoders=encoders;self.decoder=decoder;self.tokenizer=tokenizer
        self.lock=threading.RLock()
    def prepare_memory(self,x,prefix,groups,evidence_scope=False):
        """Shared differentiable path for training and autoregressive inference."""
        first=self.encoders.cores[0].represent(x,prefix,groups)[1]
        second=self.encoders.cores[1].represent(x,prefix,groups)[1]
        memory=torch.cat([first,second],1)
        if hasattr(self.decoder,'matrix_memory_projection'):
            from matrix_memory_runtime import condition_matrix_memory
            memory=condition_matrix_memory(self.encoders,self.decoder,x,prefix,groups,second,memory)
        if hasattr(self.decoder,'entry_address'):
            from entry_memory_runtime import condition_entry_memory
            memory=condition_entry_memory(self,x,prefix,memory,evidence_scope=evidence_scope)
        mask=torch.arange(x.shape[1],device=x.device)[None,:].expand(x.shape[0],-1)
        valid=(mask>=2)&(mask<prefix[:,None]-1)
        return memory,~torch.cat([valid,valid],1)
    @torch.inference_mode()
    def answer(self,text,max_new_tokens=160,ablate_memory=False,use_source_groups=True,gate_reference=None,output_constraints=None,trace_tokens=False,decoder_text=None,memory_word=None,readout_word=None,evidence_scope=False):
        if type(evidence_scope) is not bool:raise ValueError('Source-task scope must be boolean')
        if not isinstance(text,str) or not text.strip():raise ValueError('Empty text')
        if decoder_text is not None and (not isinstance(decoder_text,str) or not decoder_text.strip()):raise ValueError('Empty decoder query')
        if not isinstance(max_new_tokens,int) or isinstance(max_new_tokens,bool) or max_new_tokens<1:raise ValueError('Invalid token budget')
        if readout_word is not None:
            from ternary_memory_word import unpack
            unpack(readout_word)
            if not getattr(self.decoder,'readout_uses_memory_word',False):raise ValueError('Decoder has no neural truth readout')
            if memory_word is not None and memory_word!=readout_word:raise ValueError('Competing memory truth inputs')
        with self.lock:
            self.encoders.eval();self.decoder.eval()
            device=next(self.decoder.parameters()).device
            if next(self.encoders.parameters()).device!=device:raise ValueError('Encoders and decoder need the same device')
            source_tok=self.encoders._tokenizer;tok=self.tokenizer
            if gate_reference is not None:
                from frozen_gate_reference import reference_input
                encoder_text,reference_metadata=reference_input(text,gate_reference)
            else:
                encoder_text,reference_metadata=text,None
            source_encoded=source_tok.encode(encoder_text)
            source_ids=[source_tok.token_to_id('[BOS]'),source_tok.token_to_id('[USER]')]+source_encoded.ids+[source_tok.token_to_id('[ASSISTANT]')]
            ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(text if decoder_text is None else decoder_text).ids+[tok.token_to_id('[ASSISTANT]')]
            if len(source_ids)>=self.encoders.config['context'] or len(ids)>=self.decoder.config['context']:raise ValueError('Context overflow; no silent truncation')
            if output_constraints is not None and output_constraints.max_tokens>min(max_new_tokens,self.decoder.config['context']-len(ids)):
                raise ValueError('Token budget cannot complete the semantic output grammar')
            previous=self.encoders.coupling_enabled
            try:
                self.encoders.coupling_enabled=False
                x=torch.tensor([source_ids],device=device);prefix=torch.tensor([len(source_ids)],device=device)
                group_values=source_role_groups(encoder_text,source_encoded) if use_source_groups else [0]*len(source_ids)
                groups=torch.tensor([group_values],device=device)
                memory,padding=self.prepare_memory(x,prefix,groups,evidence_scope=evidence_scope)
                if ablate_memory:memory=torch.zeros_like(memory)
                if memory_word is not None:
                    if not hasattr(self.decoder,'condition_memory'):raise ValueError('Decoder has no trained truth-state input')
                    memory=self.decoder.condition_memory(memory,memory_word,groups,padding)
                    if ablate_memory:memory=torch.zeros_like(memory)
                output=[];ended=False;eos=tok.token_to_id('[EOS]');prefix_length=len(ids)
                for _ in range(min(max_new_tokens,self.decoder.config['context']-len(ids))):
                    logits=self.decoder(torch.tensor([ids],device=device),memory,padding,**({'memory_word':readout_word if readout_word is not None else memory_word} if getattr(self.decoder,'readout_uses_memory_word',False) else {}))
                    scores=logits[0,-1]
                    if output_constraints is not None:
                        allowed=output_constraints.allowed_token_ids(output)
                        if any(type(v) is not int or v<0 or v>=scores.shape[-1] for v in allowed):raise ValueError('Invalid constrained token')
                        selected=scores[allowed]
                        if not torch.isfinite(selected).all():raise ValueError('Non-finite constrained model scores')
                        token=allowed[int(selected.argmax())]
                    else:token=int(scores.argmax())
                    if token==eos:ended=True;break
                    ids.append(token);output.append(token)
                result={'text':tok.decode(output),'ended_with_eos':ended,'truncated':not ended,'encoders':[1,2],'encoder_input_only':True,'decoder':'cross_attention','standalone_adapter':False,'encoder_memory_tokens':int((~padding).sum()),'source_group_counts':{str(i):int((groups==i).sum()) for i in (1,2)},'explicit_source_roles':use_source_groups,'gate_reference':reference_metadata}
                special_ids={tok.token_to_id(t) for t in ('[BOS]','[EOS]','[USER]','[ASSISTANT]','[PAD]','[UNK]')}
                result['separate_decoder_query']=decoder_text is not None
                result['ternary_memory_input']=memory_word is not None
                result['truth_readout_input']=readout_word is not None
                result['termination']=dict(reason='model_eos' if ended else 'context_limit' if len(ids)>=self.decoder.config['context'] else 'token_budget',
                    prefix_tokens=prefix_length,generated_tokens=len(output),max_new_tokens=max_new_tokens,
                    remaining_context=self.decoder.config['context']-len(ids),
                    generated_special_token_ids=[v for v in output if v in special_ids])
                if trace_tokens:result['token_trace']=dict(ids=output,pieces=[tok.id_to_token(v) for v in output],
                    decoded_with_special_tokens=tok.decode(output,skip_special_tokens=False),eos_selected=ended,eos_id=eos)
                if output_constraints is not None:result['constrained_decoding']=dict(method='semantic_matrix_token_trie',candidate_count=output_constraints.candidate_count,context_sha256=output_constraints.context_sha256,neural_scores_used_each_token=True)
                return result
            finally:self.encoders.coupling_enabled=previous

