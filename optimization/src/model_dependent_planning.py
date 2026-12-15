"""Exact, bounded-memory planning over model-specific token forecasts.

Only output references transfer tokens. Control dependencies determine order.
All monetary comparisons use Decimal. Search bounds use the minimum/maximum
of EVERY configured rate tier, so crossing a tier cannot invalidate pruning.
Worst-case runtime is exponential; live search state is linear in DAG depth.
"""
from collections import OrderedDict
from copy import deepcopy
from decimal import Decimal
from math import isfinite, prod
from time import perf_counter

from optimization.src.contracts import ContractError
from model_evaluation.src.model_catalog.planning_catalog import assess_planning_candidate


def validate_prediction_matrix(plan, predictions, models):
    if predictions.get('request_id') != plan['request_id']:
        raise ContractError('Prediction request identity mismatch','PREDICTION_IDENTITY_MISMATCH')
    mids=[m['model_id'] for m in models]
    if len(set(mids)) != len(mids):
        raise ContractError('Duplicate registry model IDs','PLANNING_CATALOG_INVALID')
    tids=[t['subtask_id'] for t in [plan['direct_task'],*plan.get('subtasks',[])]]
    if len(set(tids)) != len(tids):
        raise ContractError('Duplicate task identity','INVALID_DAG')
    expected={(sid,mid) for sid in tids for mid in mids};rows={}
    for row in predictions.get('predictions',[]):
        key=(row.get('subtask_id'),row.get('model_id'))
        if key not in expected:
            raise ContractError('Unknown prediction task/model identity','PREDICTION_IDENTITY_MISMATCH')
        a,b=row.get('input_tokens_est'),row.get('output_tokens_est')
        if key in rows or type(a) is not int or a<0 or type(b) is not int or b<0:
            raise ContractError('Duplicate or invalid prediction row','PREDICTION_INVALID')
        rows[key]=(a,b)
    if set(rows)!=expected:
        raise ContractError('Incomplete per-task/per-model predictions','PREDICTION_COVERAGE_MISSING')
    return rows


def _finite_nonnegative(value):
    return type(value) in (int,float) and isfinite(value) and value>=0


def _has_price(model):
    if not all(_finite_nonnegative(model.get(k)) for k in ('input_usd_per_1m','output_usd_per_1m')):
        return False
    return all(isinstance(t,dict) and all(_finite_nonnegative(t.get(k)) for k in ('input','output'))
               for t in model.get('price_tiers') or ())


def assess(task,model,inputs,outputs,cap):
    adapted=model
    empirical=(model.get('context_window_tokens') is None
               and type(model.get('observed_context_tokens')) is int
               and model.get('context_capacity_basis')=='observed_train_input_plus_output_lower_bound')
    if empirical:
        adapted=dict(model,context_window_tokens=model['observed_context_tokens'])
    out=assess_planning_candidate(task,adapted,inputs,outputs,cap)
    if not _has_price(model):
        out.update(status='excluded',reason='PRICE_UNAVAILABLE')
    elif model.get('input_modalities') is None:
        out.update(status='excluded',reason='CAPABILITY_UNKNOWN')
    elif 'agents' in task.get('dimensions',[]) and model.get('supports_tools') is None:
        out.update(status='excluded',reason='TOOLS_CAPABILITY_UNKNOWN')
    scores=model.get('historical_quality_by_dimension') or {}
    dims=list(dict.fromkeys(task.get('dimensions') or []))
    known={d:scores[d] for d in dims if _finite_nonnegative(scores.get(d))}
    complete=bool(dims) and len(known)==len(dims)
    out.update(historical_observation_scores=known,
               historical_observation_complete=complete,
               historical_observation_mean=sum(known.values())/len(dims) if complete else None,
               historical_observation_protocol=model.get('historical_quality_protocol'),
               context_capacity_verified=not empirical and model.get('context_window_tokens') is not None,
               context_capacity_basis=model.get('context_capacity_basis'),
               observed_context_tokens=model.get('observed_context_tokens'))
    profile=model.get('planning_score_profile') or {}
    proxy=profile.get('scores') or {}
    protocol=profile.get('protocol')
    recognized=isinstance(protocol,str) and protocol.startswith('course-planning-proxy-v1:') and profile.get('is_heuristic') is True
    values={d:proxy[d] for d in dims if _finite_nonnegative(proxy.get(d)) and proxy[d]<=1} if recognized else {}
    completed=bool(dims) and len(values)==len(dims)
    out.update(planning_scores=values,planning_score_complete=completed,
               planning_score_mean=sum(values.values())/len(dims) if completed else None,
               planning_score_protocol=protocol if recognized else None,
               planning_score_estimated_dimensions=[d for d in dims if d in profile.get('estimated_dimensions',[])],
               planning_score_methods={d:deepcopy(profile.get('methods',{}).get(d,{})) for d in values},
               planning_score_is_heuristic=recognized,
               planning_score_unsupported_dimensions=[d for d in dims if d in profile.get('unsupported_dimensions',[])])
    if recognized and out['planning_score_unsupported_dimensions'] and out['status']!='excluded':
        out.update(status='excluded',reason='CAPABILITY_UNSUPPORTED')
    if empirical and out['status']!='excluded':
        out.update(status='provisional',reason='EMPIRICAL_CONTEXT_BOUND_ONLY')
    return out


