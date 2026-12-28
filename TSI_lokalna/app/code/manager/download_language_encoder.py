"""Download public pinned safetensors only; no inference or private data upload."""
from pathlib import Path
import os,json
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
os.environ['HF_HUB_DISABLE_XET']='1'
from huggingface_hub import model_info,snapshot_download

HERE=Path(__file__).resolve().parent
MODEL='MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli'
def main():
 info=model_info(MODEL,token=False)
 revision=info.sha
 print(json.dumps(dict(model=MODEL,revision=revision,status='downloading_public_model')),flush=True)
 path=snapshot_download(repo_id=MODEL,revision=revision,token=False,cache_dir=HERE/'pretrained_cache',allow_patterns=['config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','sentencepiece.bpe.model','model.safetensors'],max_workers=2)
 assert (Path(path)/'model.safetensors').is_file()
 spec=dict(model=MODEL,revision=revision,path=str(path),source='https://huggingface.co/'+MODEL,license='mit',remote_code=False,token_used=False,scope='Public language encoder; all later inference local. Its prior language training is external to TSI.')
 (HERE/'pretrained_language.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(dict(status='download_completed',**spec)),flush=True)

if __name__=='__main__':main()
