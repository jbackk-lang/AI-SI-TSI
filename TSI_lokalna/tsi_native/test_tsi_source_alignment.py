import torch
from tsi_source_alignment import SourceAlignmentTeacher


def test_training_supervision_preserves_forward_and_reaches_queries_keys():
    torch.manual_seed(3)
    module=torch.nn.MultiheadAttention(12,3,batch_first=True).eval()
    q=torch.randn(1,3,12,requires_grad=True);k=torch.randn(1,5,12,requires_grad=True)
    expected=module(q,k,k,need_weights=False)[0].detach()
    teacher=SourceAlignmentTeacher(module)
    actual=module(q,k,k,need_weights=False)[0]
    assert torch.equal(actual.detach(),expected)
    source=torch.tensor([[1,ord('x')+4,ord('a')+4,ord('b')+4,3]])
    row=dict(task='lemma',field='NAZWA',answer='ab',record_spans=[dict(fields=[dict(field='slowo',byte_start=1,byte_end=3)])])
    loss=teacher.loss([row],source)
    gradients=torch.autograd.grad(loss,[q,k,module.in_proj_weight])
    assert all(torch.isfinite(g).all() and float(g.norm())>0 for g in gradients)
    try:
        teacher.loss([{**row,'answer':'ac'}],source)
        raise AssertionError('Corrupted source annotation accepted')
    except ValueError:pass
    teacher.close()
    assert not module._forward_pre_hooks


if __name__=='__main__':
    test_training_supervision_preserves_forward_and_reaches_queries_keys()
    print('Alignment: unchanged forward, valid source spans, decoder/encoder-side gradients passed')