def quality_pair(assessment):
    if assessment.get('quality_score') is not None:
        return ('verified_yjr_historical_lower80',Decimal(str(assessment['quality_score'])))
    if assessment.get('planning_score_complete') and assessment.get('planning_score_protocol'):
        return ('planning:'+assessment['planning_score_protocol'],Decimal(str(assessment['planning_score_mean'])))
    if (assessment.get('historical_observation_complete')
            and assessment.get('historical_observation_protocol')):
        return ('historical:'+assessment['historical_observation_protocol'],
                Decimal(str(assessment['historical_observation_mean'])))
    if (assessment.get('independent_benchmark_complete')
            and assessment.get('independent_benchmark_protocol')):
        return ('independent:'+assessment['independent_benchmark_protocol'],
                Decimal(str(assessment['independent_benchmark_mean'])))
    return (None,None)


def audit_row(task,model,choice=None,assessment=None,base=None):
    a=assessment if assessment is not None else choice['assessment']
    row=deepcopy(a)
    row.update(model_id=model['model_id'],planning_status=a['status'],reason_code=a['reason'],
               known_comparable_historical_scores=a['known_quality_scores'],
               missing_quality_dimensions=a['missing_dimensions'],all_task_dimensions=list(task.get('dimensions',[])),
               estimated_cost_usd=float(choice['cost']) if choice else None,
               input_tokens_est=choice['input'] if choice else base[0],
               output_tokens_est=choice['output'] if choice else base[1],
               token_basis='llc_per_model_output_train_ratio_input_estimated',
               context_window_tokens=model.get('context_window_tokens'),
               observed_context_tokens=model.get('observed_context_tokens'),
               context_capacity_basis=model.get('context_capacity_basis'),
               historical_price_evidence=deepcopy(model.get('historical_price_evidence')),
               historical_quality_observations=deepcopy(model.get('historical_quality_observations') or []),
               price_date=model.get('price_date'),price_tier_applied=bool(model.get('price_tiers')),
               input_usd_per_1m=model.get('input_usd_per_1m'),
               output_usd_per_1m=model.get('output_usd_per_1m'),
               prediction_available=True,provider_execution_available=False)
    if choice:
        from optimization.src.planning_allocator import _rates
        row['input_usd_per_1m'],row['output_usd_per_1m']=_rates(model,prompt_tokens=choice['input'])
    return row


