"""One trainable TSI: both original encoders/H512 plus reader and decoder."""
import copy,hashlib,json
from pathlib import Path
import torch
from torch import nn
from torch.nn import functional as F
from evidence_generator import EvidenceGenerator
from logic_weight_guard import LogicWeightGuard
from source_role_groups import source_role_groups

W=Path(__file__).resolve().parent

class IntegratedEvidenceModel(EvidenceGenerator):
    def __init__(self,reader,encoders):
        super().__init__(reader)
        self.encoders=encoders
        self.encoders.coupling_enabled=False
        self.logic_guard=LogicWeightGuard(self.encoders)
        for name,p in self.encoders.named_parameters():
            p.requires_grad_(name not in self.logic_guard.reference)
        d=reader.backbone.config['width'];source_width=encoders.cores[0].width
        self.encoder_attention=nn.MultiheadAttention(d,4,kdim=source_width,vdim=source_width,batch_first=True,dropout=0.)
        self.encoder_query_norm=nn.LayerNorm(d)
        # Small nonzero coupling preserves trained decoding while gradients
        # reach both real encoders and H512 from the first training update.
        self.encoder_gate=nn.Parameter(torch.tensor(0.001))

    def attach_encoder_memory(self,memory,rows):
        tokenizer=self.encoders._tokenizer;device=memory['h'].device
        states=[]
        for row in rows:
            text=row['context']+'\nPytanie: '+row['question']
            encoded=tokenizer.encode(text)
            ids=[tokenizer.token_to_id('[BOS]'),tokenizer.token_to_id('[USER]')]+encoded.ids+[tokenizer.token_to_id('[ASSISTANT]')]
            if len(ids)>self.encoders.config['context']:
                raise ValueError('Full TSI encoder context overflow; input was not truncated')
            x=torch.tensor([ids],device=device);length=torch.tensor([len(ids)],device=device)
            groups=torch.tensor([source_role_groups(text,encoded)],device=device)
            # Request-local states: no cache or detached tensors in joint training.
            first=self.encoders.cores[0].represent(x,length,groups)[1]
            second=self.encoders.cores[1].represent(x,length,groups)[1]
            # Remove delimiters before concatenating, retaining both full paths.
            states.append(torch.cat((first[0,2:-1],second[0,2:-1]),0))
        size=max(len(s) for s in states)
        external=torch.stack([F.pad(s,(0,0,0,size-len(s))) for s in states])
        padding=torch.arange(size,device=device)[None]>=torch.tensor([len(s) for s in states],device=device)[:,None]
        return {**memory,'encoder_memory':external,'encoder_padding':padding}

    def step(self,previous,state,memory):
        if 'encoder_memory' not in memory:raise ValueError('Both encoder memories are required')
        attended,_=self.encoder_attention(self.encoder_query_norm(state)[:,None],memory['encoder_memory'],memory['encoder_memory'],key_padding_mask=memory['encoder_padding'],need_weights=False)
        # Experimental excitation is request-local state, absent from saved
        # weights. Normal training/inference always uses the zero default.
        excitation=getattr(self,'encoder_excitation',0.0)
        return super().step(previous,state+(self.encoder_gate+excitation).tanh()*attended[:,0],memory)

    def verify_logic(self):return self.logic_guard.verify()


def initialize_integrated(evidence_path,source_path=None):
    from evidence_generator import load_evidence_generator
    from entry_memory_runtime import restore_entry_runtime
    source_record=json.loads((W/'MODEL_FOR_SOURCE_TESTS.json').read_text(encoding='utf-8'))
    source_path=Path(source_path) if source_path else W/source_record['checkpoint']
    if hashlib.sha256(source_path.read_bytes()).hexdigest()!=source_record['sha256']:
        raise ValueError('Full encoder checkpoint provenance mismatch')
    cp=torch.load(source_path,map_location='cpu',weights_only=True)
    runtime,guard=restore_entry_runtime(cp)
    existing,tok=load_evidence_generator(evidence_path)
    model=IntegratedEvidenceModel(existing.reader,runtime.encoders)
    incompatible=model.load_state_dict(existing.state_dict(),strict=False)
    assert not incompatible.unexpected_keys
    assert all(name.startswith(('encoders.','encoder_attention.','encoder_query_norm.')) or name=='encoder_gate' for name in incompatible.missing_keys)
    for name,value in existing.state_dict().items():assert torch.equal(model.state_dict()[name],value),name
    meta=dict(source_checkpoint_sha256=source_record['sha256'],encoder_checkpoint=cp['encoder_checkpoint'],
              frozen_logic_policy=guard.manifest(),source_file=source_record['checkpoint'])
    model.verify_logic()
    return model,tok,meta


def integrated_payload(model,reader_config,encoder_meta,step,**extra):
    model.verify_logic()
    return dict(format='tsi_integrated_evidence_v1',reader_config=reader_config,encoder_meta=encoder_meta,
                weights=model.state_dict(),step=step,**extra)


def restore_integrated(cp):
    from native_generator import Generator
    from neural_span_reader import NeuralSpanReader,FrozenLemmaMatrix
    from tokenizers import Tokenizer
    # Reuse the established shared-library bootstrap used by the full TSI
    # loader; the standalone reader process does not otherwise import it.
    from research_model_runtime import restore_joint
    cfg=cp['reader_config']
    reader=NeuralSpanReader(Generator(**cfg['config']),bidirectional=cfg.get('bidirectional',False),lexical_matrix=cfg.get('lexical_matrix',False))
    if cfg.get('lemma_features'):
        path=(W/cfg['lexicon_relative_path']).resolve()
        if not path.is_relative_to(W) or hashlib.sha256(path.read_bytes()).hexdigest()!=cfg['lexicon_sha256']:
            raise ValueError('Morphology checksum mismatch')
        reader.lemma_matrix=FrozenLemmaMatrix(path)
    encoders=restore_joint(cp['encoder_meta']['encoder_checkpoint'])
    model=IntegratedEvidenceModel(reader,encoders)
    model.load_state_dict(cp['weights'],strict=True)
    # Rebuild references from the immutable original policy, not the loaded
    # trainable state, so corrupted compiled matrices cannot bless themselves.
    expected=cp['encoder_meta']['frozen_logic_policy']
    if model.logic_guard.manifest()!=expected:
        # Guard references were made before loading weights; verify again.
        raise ValueError('Original frozen logic provenance mismatch')
    model.verify_logic()
    return model.eval(),Tokenizer.from_str(cfg['tokenizer_json'])
