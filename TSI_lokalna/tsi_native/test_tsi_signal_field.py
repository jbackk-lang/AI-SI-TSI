import torch
from tsi_clean_core import BOS,SEP,PAD,encode
from tsi_signal_field import describe_signal,build_field,InformationField

def test_information_natures():
    assert describe_signal('kot')['kind']=='PARTICLE'
    assert describe_signal('π')['kind']=='PARTICLE'
    story='Rano dziewczynka wyszła z domu. Zobaczyła nad lasem chmury, więc wróciła po parasol. Po drodze spotkała kolegę i razem poszli do szkoły, opowiadając sobie o wczorajszej wycieczce.'
    dialogue='Ty: Kiedy będzie nasze spotkanie?\nTSI: Jutro rano, przy bibliotece.\nTy: Czy możemy przełożyć spotkanie na wieczór?\nTSI: Tak, ustalmy wspólnie godzinę spotkania.'
    assert describe_signal(story)['kind']=='WAVE'
    assert describe_signal(dialogue)['kind']=='HYBRID'

def test_field_preserves_source_and_zero_coupling():
    source=torch.tensor([[BOS]+encode('kot')+[SEP,PAD]])
    before=source.clone();h=torch.randn(1,source.shape[1],8);padding=source==PAD
    same,profiles=build_field(h,source,padding,0.)
    assert same is h and torch.equal(source,before)
    field,_=build_field(h,source,padding,.1)
    assert field.shape==h.shape and torch.isfinite(field).all()
    assert torch.equal(source,before) and torch.equal(field[padding],h[padding])
    module=InformationField()
    learned=module(h,source,padding)
    assert torch.equal(learned,h)
    (learned*torch.randn_like(learned)).sum().backward()
    assert module.gate.grad is not None and torch.isfinite(module.gate.grad) and module.gate.grad.abs()>0

if __name__=='__main__':
    test_information_natures();test_field_preserves_source_and_zero_coupling()
    print('2/2 signal nature and field suites passed')
