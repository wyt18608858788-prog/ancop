"""Measure checked-surplus source expressions with OpenAI's tiktoken."""

import inspect
import json
from importlib.metadata import version

from .controls import monthly_python


ANCL = """use finance;
goal resolved {
    output: CheckedSurplus<Cardiology,M2026_01,Accrual,CNY>;
    allow: pure, read;
    resolve: registry;
    compose: auto;
}
"""
SCOPE = 'scope = {"Org": "Cardiology", "Period": "M2026_01", "Basis": "Accrual", "Currency": "CNY"}\n'
GOAL = SCOPE + 'resolver.resolve("CheckedSurplus", scope=scope)\n'
PYTHON_CALL = SCOPE + 'monthly_python(scope, feeds)\n'


def main():
    import tiktoken

    encoding = tiktoken.get_encoding("o200k_base")
    sources = {
        "ancl_goal": ANCL,
        "programmatic_goal": GOAL,
        "python_reusable_call": PYTHON_CALL,
        "python_explicit_workflow_and_call": inspect.getsource(monthly_python) + "\n" + PYTHON_CALL,
    }
    counts = {name: {"characters": len(source), "source_tokens": len(encoding.encode(source))}
              for name, source in sources.items()}
    print(json.dumps({"tiktoken": version("tiktoken"), "encoding": encoding.name, "counts": counts}, indent=2))


if __name__ == "__main__":
    main()
