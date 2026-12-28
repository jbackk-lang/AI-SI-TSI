"""Explicit checkpoint provenance for subsequent TSI research tests."""
from pathlib import Path
import sys
import json
import hashlib
import torch
from tokenizers import Tokenizer

W = Path(__file__).resolve().parent
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from logic_weight_guard import LogicWeightGuard


def load_research_runtime(which=None):
    manifest = json.loads((W / 'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
    if which is None:
        which = manifest['default_for_subsequent_research_tests']
    if which not in ('latest_trained', 'accepted'):
        raise ValueError('Choose latest_trained or accepted')
    record = manifest[which]
    path = (W / record['checkpoint']).resolve()
    if not path.is_relative_to(W.resolve()):
        raise ValueError('Research checkpoint must stay within the research workspace')
    actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual_hash != record['sha256']:
        raise ValueError('Research checkpoint hash mismatch')
    cp = torch.load(path, weights_only=True, map_location='cpu')
    runtime, guard = _restore_raw(cp)
    return runtime, guard, {**record, 'which': which, 'loaded_sha256': actual_hash}


def _restore_raw(cp):
    if cp.get('format') == 'tsi_entry_memory_readout_v1':
        from entry_memory_runtime import restore_entry_runtime
        return restore_entry_runtime(cp)
    if cp.get('format') == 'tsi_matrix_memory_readout_v1':
        from matrix_memory_runtime import restore_matrix_runtime
        return restore_matrix_runtime(cp)
    if cp.get('format') != 'tsi_end_to_end_direct_v1':
        raise ValueError('Unsupported joint checkpoint')
    source = restore_joint(cp['encoder_checkpoint']).eval()
    guard = LogicWeightGuard(source)
    if guard.manifest() != cp['frozen_logic_policy']:
        raise ValueError('Frozen rule provenance mismatch')
    decoder = CrossAttentionDecoder(context_width=cp['cross_attention_context_width'], **cp['generator_config'])
    decoder.load_state_dict(cp['generator_weights']); decoder.eval()
    runtime = DirectDecoderRuntime(source, decoder, Tokenizer.from_str(cp['tokenizer_json']))
    runtime.conversation_role_tokens=cp.get('conversation_role_tokens',False)
    runtime.conversation_current_query=cp.get('conversation_current_query',False)
    return runtime, guard


def load_integrated_research_runtime(folder):
    """Load the explicit integration bundle, including learned operator weights.

    Historical load_research_runtime deliberately remains a raw-decoder loader.
    """
    from integrated_logic_runtime import IntegratedLogicRuntime
    folder=Path(folder).resolve()
    if not folder.is_relative_to(W.resolve()):raise ValueError('Bundle outside workspace')
    manifest=json.loads((folder/'bundle.json').read_text(encoding='utf-8'))
    path=folder/'integrated.pt'
    actual=hashlib.sha256(path.read_bytes()).hexdigest()
    if actual!=manifest['sha256']:raise ValueError('Integrated bundle hash mismatch')
    cp=torch.load(path,weights_only=True,map_location='cpu')
    if cp.get('format')!='tsi_integrated_logic_v1':raise ValueError('Unsupported integration bundle')
    raw,guard=_restore_raw(cp['raw_checkpoint'])
    return IntegratedLogicRuntime(raw,cp['logic_weights']),guard,manifest


def load_timdr_research_runtime(observer,which=None):
    """Use an explicit semantic observer for bounded, traceable neural revision."""
    from timdr_language import TimdrLanguageRuntime
    raw,guard,record=load_research_runtime(which)
    return TimdrLanguageRuntime(raw,observer,guard),guard,record
