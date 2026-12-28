"""Restore compatible Oct-18 components; initialize later components anew.

This is a documented reconstruction, not a nonexistent full historic snapshot.
All current trainable parameters are initialized before historical restoration.
"""
import copy,hashlib,json
from pathlib import Path
import torch
from torch import nn
from tokenizers import Tokenizer
from evidence_generator import load_evidence_generator

W=Path(__file__).resolve().parent
R=W/'historical-foundation-20261026-v1';R.mkdir(exist_ok=False)
torch.set_num_threads(1);torch.manual_seed(261018)
base=W/'integrated-evidence-20261026-v1/accepted-seed.pt'
root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training')))
native_path=root/'native-language-2026-10-18/candidate.pt'
language_path=root/'core-language-2026-10-18/candidate.pt'
native=torch.load(native_path,map_location='cpu',weights_only=True)
language=torch.load(language_path,map_location='cpu',weights_only=True)
base_cp=torch.load(base,map_location='cpu',weights_only=True)
model,tok=load_evidence_generator(base)
before={k:v.clone() for k,v in model.state_dict().items()}
initialized=set();custom=[]
with torch.no_grad():
    for name,module in model.named_modules():
        parameters=dict(module.named_parameters(recurse=False))
        if not any(p.requires_grad for p in parameters.values()):continue
        frozen={k:p.clone() for k,p in parameters.items() if not p.requires_grad}
        if isinstance(module,nn.MultiheadAttention):module._reset_parameters()
        elif hasattr(module,'reset_parameters'):module.reset_parameters()
        else:
            for key,p in parameters.items():
                if not p.requires_grad:continue
                if p.ndim==0:p.zero_()
                elif key=='branch_logits' or key=='bias_table' or key=='null_value':p.zero_()
                else:nn.init.normal_(p,std=.02)
                custom.append(name+'.'+key)
        for key,value in frozen.items():parameters[key].copy_(value)
        initialized.update(id(p) for p in parameters.values() if p.requires_grad)
    assert all(id(p) in initialized for p in model.parameters() if p.requires_grad)
    model.reader.backbone.apply(model.reader.backbone.init)
    for core in model.encoders.cores:core.base.apply(core.base.init)
    model.read_prior_strength.fill_(1.)
    model.encoder_gate.fill_(.001)
    state=model.state_dict();restored=[];position_slices=[]
    for i,core in enumerate(model.encoders.cores):
        for key,value in native['weights'].items():
            name=f'encoders.cores.{i}.base.'+key
            if state[name].shape==value.shape:state[name].copy_(value);restored.append(name)
            elif key=='position.weight':
                assert state[name].shape[1:]==value.shape[1:] and state[name].shape[0]>=value.shape[0]
                state[name][:len(value)].copy_(value)
                position_slices.append(dict(name=name,restored_rows=len(value),new_rows=len(state[name])-len(value)))
            else:raise ValueError('Historical transformer shape mismatch: '+name)
        for key,value in language['weights'].items():
            name=f'encoders.cores.{i}.retained.language.'+key
            assert state[name].shape==value.shape,name
            state[name].copy_(value);restored.append(name)
    model.load_state_dict(state,strict=True)
assert model.verify_logic()
old_tokenizer=Tokenizer.from_file(str(native_path.with_name('tokenizer.json')))
meta=copy.deepcopy(base_cp['encoder_meta'])
tokenizer_equal=json.loads(model.encoders._tokenizer.to_str())==json.loads(old_tokenizer.to_str())
meta['encoder_checkpoint']['tokenizer_json']=old_tokenizer.to_str()
model.encoders._tokenizer=old_tokenizer
for core in model.encoders.cores:core._tokenizer=old_tokenizer
state=model.state_dict()
for name in restored:
    key=name.split('.base.',1)[1] if '.base.' in name else name.split('.retained.language.',1)[1]
    reference=native['weights'][key] if '.base.' in name else language['weights'][key]
    assert torch.equal(state[name],reference),name
payload=dict(format='tsi_integrated_evidence_v1',reader_config=base_cp['reader_config'],
             encoder_meta=meta,weights=state,step=0)
target=R/'seed.pt';torch.save(payload,target)
report=dict(reconstruction_not_full_historical_snapshot=True,
    history_sources=[dict(component='transformer',date='2026-10-18',phase=native.get('phase'),step=native.get('step'),sha256=hashlib.sha256(native_path.read_bytes()).hexdigest()),
                     dict(component='language_and_memory',date='2026-10-18',step=language.get('step'),sha256=hashlib.sha256(language_path.read_bytes()).hexdigest())],
    architecture_parameters=sum(p.numel() for p in model.parameters()),
    all_trainable_parameters_initialized_before_restore=True,
    historical_tensors_restored=len(restored),historical_parameter_names=restored,
    position_slices=position_slices,old_encoder_tokenizer_preserved=True,
    encoder_tokenizer_was_already_equal=tokenizer_equal,
    fresh_components=['reader','response_decoder','encoder_attention','later learned role/source/readout connections','unrestored trainable evidence components'],
    frozen_schema_tensors_unchanged=model.verify_logic(),
    fresh_reader_changed=not torch.equal(before['reader.backbone.embedding.weight'],state['reader.backbone.embedding.weight']),
    fresh_decoder_changed=not torch.equal(before['cell.weight_hh'],state['cell.weight_hh']),
    custom_parameters_initialized=custom,optimizer_history_carried=False,
    checkpoint='historical-foundation-20261026-v1/seed.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
    production_changed=False)
# Reload the complete artifact and check tokenizers and every saved tensor.
reloaded,reloaded_tok=load_evidence_generator(target)
assert reloaded.verify_logic()
assert json.loads(reloaded.encoders._tokenizer.to_str())==json.loads(old_tokenizer.to_str())
assert all(torch.equal(v,reloaded.state_dict()[k]) for k,v in state.items())
report['full_reload_identical']=True
(R/'reconstruction.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ('historical_parameter_names','custom_parameters_initialized')},ensure_ascii=False),flush=True)
