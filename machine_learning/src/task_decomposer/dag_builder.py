"""DAG construction for split candidate instructions."""

from __future__ import annotations

from typing import List, Sequence


def build_dag(instructions: Sequence[str], parallel: bool) -> List[dict[str, object]]:
    """Build sequential or parallel task relations.

    Sequential tasks form a chain so every downstream task can use the previous
    result. Parallel tasks have no dependencies and all read original_prompt.
    """

    count = len(instructions)
    tasks: List[dict[str, object]] = []
    for index, instruction in enumerate(instructions, start=1):
        task_id = f"T{index}"
        if parallel:
            dependencies: List[str] = []
            input_refs: List[str] = ["original_prompt"]
        else:
            dependencies = [] if index == 1 else [f"T{index - 1}"]
            input_refs = ["original_prompt"]
            if index > 1:
                input_refs.append(f"T{index - 1}.output")

        tasks.append(
            {
                "subtask_id": task_id,
                "instruction": instruction,
                "depends_on": dependencies,
                "input_refs": input_refs,
            }
        )
    return tasks
