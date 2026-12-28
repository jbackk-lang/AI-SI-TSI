"""Read-only input/encoder/decoder localization after the short copy lesson."""
import json
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,BOS,EOS,SEP,encode,decode
from tsi_learning_lineage import training_head


@torch.no_grad()
def main():
    root=Path(__file__).resolve().parent;torch.set_num_threads(2)
    path,head=training_head(root);checkpoint=torch.load(path,map_location='cpu',weights_only=True)
    model=CleanTSI(**checkpoint['config']);model.load_state_dict(checkpoint['weights']);model.eval()
    words=['kot','dom','las','oko'];texts=[f'{word} =\nwynik: ' for word in words]
    tokens=[model.source_tokens(text,enrich_lexicon=False) for text in texts]
    assert all(decode(ids)==text for ids,text in zip(tokens,texts))
    source=torch.tensor([[BOS]+ids+[SEP] for ids in tokens])
    memory,padding=model.encode_source(source)
    cosine=F.normalize(memory.flatten(1),dim=1)@F.normalize(memory.flatten(1),dim=1).T
    losses=torch.empty(4,4);prefix_diagnostics=[]
    for j,word in enumerate(words):
        prefix=torch.tensor([[BOS]+encode(word)]*4)
        target=torch.tensor([encode(word)+[EOS]]*4)
        logits=model.decode_prefix(prefix,memory,padding)
        losses[:,j]=F.cross_entropy(logits.transpose(1,2),target,reduction='none').mean(1)
        scores=logits[j];gold=target[j]
        prefix_diagnostics.append(dict(word=word,
            expected_token_ids=gold.tolist(),predicted_token_ids=scores.argmax(-1).tolist(),
            gold_ranks=(scores>scores.gather(-1,gold[:,None])).sum(-1).add(1).tolist()))
    report=dict(checkpoint=head,weights_changed=False,input_bytes_exact=True,
                words=words,encoder_pairwise_cosine=cosine.tolist(),
                cross_entropy_by_input_and_candidate=losses.tolist(),
                preferred_candidate=[words[i] for i in losses.argmin(1).tolist()],
                gold_prefix_diagnostics=prefix_diagnostics,
                scope='Distinct representations do not prove understanding; gold-prefix predictions are not raw generation')
    (root/'AUDYT_KOPIOWANIA_SLOW_TSI_20261028.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
