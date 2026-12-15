"""Exact source references without asking a generator to copy the entire goal.

Coverage proves that every source unit is assigned, not that the resulting work
semantically satisfies it. The unchanged original prompt remains a task input.
"""
import re


class PlanValidationError(ValueError):
    def __init__(self, code, message, **details):
        super().__init__(message)
        self.issues = [dict(code=code, message=message, **details)]


def source_requirements(goal):
    """Stable IDs for nonempty lines; omit fences and exact duplicate lines only."""
    rows, seen = [], set()
    for line in goal.splitlines():
        text = line.strip()
        if not text or re.fullmatch(r'(?:\x60{3,}|~{3,})[\w+-]*', text):
            continue
        identity = text
        if identity not in seen:
            rows.append(dict(id=f'R{len(rows)+1}', text=text))
            seen.add(identity)
    return rows


_SOURCE_FILE = re.compile(r'\b[A-Za-z_][\w./-]*\.(?:py|js|ts|tsx|jsx|java|go|rs|cpp|cc|c|cs)\b')


def validate_component_ownership(tasks, goal):
    """Review declared construction responsibilities without forcing a task count.

    Applies only when users explicitly name several source files. It does not
    certify semantic quality. Its exceptions are advisory, not hard validation.
    """
    source=source_requirements(goal)
    intent=source[0]['text'] if source else ''
    if not re.search(r'构建|搭建|开发|实现|创建|交付|需要|想要|\b(?:build|create|implement|develop|need)\b',intent,re.I):
        return
    def names(text):
        return {name.replace('\\','/').rsplit('/',1)[-1] for name in _SOURCE_FILE.findall(text)}
    files = names(goal)
    if len(files) < 3:
        return
    owners = []
    for task in tasks:
        artifacts = task.get('deliverables') or []
        if not isinstance(artifacts, list) or any(not isinstance(item, str) for item in artifacts):
            continue  # Basic schema validation reports malformed artifacts.
        named = names(' '.join(artifacts)) & files
        if named:
            owners.append((task['id'], named))
    if len(owners) == 1 and len(owners[0][1]) >= 3:
        raise PlanValidationError(
            'MONOLITHIC_IMPLEMENTATION',
            'Distribute implementation across coherent components; a single task owns all application code. '
            'Directory, dependency listing and README are delivery constraints, not implementation components.',
            bulk_task_id=owners[0][0], source_files=sorted(owners[0][1]))
    if not re.search(r'项目|系统|应用|\b(?:project|system|application|app)\b',goal,re.I):
        return
    # Check the declared responsibility and dependency contract, not semantics.
    # Independent multi-file requests without an integrated-project goal skip it.
    contract_ids={task['id'] for task in tasks
                  if re.search(r'接口|契约|\b(?:interfaces?|contracts?)\b',task['instruction'],re.I)}
    if not contract_ids:
        raise PlanValidationError('MISSING_SHARED_CONTRACT',
            'For this integrated software project, merge directory/configuration work into a shared interface-contract stage. '
            'State exported functions/data structures and make implementing stages depend on that contract.',
            source_files=sorted(files))
    integrations=[task for task in tasks
                  if re.search(r'集成|联调|\bintegrat(?:e|ion|ing)\b',task['instruction'],re.I)]
    by_id={task['id']:task for task in tasks}
    def ancestors(task):
        seen=set()
        pending=list(task['depends_on'])
        while pending:
            parent=pending.pop()
            if parent in seen:
                continue
            seen.add(parent)
            pending.extend(by_id[parent]['depends_on'])
        return seen
    owner_ids={task_id for task_id,_ in owners}
    if not any(owner_ids <= ancestors(task)|{task['id']} for task in integrations):
        raise PlanValidationError('MISSING_INTEGRATION_DEPENDENCIES',
            'Add final integration/verification work that consumes all implementation modules (directly or transitively). '
            'It must check compatible interfaces, entry points, dependencies and final delivery; README alone is not integration.',
            implementation_task_ids=sorted(owner_ids))


def component_quality_issues(tasks, goal):
    """Advisory repair feedback; never discard an otherwise valid DAG for style."""
    try:
        validate_component_ownership(tasks,goal)
    except PlanValidationError as exc:
        return exc.issues
    return []


def validate_requirements(requirements, goal, task_ids):
    """Resolve known IDs and require full source/task coverage; support old quotes."""
    covered = set()
    if any('source_ids' in row for row in requirements if isinstance(row, dict)):
        source = {row['id']: row['text'] for row in source_requirements(goal)}
        assigned, resolved = set(), []
        for row in requirements:
            if not isinstance(row, dict):
                raise PlanValidationError('INVALID_REQUIREMENT', 'invalid requirement')
            refs, ids = row.get('covered_by'), row.get('source_ids')
            if (not isinstance(refs, list) or not refs
                    or any(not isinstance(ref, str) for ref in refs) or not set(refs) <= task_ids):
                raise PlanValidationError('INVALID_TASK_REFERENCE', 'unknown or empty requirement task references')
            if (not isinstance(ids, list) or not ids or any(not isinstance(ref, str) for ref in ids)
                    or len(ids) != len(set(ids)) or not set(ids) <= set(source)):
                raise PlanValidationError('INVALID_SOURCE_REFERENCE', 'unknown, duplicate or empty source IDs')
            covered.update(refs)
            assigned.update(ids)
            resolved.extend(dict(source_id=ref, source_quote=source[ref], covered_by=list(refs)) for ref in ids)
        missing = [dict(id=ref, text=text) for ref, text in source.items() if ref not in assigned]
        if missing:
            raise PlanValidationError('MISSING_REQUIREMENTS', 'Unassigned source requirements: ' +
                                      '; '.join(row['id'] + ': ' + row['text'] for row in missing),
                                      missing_requirements=missing)
        return resolved, covered, 'numbered_source_requirements'

    # Compatibility with old persisted test/research plans. New generations use IDs.
    positions = set()
    for row in requirements:
        if not isinstance(row, dict):
            raise PlanValidationError('INVALID_REQUIREMENT', 'invalid requirement')
        quote, refs = row.get('source_quote'), row.get('covered_by')
        if (not isinstance(quote, str) or not quote.strip() or quote not in goal
                or not isinstance(refs, list) or not refs
                or any(not isinstance(ref, str) for ref in refs) or not set(refs) <= task_ids):
            raise PlanValidationError('UNVERIFIABLE_REQUIREMENT', 'unverifiable requirement')
        covered.update(refs)
        start = 0
        while (at := goal.find(quote, start)) >= 0:
            positions.update(range(at, at+len(quote)))
            start = at+1
    uncovered = ''.join(c if i not in positions else ' ' for i, c in enumerate(goal))
    uncovered = re.sub(r'并且|然后|最后|帮我|给我|请你|一下|请|并|再|\b(?:please|and|then|a|an|the|me)\b',
                       '', uncovered, flags=re.I)
    if any(c.isalnum() for c in uncovered):
        raise PlanValidationError('MISSING_REQUIREMENTS', 'Uncovered source text: ' + uncovered.strip(),
                                  missing_source_text=uncovered.strip())
    return requirements, covered, 'legacy_exact_source_quotes'
