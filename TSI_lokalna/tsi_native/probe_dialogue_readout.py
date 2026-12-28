from pathlib import Path
import sys,json,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from dialogue_readout import DialogueReadout,answer
torch.set_num_threads(2)
R=W/'open-dialogue-2026-10-21/causal-readout-v1'
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu');model=restore_joint(cp)
c=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu')
head=DialogueReadout(c['width'],c['vocab'],model.cores[1].base.output.weight);head.load_state_dict(c['weights']);head.eval()
prompts=['Chcę zacząć pisać opowieść, ale nie wiem od czego.','Jak rozumiesz programowanie?','Wyjaśnij prosto, czym jest algorytm.','Cześć, o czym możemy porozmawiać?','Użytkownik: Odbiór paczki jest w sobotę o 12.\nTSI: Rozumiem.\nUżytkownik: Poprawiam: o 14. Jaka jest aktualna godzina?','Użytkownik: Maria schowała bilet do kieszeni, a później do portfela.\nTSI: Rozumiem.\nUżytkownik: Gdzie jest bilet?','Czy wiesz, gdzie odbędzie się moja wizyta?','Napisz krótką wiadomość z prośbą o inny termin spotkania.']
out=[]
for p in prompts:
    out.append({'prompt':p,'generated':answer(model,head,p,90)})
    (R/'fresh-probes.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False),flush=True)
