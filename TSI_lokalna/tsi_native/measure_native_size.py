from pathlib import Path
import json, torch, sys
from datetime import date
from research_model_runtime import load_research_runtime
W=Path(__file__).resolve().parent
measurement_date=date.fromisoformat(sys.argv[1] if len(sys.argv)>1 else '2026-10-23').isoformat()
torch.set_num_threads(1)
runtime,guard,provenance=load_research_runtime('accepted')
source=runtime.encoders; decoder=runtime.decoder
source_parameters=sum(p.numel() for p in source.parameters())
decoder_parameters=sum(p.numel() for p in decoder.parameters())
parameter_bytes=sum(p.numel()*p.element_size() for model in (source,decoder) for p in model.parameters())
checkpoint=W/provenance['checkpoint']
saved=torch.load(checkpoint,weights_only=True,map_location='cpu')
has_training_state=any(k in saved for k in ('optimizer','optimizer_state_dict','torch_rng','sample_rng'))
result={'date':measurement_date,'encoder_parameters':source_parameters,'decoder_parameters':decoder_parameters,
 'total_parameters':source_parameters+decoder_parameters,'parameter_bytes':parameter_bytes,
 'parameter_MB':parameter_bytes/1000000,'checkpoint_bytes':checkpoint.stat().st_size,
 'checkpoint_MB':checkpoint.stat().st_size/1000000,'decoder_config':decoder.config,
 'accepted_checkpoint_sha256':provenance['loaded_sha256'],
 'checkpoint_includes_training_state':has_training_state,'application_deployed':False,
 'note':'Parameter bytes describe model tensors, not a complete portable package. Optimizer presence is checked in the saved checkpoint.'}
(W/f"native-size-{measurement_date.replace('-','')}.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