class ExactAssignments:
    """Arbitrary source-derived task count; never stores the Cartesian product."""
    def __init__(self,tasks,models,matrix,cap,budget):
        self.tasks,self.models,self.matrix,self.cap,self.budget=tasks,models,matrix,cap,budget
        self.by_id={m['model_id']:m for m in models};self.cache=OrderedDict();self.bound_cache=OrderedDict()
        self.static_assessments={}
        self.rate_bounds={m['model_id']:[(Decimal(str(a)),Decimal(str(b))) for a,b in
            [(m['input_usd_per_1m'],m['output_usd_per_1m'])]+[(t['input'],t['output']) for t in m.get('price_tiers') or ()]]
            for m in models if _has_price(m)}
        self.references=[];self.options=[];self.audits={};self.rejections=[]
        self.diag=dict(exact=True,algorithm='decimal_branch_bound_quality_threshold_v1',
                       visited_search_nodes=0,evaluated_complete_assignments=0,
                       pruned_branches=0,peak_live_assignments=len(tasks)+8,
                       prediction_rows=len(matrix),choice_cache_limit=256)
        self.started=perf_counter();seen=set()
        for index,task in enumerate(tasks):
            sid=task['subtask_id']
            refs=sorted({r[:-7] for r in task.get('input_refs',[]) if isinstance(r,str) and r.endswith('.output')})
            if not set(refs)<=seen or not set(refs)<=set(task.get('depends_on',[])):
                raise ContractError('Output reference is not an earlier dependency','INVALID_DAG')
            self.references.append(refs);seen.add(sid);opts=[];audit=[]
            for m in models:
                base=matrix[(sid,m['model_id'])];a=assess(task,m,*base,cap)
                self.static_assessments[(index,m['model_id'])]=a
                # Context at zero transfer is a valid necessary condition.
                choice=self.choice(index,m['model_id'],0) if a['status']!='excluded' else None
                audit.append(audit_row(task,m,choice,a,base))
                if choice:opts.append(m['model_id'])
                else:self.rejections.append(dict(subtask_id=sid,model_id=m['model_id'],reason_code=a['reason']))
            self.options.append(sorted(opts));self.audits[sid]=audit
        self.diag['possible_assignments']=prod(len(o) for o in self.options)
        self.quality={}
        for i,options in enumerate(self.options):
            for mid in options:self.quality[(i,mid)]=quality_pair(self.choice(i,mid,0)['assessment'])
        scales={p[0] for p in self.quality.values()}
        self.common_scale=len(scales)==1 and None not in scales
        self.diag['complete_common_quality_scale']=self.common_scale
        self._selected=None

    def choice(self,index,mid,transfer):
        from optimization.src.planning_allocator import _usd
        key=(index,mid,transfer)
        if key in self.cache:
            self.cache.move_to_end(key);return self.cache[key]
        task=self.tasks[index];model=self.by_id[mid];base,out=self.matrix[(task['subtask_id'],mid)]
        inp=base+transfer;a=self.static_assessments[(index,mid)]
        window=model.get('context_window_tokens')
        if (window is None and model.get('context_capacity_basis')=='observed_train_input_plus_output_lower_bound'):
            window=model.get('observed_context_tokens')
        reservation=out if self.cap is None else max(out,self.cap)
        # All other eligibility and evidence fields are invariant to transfer.
        excluded=a['status']=='excluded' or (type(window) is int and inp+reservation>window)
        result=None if excluded else dict(model=model,assessment=a,cost=_usd(inp,out,model),
                   input=inp,output=out,transfer=transfer,token_basis='llc_per_model_output_train_ratio_input_estimated')
        self.cache[key]=result
        if len(self.cache)>256:self.cache.popitem(last=False)
        return result

    def evaluate(self,ids):
        if len(ids)!=len(self.tasks):return None
        choices=[];outputs={};cost=Decimal(0)
        for i,(task,mid) in enumerate(zip(self.tasks,ids)):
            if mid not in self.options[i]:return None
            choice=self.choice(i,mid,sum(outputs[p] for p in self.references[i]))
            if choice is None:return None
            choices.append(choice);outputs[task['subtask_id']]=choice['output'];cost+=choice['cost']
        return (cost,tuple(choices)) if cost<=self.budget else None

    def _prepare_bounds(self):
        """Reuse exact affine rate envelopes until the allowed models change.

        Every transfer is nonnegative. A line dominated in both its slope and
        intercept cannot improve the corresponding minimum/maximum at any
        transfer. Removing it preserves the previous all-model/tier bound.
        """
        self.bound_cache.clear()
        self.output_ranges={};self.cost_envelopes=[];self.transfer_envelopes=[]
        self.transfer_bound_cache=OrderedDict()
        input_rates=[(min(a for mid in opts for a,b in self.rate_bounds[mid]),
                      max(a for mid in opts for a,b in self.rate_bounds[mid])) for opts in self.options]
        def envelope(lines):
            lower=[];upper=[]
            for a,b in lines:
                if not any(c<=a and d<=b and (c,d)!=(a,b) for c,d in lines):lower.append((a,b))
                if not any(c>=a and d>=b and (c,d)!=(a,b) for c,d in lines):upper.append((a,b))
            return tuple(lower),tuple(upper)
        for i,task in enumerate(self.tasks):
            sid=task['subtask_id'];lines=set();values=[];weighted_low=set();weighted_high=set()
            consumers=[j for j,refs in enumerate(self.references) if sid in refs]
            outgoing_low=sum((input_rates[j][0] for j in consumers),Decimal(0))
            outgoing_high=sum((input_rates[j][1] for j in consumers),Decimal(0))
            for mid in self.options[i]:
                inp,out=self.matrix[(sid,mid)];values.append(out)
                for a,b in self.rate_bounds[mid]:
                    intercept=Decimal(inp)*a+Decimal(out)*b
                    lines.add((a,intercept))
                    weighted_low.add((a,intercept+Decimal(out)*outgoing_low))
                    weighted_high.add((a,intercept+Decimal(out)*outgoing_high))
            self.output_ranges[sid]=(min(values),max(values))
            self.cost_envelopes.append(envelope(lines))
            self.transfer_envelopes.append((envelope(weighted_low)[0],envelope(weighted_high)[1]))

    def _transfer_bounds(self,index,outputs,cost):
        """Charge every unresolved output edge at its parent, exactly once.

        Child input rates may vary, so their extrema relax (never constrain)
        that charge. Parent cost/output coupling is retained. Assigned edges
        are instead charged at the child using the known transferred total.
        """
        residual=tuple(sum(outputs[p] for p in self.references[i] if p in outputs)
                       for i in range(index,len(self.tasks)))
        key=(index,residual)
        if key in self.transfer_bound_cache:
            self.transfer_bound_cache.move_to_end(key);low,high=self.transfer_bound_cache[key]
            return cost+low,min(cost+high,self.budget)
        low=high=Decimal(0)
        for i,known_transfer in enumerate(residual,index):
            lower,upper=self.transfer_envelopes[i];transfer=Decimal(known_transfer)
            low+=min(transfer*a+b for a,b in lower)/1000000
            high+=max(transfer*a+b for a,b in upper)/1000000
        self.transfer_bound_cache[key]=(low,high)
        if len(self.transfer_bound_cache)>256:self.transfer_bound_cache.popitem(last=False)
        return cost+low,min(cost+high,self.budget)

    def _bounds(self,index,outputs,cost):
        key=(index,tuple(outputs.items()))
        if key in self.bound_cache:
            self.bound_cache.move_to_end(key);a,b=self.bound_cache[key]
            return cost+a,min(cost+b,self.budget)
        low=high=cost
        for i in range(index,len(self.tasks)):
            tmin=Decimal(sum(outputs[p] if p in outputs else self.output_ranges[p][0] for p in self.references[i]))
            tmax=Decimal(sum(outputs[p] if p in outputs else self.output_ranges[p][1] for p in self.references[i]))
            lower,upper=self.cost_envelopes[i]
            low+=min(tmin*a+b for a,b in lower)/1000000
            high+=max(tmax*a+b for a,b in upper)/1000000
        self.bound_cache[key]=(low-cost,high-cost)
        if len(self.bound_cache)>256:self.bound_cache.popitem(last=False)
        return low,min(high,self.budget)

    def _search(self,mode,extrema=None):
        if not all(self.options):return None
        self._prepare_bounds()
        best=None;best_key=None;choices=[];ids=[];outputs={}
        qlo=[min(self.quality[(i,m)][1] for m in opts) for i,opts in enumerate(self.options)] if self.common_scale else []
        qhi=[max(self.quality[(i,m)][1] for m in opts) for i,opts in enumerate(self.options)] if self.common_scale else []
        def regrets(c,q):
            cmin,cmax,qmin,qmax=extrema
            cr=(c-cmin)/(cmax-cmin) if cmax!=cmin else Decimal(0)
            qr=(qmax-q)/(qmax-qmin) if qmax!=qmin else Decimal(0)
            return max(cr,qr),cr+qr
        def visit(i,cost,q):
            nonlocal best,best_key
            self.diag['visited_search_nodes']+=1
            low,high=self._bounds(i,outputs,cost)
            transfer_low,transfer_high=self._transfer_bounds(i,outputs,cost)
            low=max(low,transfer_low);high=min(high,transfer_high)
            if low>self.budget:self.diag['pruned_branches']+=1;return
            optimistic_ids=tuple(ids)+tuple(min(o) for o in self.options[i:])
            upper_q=min(([q] if q is not None else [])+qhi[i:]) if self.common_scale else None
            lower_q=min(([q] if q is not None else [])+qlo[i:]) if self.common_scale else None
            bound=None
            if mode=='cost':bound=(low,optimistic_ids)
            elif mode=='max_cost':bound=(-high,)
            elif mode=='min_q':bound=(lower_q,)
            elif mode=='quality':bound=(-upper_q,low,optimistic_ids)
            elif mode=='balanced':bound=(*regrets(low,upper_q),low,optimistic_ids)
            if best_key is not None and bound>=best_key:
                self.diag['pruned_branches']+=1;return
            if i==len(self.tasks):
                self.diag['evaluated_complete_assignments']+=1
                best_key=bound;best=(cost,tuple(choices));return
            transfer=sum(outputs[p] for p in self.references[i]);available=[]
            for mid in self.options[i]:
                choice=self.choice(i,mid,transfer)
                if choice is not None:available.append(choice)
            if mode=='max_cost':available.sort(key=lambda c:(-c['cost'],c['model']['model_id']))
            elif mode in ('quality','min_q'):
                sign=-1 if mode=='quality' else 1
                available.sort(key=lambda c:(sign*self.quality[(i,c['model']['model_id'])][1],c['cost'],c['model']['model_id']))
            else:available.sort(key=lambda c:(c['cost'],c['model']['model_id']))
            for choice in available:
                mid=choice['model']['model_id'];sid=self.tasks[i]['subtask_id']
                nextq=self.quality[(i,mid)][1] if self.common_scale else None
                if q is not None:nextq=min(q,nextq)
                choices.append(choice);ids.append(mid);outputs[sid]=choice['output']
                visit(i+1,cost+choice['cost'],nextq)
                choices.pop();ids.pop();outputs.pop(sid)
        visit(0,Decimal(0),None)
        return best

    def select(self,priority):
        if self._selected is None:
            cheapest=self._search('cost')
            self._selected={p:cheapest for p in ('cost_first','balanced','quality_first')}
            if cheapest and not self.common_scale:
                # Common-scale eligibility concerns feasible COMPLETE routes,
                # not expensive or context-infeasible candidates in the audit.
                scales={quality_pair(c['assessment'])[0] for c in cheapest[1]}
                if len(scales)==1 and None not in scales:
                    protocol=next(iter(scales));original=self.options;other_feasible=False
                    for i,options in enumerate(original):
                        for mid in options:
                            if self.quality[(i,mid)][0]==protocol:continue
                            self.options=[list(o) for o in original];self.options[i]=[mid]
                            self.bound_cache.clear()
                            if self._search('cost') is not None:
                                other_feasible=True;break
                        if other_feasible:break
                    self.options=original;self.bound_cache.clear()
                    if not other_feasible:
                        self.options=[[m for m in opts if self.quality[(i,m)][0]==protocol] for i,opts in enumerate(original)]
                        self.common_scale=True
                        self.diag['complete_common_quality_scale']=True
                        self.diag['scale_guard_basis']='all_budget_context_feasible_complete_routes'
            if cheapest and self.common_scale:
                quality=self._search('quality');most_expensive=self._search('max_cost');lowest_quality=self._search('min_q')
                def q(result):return min(quality_pair(c['assessment'])[1] for c in result[1])
                extrema=(cheapest[0],most_expensive[0],q(lowest_quality),q(quality))
                self._selected['quality_first']=quality
                # Any nondominated bottleneck score equals a task/model score.
                # At each such threshold the cheapest feasible assignment is
                # sufficient: another assignment with the same bottleneck and
                # greater cost cannot improve either minimax regret component.
                # This exact frontier avoids visiting every Cartesian tuple.
                original=self.options;best_knee=None;best_key=None
                thresholds=sorted({self.quality[(i,m)][1] for i,opts in enumerate(self.options) for m in opts
                                   if extrema[2]<=self.quality[(i,m)][1]<=extrema[3]})
                for threshold in thresholds:
                    self.options=[[m for m in opts if self.quality[(i,m)][1]>=threshold] for i,opts in enumerate(original)]
                    self.bound_cache.clear();candidate=self._search('cost')
                    if candidate is None:continue
                    c=candidate[0];quality_value=q(candidate);cmin,cmax,qmin,qmax=extrema
                    cr=(c-cmin)/(cmax-cmin) if cmax!=cmin else Decimal(0)
                    qr=(qmax-quality_value)/(qmax-qmin) if qmax!=qmin else Decimal(0)
                    key=(max(cr,qr),cr+qr,c,tuple(x['model']['model_id'] for x in candidate[1]))
                    if best_key is None or key<best_key:best_knee,best_key=candidate,key
                self.options=original;self.bound_cache.clear()
                self._selected['balanced']=best_knee
                self.diag['quality_thresholds_evaluated']=len(thresholds)
                self.diag['balanced_extrema']={k:float(v) for k,v in zip(('minimum_cost','maximum_cost','minimum_quality','maximum_quality'),extrema)}
            elif cheapest:
                # Prefer complete evidence where a full route exists, but never
                # numerically compare different protocols. Optimize each common
                # protocol independently, then prefer evidence tier and cost.
                shared=set.intersection(*[{self.quality[(i,m)][0] for m in opts if self.quality[(i,m)][0] is not None}
                                          for i,opts in enumerate(self.options)])
                original=self.options;representatives=[]
                for protocol in sorted(shared):
                    self.options=[[m for m in opts if self.quality[(i,m)][0]==protocol] for i,opts in enumerate(original)]
                    self.common_scale=True;self.bound_cache.clear()
                    result=self._search('quality')
                    if result:representatives.append((0 if protocol=='verified_yjr_historical_lower80' else 1,result))
                self.diag['peak_live_assignments']=max(self.diag['peak_live_assignments'],len(representatives)+8)
                self.options=original;self.common_scale=False;self.bound_cache.clear()
                if representatives:
                    self._selected['quality_first']=min(representatives,key=lambda r:(r[0],r[1][0],tuple(c['model']['model_id'] for c in r[1][1])))[1]
            self.diag['elapsed_ms']=round((perf_counter()-self.started)*1000,3)
        return self._selected[priority]

    def alternatives(self,selected,priority):
        from optimization.src.planning_allocator import _rating_details,_rating_details_public
        cost,choices=selected;ids=[c['model']['model_id'] for c in choices];result={}
        for i,task in enumerate(self.tasks):
            options=[]
            for mid in self.options[i]:
                replacement=list(ids);replacement[i]=mid;whole=self.evaluate(replacement)
                if whole is None:continue
                total,group=whole;row=audit_row(task,self.by_id[mid],group[i])
                row.update(estimated_route_cost_usd=float(total),route_budget_verified=True,
                           alternative_recomputes_descendants=True,
                           route_ranking_evidence=_rating_details_public(_rating_details(group,total)))
                options.append((total,tuple(replacement),group,row))
            self.diag['peak_live_assignments']=max(self.diag['peak_live_assignments'],len(options)+8)
            same={quality_pair(c['assessment'])[0] for _,_,group,_ in options for c in group}
            complete=len(same)==1 and None not in same
            def q(item):return min(quality_pair(c['assessment'])[1] for c in item[2])
            if complete and priority=='quality_first':options.sort(key=lambda o:(-q(o),o[0],o[1]))
            elif complete and priority=='balanced':
                qs=[q(o) for o in options];cs=[o[0] for o in options]
                qmin,qmax=min(qs),max(qs);cmin,cmax=min(cs),max(cs)
                def key(o):
                    qr=(qmax-q(o))/(qmax-qmin) if qmax!=qmin else Decimal(0)
                    cr=(o[0]-cmin)/(cmax-cmin) if cmax!=cmin else Decimal(0)
                    return max(qr,cr),qr+cr,o[0],o[1]
                options.sort(key=key)
            else:options.sort(key=lambda o:(o[0],o[1]))
            ordered=[o for o in options if o[3]['model_id']==ids[i]]+[o for o in options if o[3]['model_id']!=ids[i]]
            rows=[]
            for rank,option in enumerate(ordered[:3],1):
                row=option[3];row.update(rank=rank,is_selected=row['model_id']==ids[i],rank_preference=priority,
                    top_three_method='selected_first_full_route_recomputed_budget_feasible')
                rows.append(row)
            result[task['subtask_id']]=rows
        return result
