"""Adaptive full-network updates with explicit rehearsal and reversible trials."""
import torch
from tsi_protected_update import ProtectedNeuralUpdate
from tsi_logic_gradient_constraints import project_direction


class ProtectedAdamUpdate(ProtectedNeuralUpdate):
    def __init__(self, parameters, rate=1e-4, rehearsal_weight=.2, max_backtracks=8):
        super().__init__(parameters, rate, rehearsal_weight, max_backtracks)
        self.first = None
        self.second = None
        self.steps = 0
        self.free_direction_mask = None
        self.free_direction_rate = 1.
        self.current_gradient_fallback = False
        self.current_gradient_radius = .01
        self.rehearsal_max_ratio = None
        self.adaptive_backtracking = False
        self.line_search_rate = rate
        self.constraint_gradients = None

    def state_dict(self):
        return dict(method='protected_adam_v1', first=self.first, second=self.second, steps=self.steps,
                    line_search_rate=self.line_search_rate)

    def load_state_dict(self, state):
        if state['method'] != 'protected_adam_v1':
            raise ValueError('Unexpected optimizer state')
        count = sum(p.numel() for p in self.params)
        for name in ('first', 'second'):
            value = state[name]
            if value is not None and (value.numel() != count or not torch.isfinite(value).all()):
                raise ValueError('Invalid optimizer moments')
        self.first, self.second, self.steps = state['first'], state['second'], state['steps']
        saved_rate = float(state.get('line_search_rate', self.rate))
        if not 0 < saved_rate < float('inf'):
            raise ValueError('Invalid saved line-search rate')
        self.line_search_rate = min(self.rate,saved_rate)

    def step(self, new_loss, old_loss, old_predictions_preserved):
        before = torch.cat([p.detach().reshape(-1) for p in self.params]).clone()
        go = self._gradient(old_loss())
        loss = new_loss()
        initial = float(loss.detach())
        gn = self._gradient(loss)
        replay_scale = self.rehearsal_weight
        if self.rehearsal_max_ratio is not None:
            if not 0 <= self.rehearsal_max_ratio <= 1:
                raise ValueError('Invalid rehearsal gradient limit')
            replay_scale = min(replay_scale, self.rehearsal_max_ratio *
                               float(gn.norm()) / max(float(go.norm()), 1e-16))
        gradient = gn + replay_scale * go
        if not torch.isfinite(gradient).all():
            raise ValueError('Nonfinite gradient rejected')
        first = .9 * (self.first if self.first is not None else torch.zeros_like(gradient)) + .1 * gradient
        second = .999 * (self.second if self.second is not None else torch.zeros_like(gradient)) + .001 * gradient.square()
        step = self.steps + 1
        direction = (first / (1 - .9 ** step)) / ((second / (1 - .999 ** step)).sqrt() + 1e-8)
        # Projection must follow preconditioning, which changes the direction.
        dot = float(direction @ go)
        norm = float(go @ go)
        projected = dot < 0 and norm > 1e-16
        if projected:
            direction = direction - (dot / norm) * go
        constraint_matrix=None;constraint_info=None
        if self.constraint_gradients is not None:
            constraint_matrix,details=self.constraint_gradients()
            direction,projection=project_direction(direction,constraint_matrix)
            constraint_info={**details,**projection}
        if not torch.isfinite(direction).all():
            raise ValueError('Nonfinite adaptive direction rejected')
        new_descent_dot = float(direction @ gn)
        trials = []
        rate = self.line_search_rate if self.adaptive_backtracking else self.rate
        shared_attempts=self.max_backtracks if new_descent_dot>0 else 0
        for attempt in range(shared_attempts):
            self._assign(before - rate * direction)
            with torch.no_grad():
                after = float(new_loss())
                preserved = bool(old_predictions_preserved())
            trials.append(dict(rate=rate, new_loss=after, preserved=preserved))
            if preserved and after <= initial + 1e-6:
                self.first, self.second, self.steps = first.detach(), second.detach(), step
                if self.adaptive_backtracking:
                    self.line_search_rate = min(self.rate, rate*1.25)
                return dict(accepted=True, projected=projected, gradient_dot=dot,
                    learning_rate=rate, backtracks=attempt, new_loss_before=initial,
                    new_loss_after=after, optimizer='protected_adam_v1',
                    new_descent_dot=new_descent_dot, trials=trials,
                    direction_mode='adaptive_projected',rehearsal_scale=replay_scale,
                    constraint_projection=constraint_info)
            rate *= .5
        # Momentum can temporarily point away from the current objective after
        # a curriculum change. Try the current full-network gradient before
        # restricting learning to an unused input subspace. The same measured
        # loss and exact prerequisite checks still decide acceptance.
        if self.current_gradient_fallback:
            fresh = gn.clone()
            conflict = float(fresh @ go)
            if conflict < 0 and norm > 1e-16:
                fresh = fresh - (conflict / norm) * go
            if constraint_matrix is not None:fresh,_=project_direction(fresh,constraint_matrix)
            fresh_norm = fresh.norm()
            if float(fresh_norm) > 1e-12:
                fresh = fresh / fresh_norm
                rate = self.current_gradient_radius
                for attempt in range(self.max_backtracks):
                    self._assign(before-rate*fresh)
                    with torch.no_grad():
                        after = float(new_loss())
                        preserved = bool(old_predictions_preserved())
                    trials.append(dict(rate=rate,new_loss=after,preserved=preserved,
                                       direction_mode='current_full_gradient'))
                    if preserved and after <= initial + 1e-6:
                        self.first,self.second,self.steps=first.detach(),second.detach(),step
                        return dict(accepted=True,projected=projected,gradient_dot=dot,
                            learning_rate=rate,backtracks=attempt,new_loss_before=initial,
                            new_loss_after=after,optimizer='protected_adam_v1',
                            new_descent_dot=float(fresh@gn),trials=trials,
                            direction_mode='current_full_gradient',constraint_projection=constraint_info)
                    rate *= .5
        # A caller may identify an input-parameter subspace unused by all old
        # examples (e.g. new source positions beyond their maximum length).
        # If shared updates fail, learn in that subspace, still verifying old
        # greedy outputs and actual new-loss descent before committing.
        if self.free_direction_mask is not None:
            mask = self.free_direction_mask.to(device=gn.device, dtype=torch.bool)
            if mask.shape != gn.shape:
                self._assign(before)
                raise ValueError('Invalid free-input parameter mask')
            free = gn * mask
            free_norm = free.norm()
            if float(free_norm) > 1e-12:
                free = free / free_norm
                rate = self.free_direction_rate
                for attempt in range(self.max_backtracks):
                    self._assign(before-rate*free)
                    with torch.no_grad():
                        after = float(new_loss())
                        preserved = bool(old_predictions_preserved())
                    trials.append(dict(rate=rate,new_loss=after,preserved=preserved,
                                       direction_mode='unseen_input_parameters'))
                    if preserved and after <= initial + 1e-6:
                        self.first,self.second,self.steps=first.detach(),second.detach(),step
                        return dict(accepted=True,projected=projected,gradient_dot=dot,
                            learning_rate=rate,backtracks=attempt,new_loss_before=initial,
                            new_loss_after=after,optimizer='protected_adam_v1',
                            new_descent_dot=float(free@gn),trials=trials,
                            direction_mode='unseen_input_parameters',constraint_projection=constraint_info)
                    rate *= .5
        self._assign(before)
        return dict(accepted=False, projected=projected, gradient_dot=dot,
            learning_rate=0., backtracks=self.max_backtracks, new_loss_before=initial,
            new_loss_after=initial, optimizer='protected_adam_v1',
            new_descent_dot=new_descent_dot, trials=trials,constraint_projection=constraint_info)
