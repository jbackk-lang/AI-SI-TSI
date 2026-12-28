"""Protected output construction from supplied data and an explicit plan.

The matrix executes instructions; it does not infer their meaning or invent
facts. Its results are separate from the raw language decoder's measurements.
"""
from collections.abc import Mapping
import torch
from torch import nn
from .core import EOS,encode


class MissingFields(ValueError):
    def __init__(self,fields):
        self.fields=fields;super().__init__('Missing fields: '+', '.join(fields))


class OutputConstructor(nn.Module):
    COPY,LITERAL,STOP=0,1,2

    def __init__(self,max_bytes=1000000):
        super().__init__();self.max_bytes=max_bytes
        self.register_buffer('emission_rules',torch.tensor([[4,259],[4,259],[EOS,EOS]],dtype=torch.long))

    def verify(self):
        expected=torch.tensor([[4,259],[4,259],[EOS,EOS]],device=self.emission_rules.device)
        if not torch.equal(self.emission_rules,expected):raise RuntimeError('Protected output rules changed')
        return True

    def compile(self,data,steps):
        if not isinstance(data,Mapping) or not isinstance(steps,(list,tuple)) or not steps:
            raise ValueError('Explicit data and a nonempty output plan required')
        def flatten(nodes,depth=0):
            if depth>32 or not isinstance(nodes,(list,tuple)) or not nodes:raise ValueError('Invalid or overly nested clause plan')
            for node in nodes:
                if isinstance(node,dict) and set(node)=={'clause'}:
                    yield from flatten(node['clause'],depth+1)
                else:yield node
        steps=list(flatten(steps))
        used=[]
        for step in steps:
            if not isinstance(step,dict) or len(step)!=1:raise ValueError('A step must contain one field or one literal')
            if set(step)=={'field'}:
                name=step['field']
                if not isinstance(name,str) or not name:raise ValueError('A field name is required')
                if name not in used:used.append(name)
            elif set(step)=={'literal'}:
                if not isinstance(step['literal'],str):raise ValueError('Literal must be text')
            else:raise ValueError('Unknown output instruction')
        missing=[name for name in used if name not in data or data[name] is None or data[name]=='']
        if missing:raise MissingFields(missing)
        source=[];spans={}
        # Source order and output order are independent.
        for name,value in data.items():
            if name not in used:continue
            if not isinstance(value,str):raise ValueError('Data fields must be text')
            start=len(source);source.extend(encode(value));spans[name]=(start,len(source))
            if len(source)>self.max_bytes:raise ValueError('Source exceeds output-constructor capacity')
        matrix=[]
        for step in steps:
            if 'field' in step:
                start,end=spans[step['field']];matrix.extend((self.COPY,i) for i in range(start,end))
            else:matrix.extend((self.LITERAL,v) for v in encode(step['literal']))
            if len(matrix)>self.max_bytes:raise ValueError('Output exceeds capacity; no text was truncated')
        matrix.append((self.STOP,EOS));device=self.emission_rules.device
        return torch.tensor(source,dtype=torch.long,device=device),torch.tensor(matrix,dtype=torch.long,device=device)

    def forward(self,source,matrix):
        self.verify()
        if source.ndim!=1 or matrix.ndim!=2 or matrix.shape[1]!=2 or not len(matrix):raise ValueError('Invalid output matrix')
        if len(source)>self.max_bytes or len(matrix)>self.max_bytes+1:raise ValueError('Output matrix exceeds capacity')
        if source.dtype!=torch.long or matrix.dtype!=torch.long:raise ValueError('Integer matrix required')
        if source.device!=matrix.device:raise ValueError('Source and matrix must share a device')
        op,value=matrix.unbind(1)
        if ((op<self.COPY)|(op>self.STOP)).any():raise ValueError('Unknown matrix operation')
        stop=op==self.STOP
        if int(stop.sum())!=1 or not bool(stop[-1]) or int(value[-1])!=EOS:raise ValueError('Exactly one final STOP required')
        copying=op==self.COPY;literal=op==self.LITERAL
        if copying.any() and ((value[copying]<0)|(value[copying]>=len(source))).any():raise ValueError('Copy position outside source')
        result=value.clone()
        result[copying]=source[value[copying]]
        limits=self.emission_rules.to(result.device)[op]
        if ((result<limits[:,0])|(result>limits[:,1])).any():raise ValueError('Token contradicts protected emission rule')
        return result

    @torch.no_grad()
    def construct(self,data,steps):
        try:source,matrix=self.compile(data,steps)
        except MissingFields as error:
            return dict(status='needs_data',text='',missing_fields=error.fields,answer_path='planned_output_matrix',raw_reader_generation_used=False)
        tokens=self(source,matrix)
        raw=bytes(v-4 for v in tokens[:-1].tolist());text=raw.decode('utf-8',errors='strict')
        return dict(status='constructed',text=text,termination='planned_stop',answer_path='planned_output_matrix',
            output_bytes=len(raw),matrix_rows=len(matrix),all_steps_executed=True,raw_reader_generation_used=False)

    def sentence(self,data,order,terminal='.'):
        if not isinstance(order,(list,tuple)) or not order or not isinstance(terminal,str):raise ValueError('Ordered fields required')
        steps=[]
        for index,name in enumerate(order):
            if index:steps.append({'literal':' '})
            steps.append({'field':name})
        if terminal:steps.append({'literal':terminal})
        return self.construct(data,steps)
