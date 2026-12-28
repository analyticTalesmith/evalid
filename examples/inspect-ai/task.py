from inspect_ai import Task, task
from inspect_ai.dataset import Sample
from inspect_ai.scorer import Score, Target, match, mean, scorer
from inspect_ai.solver import Generate, TaskState, solver


@solver
def fail_some():
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        if state.metadata.get("explode"):
            raise RuntimeError("planned failure for a fixture")
        return await generate(state)

    return solve


@scorer(metrics=[mean()])
def length_ratio():
    async def score(state: TaskState, target: Target) -> Score:
        text = state.output.completion
        return Score(value=round(len(target.text) / max(len(text), 1), 4))

    return score


def samples(version):
    out = []
    for i in range(1, 13):
        hit = (i % 3 != 0) if version == "v1" else (i % 6 != 0)
        target = "Default output from mockllm/model" if hit else "something else"
        out.append(
            Sample(
                id=f"case-{i:02d}",
                input=f"question {i}",
                target=target,
                metadata={"explode": version == "v2" and i == 12},
            )
        )
    return out


@task
def v1():
    return Task(dataset=samples("v1"), solver=[fail_some()], scorer=[match(), length_ratio()])


@task
def v2():
    return Task(dataset=samples("v2"), solver=[fail_some()], scorer=[match(), length_ratio()])
