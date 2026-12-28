import unittest
import torch
from .core import TSIRebuilt,BOS,SEP,PAD,encode
from .incremental import DecoderCache


class CacheTests(unittest.TestCase):
    def test_every_prefix_matches_full_decoder_with_padding(self):
        torch.set_num_threads(2);torch.manual_seed(382)
        model=TSIRebuilt(width=32,heads=2,layers=2,field_router=True,position_copy=True,bounded_copy=True).double().eval()
        rows=[[BOS]+encode(text)+[SEP] for text in ('kot =','łódź =','slowo=kot;typ=ssak;?typ=')]
        source=torch.full((len(rows),max(map(len,rows))),PAD,dtype=torch.long)
        for i,row in enumerate(rows):source[i,:len(row)]=torch.tensor(row)
        prefix=torch.tensor([[1,101,102,103,104,105],[1,105,0,103,106,107],[1,106,107,108,109,110]])
        with torch.no_grad():
            memory,padding=model.encode_source(source)
            for task in ('copy','field'):
                cache=DecoderCache(model,memory,padding);read=model.read_cache(memory,padding,source,task)
                for index in range(prefix.shape[1]):
                    expected=model.decode_prefix(prefix[:,:index+1],memory,padding,source,task)[0][:,-1]
                    token=prefix[:,index:index+1];hidden=cache.step(token,index)
                    actual=model.decode_prefix(token,memory,padding,source,task,hidden,
                        positions=torch.tensor([index]),read_cache=read)[0][:,-1]
                    self.assertLess(float((actual-expected).abs().max()),1e-9,(task,index))

    def test_raw_generation_and_request_isolation(self):
        torch.set_num_threads(2);torch.manual_seed(12)
        model=TSIRebuilt(width=32,heads=2,layers=1,field_router=True,position_copy=True,bounded_copy=True).eval()
        state={k:v.clone() for k,v in model.state_dict().items()}
        texts=['kot =','łódź =']
        cached=model.generate_many(texts,10,use_cache=True)
        reference=model.generate_many(texts,10,use_cache=False)
        self.assertEqual(cached,reference)
        model.generate('slowo=kot;typ=ssak;?typ=',10,task='field')
        self.assertEqual(model.generate_many(texts,10),cached)
        self.assertTrue(all(torch.equal(v,state[k]) for k,v in model.state_dict().items()))


if __name__=='__main__':unittest.main()
