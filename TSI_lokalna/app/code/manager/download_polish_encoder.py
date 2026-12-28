"""Download pinned public Polish pretrained weights, without account token."""
from pathlib import Path
import os,json
os.environ['HF_HUB_DISABLE_TELEMETRY']='1';os.environ['HF_HUB_DISABLE_XET']='1'
from huggingface_hub import model_info,snapshot_download

HERE=Path(__file__).resolve().parent
def main():
 name='allegro/herbert-base-cased';info=model_info(name,token=False);available={s.rfilename for s in info.siblings}
 weight='model.safetensors' if 'model.safetensors' in available else 'pytorch_model.bin'
 files=[f for f in ['config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','vocab.json','merges.txt','README.md','LICENSE','LICENSE.txt',weight] if f in available]
 print(json.dumps(dict(model=name,revision=info.sha,weight=weight,status='downloading')),flush=True)
 path=snapshot_download(name,revision=info.sha,token=False,cache_dir=HERE/'pretrained_cache',allow_patterns=files,max_workers=2)
 spec=dict(model=name,revision=info.sha,path=str(path),source='https://huggingface.co/'+name,license='CC BY 4.0',authors='Allegro ML Research and Linguistic Engineering Group, Institute of Computer Science, Polish Academy of Sciences; Mroczkowski, Rybak, Wróblewska, Gawlik (2021)',weight_format=weight,remote_code=False,token_used=False)
 (HERE/'pretrained_polish.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(spec),flush=True)

if __name__=='__main__':main()
