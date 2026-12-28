"""One explicit field contract for retrieved evidence, using TSI's neural decoder.

Retrieval chooses the record. The caller declares the requested field. Every
field remains in the decoder's source; output is never replaced by a renderer.
"""
import torch
from tsi_rebuild_20261028.core import encode, EOS
from tsi_rebuild_20261028.plan_decoder import prepare

def serialize_record(values,requested):
    if not isinstance(values,dict) or not values or requested not in values:
        raise ValueError('A record and an existing requested field are required')
    source=[];spans={}
    for key,value in values.items():
        if not isinstance(key,str) or not key or not isinstance(value,str) or not value:
            raise ValueError('Record fields must contain nonempty text')
        source.extend(encode(key+'='));start=len(source)
        source.extend(encode(value));spans[key]=(start,len(source));source.extend(encode(';'))
    return source,spans

def compile_record(values,requested,max_context=96):
    source,spans=serialize_record(values,requested)
    start,end=spans[requested]
    matrix=[(0,i) for i in range(start,end)]+[(2,EOS)]
    source_tensor=torch.tensor(source,dtype=torch.long)
    prepared=prepare(source_tensor,torch.tensor(matrix,dtype=torch.long),max_context=max_context)
    return prepared,spans

def read_record(model,values,requested,*,hint_strength=0.):
    try:
        source,spans=serialize_record(values,requested)
        if len(source)+3>model.config['max_context']:
            result=read_windows(model,source,spans,requested,hint_strength)
            matches=result['text']==values[requested]
            return {**result,'source_match':matches,'status':'read' if result['status']=='read' and matches else 'read_error'}
        prepared,spans=compile_record(values,requested,model.config['max_context'])
    except ValueError as exc:
        return dict(status='record_not_read',text='',reason=str(exc),truncated=False,
                    neural_generation_used=False)
    result=model.generate_plan([prepared],hint_strength=hint_strength)[0]
    matches=result['text']==values[requested]
    return dict(**result,status='read' if result['plan_complete'] and result['utf8_valid'] and matches else 'read_error',source_match=matches,
        requested_field=requested,field_spans=spans,all_record_fields_in_source=True,
        field_selection_supplied=True,neural_generation_used=True,answer_substitution=False)

def read_windows(model,source,spans,requested,hint_strength):
    """Feed every UTF-8-safe source window; concatenate neural emissions only."""
    budget=model.config['max_context']-3
    if budget<4:raise ValueError('Context cannot hold a UTF-8 character')
    field_start,field_end=spans[requested];offset=0;trace=[];parts=[]
    while offset<len(source):
        end=min(len(source),offset+budget)
        # Do not cut through a multibyte character in source or output.
        while end<len(source) and ((source[end]-4)&0xC0)==0x80:end-=1
        if end<=offset:raise ValueError('Window cannot advance')
        lo=max(offset,field_start);hi=min(end,field_end)
        matrix=[(0,i-offset) for i in range(lo,hi)]+[(2,EOS)]
        prepared=prepare(torch.tensor(source[offset:end],dtype=torch.long),
            torch.tensor(matrix,dtype=torch.long),max_context=model.config['max_context'])
        out=model.generate_plan([prepared],hint_strength=hint_strength)[0]
        trace.append(dict(source_start=offset,source_end=end,**out));parts.append(out['text'])
        if not out['plan_complete'] or not out['utf8_valid']:
            return dict(status='read_error',text=''.join(parts),windows=trace,
                neural_generation_used=True,answer_substitution=False,truncated=False)
        offset=end
    return dict(status='read',text=''.join(parts),termination='model_eos',windows=trace,
        window_count=len(trace),source_bytes=len(source),requested_field=requested,field_spans=spans,
        all_record_fields_in_source=True,field_selection_supplied=True,neural_generation_used=True,
        answer_substitution=False,plan_complete=True,utf8_valid=True,truncated=False)
