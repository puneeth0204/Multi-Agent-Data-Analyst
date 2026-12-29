"""A supervisor delegates planning, querying, verification and reporting."""
import re
import sqlite3
from contextlib import closing
from math import isclose, fsum
from statistics import mean
from common import read_csv, number, local_ai

TITLE = 'Multi-Agent Data Analyst'
PORT = 8766
OPS = ('sum', 'avg', 'min', 'max', 'count')


def clean_agent(text):
    headers, rows = read_csv(text)
    numeric = []
    profile = []
    for i, h in enumerate(headers):
        values = [r[i] for r in rows if r[i]]
        kind = 'text'
        if values and all(number(s) is not None for s in values):
            numeric.append(h)
            kind = 'number'
        profile.append([h, kind, len(rows)-len(values), len(set(values))])
    return headers, rows, numeric, profile


def canonical(s):
    return re.sub(r'[_\W]+', ' ', s.casefold()).strip()


def review_agent(question, op, metric, group):
    """Ask a second model role to check feasibility and semantic alignment."""
    verdict = local_ai(
        'You review a proposed analytics plan. Return JSON {"approved": true} only when '
        'one grouped aggregate exactly answers the question. Reject filters, time comparisons, '
        'joins, causal questions or an incorrect measure. Count means count rows. '
        'For all other cases return {"approved": false}.',
        dict(question=question, operation=op, measure=metric, grouping=group))
    return bool(verdict and verdict.get('approved') is True)


def plan_agent(question, headers, numeric, ai):
    if ai:
        try:
            plan = local_ai('Choose a grouped aggregation. Return JSON with op (sum, avg, min, max, count), '
                            'metric (exact numeric name or null for row count), group (exact name).',
                            dict(question=question, columns=headers, numeric=numeric))
            if plan and plan.get('op') in OPS and plan.get('group') in headers:
                op = plan['op']
                if op == 'count' or plan.get('metric') in numeric:
                    metric = None if op == 'count' else plan['metric']
                    if review_agent(question, op, metric, plan['group']):
                        return op, metric, plan['group'], 'Local LLM planner + reviewer'
        except (OSError, ValueError, KeyError, TypeError):
            pass
    mode = 'Rule planner' if not ai else 'Model unavailable or invalid · rule planner'
    parts = re.split(r'\b(?:by|per|for each)\b', canonical(question), maxsplit=1)
    if len(parts) != 2:
        raise ValueError('Try “total revenue by region” or “count by category”.')
    left, right = map(str.strip, parts)
    group = next((h for h in headers if canonical(h) == right), None)
    match = re.fullmatch(r'(?:show |what is the )?(total|sum|average|mean|avg|min|minimum|max|maximum|count)(?: of)?(?: (.+))?', left)
    if not match or not group:
        raise ValueError('Use total, average, min, max or count followed by “by” and an exact column name.')
    word, field = match.groups()
    op = dict(total='sum', average='avg', mean='avg', minimum='min', maximum='max').get(word, word)
    metric = next((h for h in numeric if canonical(h) == field), None)
    if op != 'count' and not metric:
        raise ValueError('Select a numeric column. Check for mixed data types.')
    if op == 'count' and field not in (None,'rows','records'):
        raise ValueError('Use “count by column” for row counts.')
    return op, None if op == 'count' else metric, group, mode


def sql_agent(pairs, op):
    # Only an approved function is interpolated. All data is bound as parameters.
    if op not in OPS:
        raise ValueError('Unsupported operation.')
    target = '*' if op == 'count' else 'measure'
    sql = f'SELECT segment, {op.upper()}({target}) AS result FROM facts GROUP BY segment ORDER BY result DESC, segment'
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute('CREATE TABLE facts(segment TEXT, measure REAL)')
        db.executemany('INSERT INTO facts VALUES (?, ?)', pairs)
        db.execute('PRAGMA query_only=ON')
        return sql, db.execute(sql).fetchall()


def validate_agent(pairs, op, results):
    groups = {}
    for label, value in pairs:
        groups.setdefault(label, []).append(value)
    func = dict(sum=fsum, avg=mean, count=len, min=min, max=max)[op]
    if set(groups) != {k for k, v in results} or len(groups) != len(results) or any(
            not isclose(func(groups[k]), v, rel_tol=1e-9, abs_tol=1e-8) for k, v in results):
        raise ValueError('Independent verification failed. Review the input and numeric precision.')


def report_agent(results, label):
    first, last = results[0], results[-1]
    return (f'Highest {label} · {first[0]} ({first[1]:,.2f}). '
            f'Lowest · {last[0]} ({last[1]:,.2f}). '
            f'Range · {first[1]-last[1]:,.2f}.')


def run(payload):
    headers, rows, numeric, profile = clean_agent(payload['csv'])
    op, metric, group, mode = plan_agent(payload['question'], headers, numeric, payload.get('ai'))
    j = headers.index(group)
    k = headers.index(metric) if metric else None
    pairs = [(r[j], number(r[k]) if metric else 1) for r in rows if r[j] and (not metric or r[k])]
    if not pairs:
        raise ValueError('No complete records for this query.')
    sql, result = sql_agent(pairs, op)
    validate_agent(pairs, op, result)
    label = op + ' ' + (metric or 'rows')
    return dict(metrics=[['Input rows', len(rows)], ['Used', len(pairs)], ['Excluded', len(rows)-len(pairs)],
                         ['Groups', len(result)]], mode=mode + ' · Python verification passed',
                summary=report_agent(result, label), heading=f'{label.title()} by {group} · top 10',
                alerts=[f'SQL mapping · segment = {group}, measure = {metric or "1"}', sql],
                chart=result[:10], columns=[group, label], rows=result, detail='Column profile',
                extra=['Column','Type','Blanks','Distinct nonblank'], more=profile)
