"""Small exact state-vector QRC on CPU; no QPU calls or downloaded code."""
import math,torch

def single(state,gate,wire,n):
    shaped=state.reshape(len(state),2**wire,2,2**(n-wire-1))
    result=torch.einsum('ij,bajc->baic',gate,shaped) if gate.ndim==2 else torch.einsum('bij,bajc->baic',gate,shaped)
    return result.reshape(len(state),2**n)

def ry(angle):
    c=(angle/2).cos();s=(angle/2).sin()
    return torch.stack((c,-s,s,c),-1).reshape(*angle.shape,2,2).to(torch.complex128)

def rz(angle):
    p=torch.exp(-.5j*angle);z=torch.zeros_like(p)
    return torch.stack((p,z,z,p.conj()),-1).reshape(*angle.shape,2,2)

def cnot(state,control,target,n):
    if control==target:raise ValueError('Distinct control and target required')
    index=torch.arange(2**n,device=state.device)
    perm=index ^ (((index>>(n-control-1))&1)<<(n-target-1))
    return state[:,perm]

def reservoir(features,depth=3,seed=17):
    if features.ndim!=2 or features.shape[1]!=8:raise ValueError('Eight classical input features required')
    n=4;angle=math.pi*torch.tanh(features.double()/2)
    state=torch.zeros(len(features),2**n,dtype=torch.complex128);state[:,0]=1
    H=torch.tensor([[1.,1.],[1.,-1.]],dtype=torch.complex128)/math.sqrt(2)
    for wire in range(n):state=single(state,H,wire,n)
    generator=torch.Generator().manual_seed(seed)
    phases=(torch.rand(depth,n,2,generator=generator,dtype=torch.float64)-.5)*2*math.pi
    for layer in range(depth):
        for wire in range(n):
            state=single(state,ry(angle[:,wire]+phases[layer,wire,0]),wire,n)
            state=single(state,rz(angle[:,wire+4]+phases[layer,wire,1]),wire,n)
        for wire in range(n):state=cnot(state,wire,(wire+1)%n,n)
    probability=state.abs().square()
    torch.testing.assert_close(probability.sum(-1),torch.ones(len(state),dtype=torch.float64),rtol=1e-12,atol=1e-12)
    # 15 diagonal Z products, plus X/Y expectations on each of the four qubits.
    basis=torch.arange(2**n);observations=[]
    for mask in range(1,2**n):
        parity=torch.zeros(2**n,dtype=torch.int64)
        for bit in range(n):
            if mask&(1<<bit):parity^=(basis>>bit)&1
        observations.append((probability*(1-2*parity)).sum(-1))
    X=torch.tensor([[0,1],[1,0]],dtype=torch.complex128)
    Y=torch.tensor([[0,-1j],[1j,0]],dtype=torch.complex128)
    for operator in (X,Y):
        for wire in range(n):observations.append((state.conj()*single(state,operator,wire,n)).sum(-1).real)
    return torch.stack(observations,-1)

def verify():
    state=torch.zeros(1,4,dtype=torch.complex128);state[:,0]=1
    H=torch.tensor([[1.,1.],[1.,-1.]],dtype=torch.complex128)/math.sqrt(2)
    bell=cnot(single(state,H,0,2),0,1,2)
    expected=torch.tensor([[1.,0.,0.,1.]],dtype=torch.complex128)/math.sqrt(2)
    torch.testing.assert_close(bell,expected,rtol=0,atol=1e-14)
    torch.testing.assert_close(cnot(cnot(bell,0,1,2),0,1,2),bell,rtol=0,atol=0)
    zero=torch.tensor([[1.,0.]],dtype=torch.complex128)
    flipped=single(zero,ry(torch.tensor(math.pi,dtype=torch.float64)),0,1)
    torch.testing.assert_close(flipped.abs().square(),torch.tensor([[0.,1.]],dtype=torch.float64),rtol=0,atol=1e-14)
    features=reservoir(torch.randn(7,8,generator=torch.Generator().manual_seed(3)),depth=3)
    assert features.shape==(7,23) and bool((features.abs()<=1+1e-12).all())
    return dict(bell_state=True,cnot_inverse=True,ry_pi_flip=True,state_norm=True,observable_bounds=True,qubits=4,observables=23)

if __name__=='__main__':print(verify())
