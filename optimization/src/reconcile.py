"""Read-only accounting check against the catalog snapshot used for a run."""
from decimal import Decimal
from optimization.src.contracts import ContractError, require, tokens, number, validate_models
from optimization.src.optimizer.costs import usd


def _reconcile(result, models):
    validate_models(models)
    catalog = {m['model_id']: m for m in models}
    unknown = False
    def equal(actual, expected, label):
        require(number(actual) and abs(Decimal(str(actual)) - expected) <= Decimal('1e-12'), f'{label} mismatch')
    def subtotal(rows):
        nonlocal unknown
        total, known = Decimal(0), True
        for row in rows:
            cost = row['actual_cost_usd']
            if cost is None:
                require(row['actual_input_tokens'] is None and row['actual_output_tokens'] is None,
                        'Unknown actual cost must not claim complete actual tokens')
                unknown, known = True, False
                continue
            require(row.get('usage_source', 'provider') == 'provider', 'Non-provider usage counted as actual')
            require(tokens(row['actual_input_tokens']) and tokens(row['actual_output_tokens']), 'Invalid actual tokens')
            require(row['model_id'] in catalog, 'Missing model in run catalog snapshot')
            amount = usd(row['actual_input_tokens'], row['actual_output_tokens'], catalog[row['model_id']])
            equal(cost, amount, 'Call cost')
            total += amount
        return total if known else None
    task = subtotal(result['execution_trace'])
    overhead_rows = result.get('overhead_trace', [])
    overhead = subtotal(overhead_rows)
    if overhead is None:
        require(result['actual_overhead_cost_usd'] is None, 'Unknown overhead must remain null')
    else:
        equal(result['actual_overhead_cost_usd'], overhead, 'Overhead subtotal')
    if unknown:
        require(result['actual_total_cost_usd'] is None, 'Unknown cost cannot be replaced with a total')
    else:
        equal(result['actual_total_cost_usd'], task + overhead, 'Workflow total')
    return dict(accounting_consistent=True, complete_actual_usage=not unknown,
                actual_total_cost_usd=result['actual_total_cost_usd'])


def reconcile_journal(result, events):
    """Cross-check persisted attempts, receipts and final result, without replay."""
    require(isinstance(events, list), 'Journal events must be a list')
    pending, attempts = {}, {}
    tasks, overhead, finals = [], [], []
    for index, event in enumerate(events):
        require(isinstance(event, dict) and event.get('request_id') == result['request_id'], 'Journal request identity mismatch')
        kind = event['kind']
        if kind == 'call_started':
            key = event['subtask_id'], event['model_id']
            require(key not in pending, 'Repeated call start without receipt')
            require(type(event['attempt']) is int and event['attempt'] == attempts.get(key, 0) + 1, 'Invalid attempt sequence')
            attempts[key] = event['attempt']
            pending[key] = event
        elif kind in ('execution', 'overhead'):
            key = event['subtask_id'], event['model_id']
            require(key in pending, 'Receipt has no corresponding call start')
            pending.pop(key)
            row = {k: v for k, v in event.items() if k not in ('schema_version', 'request_id', 'kind')}
            (tasks if kind == 'execution' else overhead).append(row)
        elif kind == 'result':
            require(index == len(events) - 1, 'Final result is not the last journal event')
            finals.append({k: v for k, v in event.items() if k != 'kind'})
    require(not pending, 'Call start is missing a receipt; billing needs manual inspection')
    require(tasks == result['execution_trace'] and overhead == result.get('overhead_trace', []), 'Journal receipts and RunResult differ')
    require(finals == [result], 'Stored final result and journal differ')
    return dict(journal_consistent=True, recorded_attempts=sum(attempts.values()))


def reconcile(result, models, *, events=None):
    try:
        report = _reconcile(result, models)
        if events is not None:
            snapshots = [e['models'] for e in events if e.get('kind') == 'catalog_snapshot']
            require(snapshots == [models], 'Missing, duplicate or mismatched catalog snapshot')
            report.update(reconcile_journal(result, events))
        return report
    except ContractError:
        raise
    except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError) as exc:
        raise ContractError(f'Invalid accounting data ({type(exc).__name__})') from exc
