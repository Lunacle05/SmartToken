"""Read-only accounting check against the catalog snapshot used for a run."""
from decimal import Decimal
from syh.src.contracts import require, tokens, number
from syh.src.optimizer.costs import usd


def reconcile(result, models):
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
