"""Request-local plan synthesis from supplied roles and dependencies."""
import hashlib
import json
from collections.abc import Mapping
import torch
from torch import nn


class ResponsePlanner(nn.Module):
    ROLES=('subject','predicate','object','place','time','reason')

    def __init__(self):
        super().__init__()
        self.register_buffer('role_before',torch.ones(6,6,dtype=torch.bool).triu(1))
        self.register_buffer('sentence_required',torch.tensor([True,True,False,False,False,False]))

    def verify(self):
        expected=torch.ones(6,6,dtype=torch.bool,device=self.role_before.device).triu(1)
        if not torch.equal(self.role_before,expected):raise RuntimeError('Protected role-order rules changed')
        required=torch.tensor([True,True,False,False,False,False],device=self.sentence_required.device)
        if not torch.equal(self.sentence_required,required):raise RuntimeError('Protected sentence-completeness rules changed')
        return True

    def build(self,data,instructions=None):
        self.verify();instructions={} if instructions is None else instructions
        if not isinstance(data,Mapping) or not isinstance(instructions,dict):raise ValueError('Data and construction instructions required')
        if set(instructions)-{'roles','include','before','groups','terminal','kind'}:raise ValueError('Unknown planning instruction')
        kind=instructions.get('kind','sentence')
        if kind not in ('sentence','phrase'):raise ValueError('Select sentence or phrase construction')
        fields=instructions.get('include',list(data))
        if not isinstance(fields,list) or not fields or any(not isinstance(n,str) or not n for n in fields) or len(set(fields))!=len(fields):
            raise ValueError('Unique requested field names required')
        missing=[n for n in fields if n not in data or data[n] is None or data[n]=='']
        if missing:return dict(status='needs_data',missing_fields=missing,text='')
        if any(not isinstance(data[n],str) for n in fields):raise ValueError('Output data must be text')
        roles=instructions.get('roles',{})
        if not isinstance(roles,dict):raise ValueError('Role mapping required')
        selected={n:roles.get(n,n if n in self.ROLES else None) for n in fields}
        unknown=[n for n,r in selected.items() if r not in self.ROLES]
        if unknown:return dict(status='needs_instruction',missing_roles=unknown,text='')
        before=instructions.get('before',[])
        if not isinstance(before,list) or any(not isinstance(e,(list,tuple)) or len(e)!=2 or any(n not in fields for n in e) for e in before):
            raise ValueError('Dependencies must name two requested fields')
        groups=instructions.get('groups',[{'fields':fields}])
        if not isinstance(groups,list) or not groups:raise ValueError('Nonempty clause groups required')
        covered=set();steps=[];trace=[]
        for index,group in enumerate(groups):
            if not isinstance(group,dict) or set(group)-{'fields','connector'}:raise ValueError('Invalid clause group')
            members=group.get('fields')
            if not isinstance(members,list) or not members or len(set(members))!=len(members) or any(n not in fields for n in members):
                raise ValueError('Clause must name requested fields')
            covered.update(members)
            missing_roles=[r for i,r in enumerate(self.ROLES) if kind=='sentence' and self.sentence_required[i] and all(selected[n]!=r for n in members)]
            if missing_roles:return dict(status='needs_data',missing_roles=missing_roles,clause=index,text='')
            duplicates=[role for role in self.ROLES if sum(selected[n]==role for n in members)>1]
            if duplicates:return dict(status='needs_instruction',ambiguous_roles=duplicates,clause=index,text='')
            edges=set()
            for left in members:
                for right in members:
                    if self.role_before[self.ROLES.index(selected[left]),self.ROLES.index(selected[right])]:edges.add((left,right))
            for left,right in before:
                if left in members and right in members:edges.add((left,right))
            remaining=set(members);order=[]
            while remaining:
                ready=sorted(n for n in remaining if not any(b==n and a in remaining for a,b in edges))
                if not ready:return dict(status='needs_instruction',reason='contradictory_dependencies',clause=index,text='')
                order.append(ready[0]);remaining.remove(ready[0])
            connector=group.get('connector','' if index==0 else ' ')
            if not isinstance(connector,str):raise ValueError('Connector must be supplied text')
            if connector:steps.append({'literal':connector})
            clause=[]
            for i,name in enumerate(order):
                if i:clause.append({'literal':' '})
                clause.append({'field':name})
            steps.append({'clause':clause});trace.append(dict(fields=order,dependencies=[list(e) for e in sorted(edges)]))
        if covered!=set(fields):return dict(status='needs_instruction',unplaced_fields=sorted(set(fields)-covered),text='')
        sequence=[n for group in trace for n in group['fields']]
        if any(sequence.count(n)>1 for edge in before for n in edge):
            return dict(status='needs_instruction',reason='dependency_needs_clause_identifier',text='')
        if any(sequence.index(a)>=sequence.index(b) for a,b in before):
            return dict(status='needs_instruction',reason='contradictory_clause_order',text='')
        terminal=instructions.get('terminal','.')
        if not isinstance(terminal,str):raise ValueError('Terminal must be text')
        if terminal:steps.append({'literal':terminal})
        digest=hashlib.sha256(json.dumps(dict(steps=steps,data={n:data[n] for n in fields}),ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        return dict(status='planned',steps=steps,clauses=trace,plan_id=digest,plan_scope='supplied roles and dependencies; no free-text interpretation')
