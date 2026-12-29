"""Incremental, session-scoped KHIPU codes with lossless original turns."""
import time
import torch
from dialogue_policy import DialogueModel

class QuantizedDialogue:
    def __init__(self, policy):
        policy.load(); self.policy=policy
        cp=torch.load(policy.root/'artifacts/dialogue_policy/quantized_65-1.pt',weights_only=True,map_location='cpu')
        self.model=DialogueModel(cp['axes'],True,64); self.model.load_state_dict(cp['weights']); self.model.eval()
        self.mean,self.scale=cp['mean'],cp['scale']

    @torch.inference_mode()
    def encode(self,text):
        from conversation_encoder import features
        captured=[]
        hook=self.policy.encoder.head.register_forward_pre_hook(lambda module,args:captured.append(args[0]))
        try:self.policy.encoder(features(text).unsqueeze(0))
        finally:hook.remove()
        code=self.model.code((captured[0]-self.mean)/self.scale)[0]
        bits=[int(v>0) for v in code.tolist()]
        return sum(v<<i for i,v in enumerate(bits)).to_bytes(9,'little').hex()

    def append(self,app,session,user,answer):
        start=time.perf_counter(); state=app.store.state(session,'khipu_dialogue_v1') or {'turns':[]}
        for role,text in [('user',user),('assistant',answer)]:
            state['turns'].append({'role':role,'text':text,'code':self.encode(text)})
        state['turns']=state['turns'][-256:]
        state['axes']=65; state['code_bytes_per_turn']=9
        app.store.state(session,'khipu_dialogue_v1',state)
        return {'enabled':True,'axes':65,'capacity_turns':256,'turns':len(state['turns']),'encoding_ms':round((time.perf_counter()-start)*1000,2),'original_text_preserved':True}

    def retrieve(self,app,session,text):
        state=app.store.state(session,'khipu_dialogue_v1') or {}; turns=state.get('turns',[])
        if len(turns)<4:return []
        query=int.from_bytes(bytes.fromhex(self.encode(text)),'little'); candidates=[]
        for i in range(0,len(turns)-2,2):
            row=turns[i]
            if row['role']!='user' or turns[i+1]['role']!='assistant':continue
            distance=(query^int.from_bytes(bytes.fromhex(row['code']),'little')).bit_count()
            if distance<=16:candidates.append((distance,-i,i))
        if not candidates:return []
        _,_,i=min(candidates)
        return [{'role':r['role'],'text':r['text']} for r in turns[i:i+2]]
