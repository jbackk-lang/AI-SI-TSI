"""Saved research readout for frozen TSI features; no production routing."""
import torch
from quantum_reservoir_probe import reservoir

class QuantumSourceReadout:
    def __init__(self,bundle):
        if bundle.get('format')!='tsi_qrc_source_probe_v1':raise ValueError('Unknown QRC probe')
        self.bundle=bundle
    def predict_features(self,features,checkpoint_sha256):
        b=self.bundle
        if checkpoint_sha256!=b['encoder_checkpoint_sha256']:raise ValueError('Incompatible TSI feature checkpoint')
        if features.ndim!=2 or features.shape[1]!=b['full_mean'].numel():raise ValueError('Wrong TSI feature dimensions')
        with torch.no_grad():
            full=(features.double()-b['full_mean'])/b['full_scale']
            small=(full@b['pca'].T-b['small_mean'])/b['small_scale']
            q=reservoir(small,depth=b['depth'],seed=b['seed'])
            z=(q-b['quantum_mean'])/b['quantum_scale']
            scores=z@b['readout_weight']+b['readout_bias']
            return [b['labels'][int(i)] for i in scores.argmax(-1)]
