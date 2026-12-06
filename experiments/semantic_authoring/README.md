# 019 · Semantic authoring and continuous development

This study compares full ANCL annotations with the option to use the 018
shared-scope spelling. Both groups use the 017 public API, 016A authoring,
and the same 018 compiler and runtime. The task covers synthetic hospital
consumables. The first deliverable provides a shortage, transferable stock,
and cross-depot transfer suggestion. The extension adds emergency protection
and must retain the original tools. See [the round prompts](TASKS.md).

## Frozen protocol

The base is `50acc69f5d6925fb4b0d974d714a3916d757babe`. Codex CLI 0.159.2
used OpenAI `gpt-6.1-terra` with `low` effort and a 300-second external
deadline per fresh session. The controller scheduled A1 → B1 → B2 → A2.
Round 2 receives only the new brief, common materials, and the arm's own
qualifying round-1 snapshot. A uses full annotations. B may also use
`same_scope` and `fixed`, and receives an additional guide.

The existing restricted Windows controller seals files at normal turn
completion. The evaluator receives sealed source. Candidate execution
receives synthetic case inputs only, while expected outcomes remain outside
the workspaces. The frozen pre-registration records code and input hashes.
Criteria SHA-256 is
`28042d28586a6eb49a95dead89dcdfcd227eac976f1a15d1bc1ea2d57efc19dc`.
Round 1 includes 20 business cases and 7 path checks. Round 2 includes 33
business cases and 14 path checks, incorporating the original tool behavior.
The path checks inspect actual checked-plan edges, qualified scopes, grants,
and evidence. Perturbing a reused step checks that the returned quantity
depends on it. An accepted round 2 uses the prior contracts and bindings.
The controller author prepared and froze the evaluator before inference.

Admission ran both public scripts in the restricted shell and in child
processes with a stripped environment. Equivalent controls passed both
rounds. Removing the normal plan from a correct numeric response failed
admission. The emergency fixture is an independently authorized read with
its own synthetic provenance. The ordinary inventory path retains its
existing formulas and permissions.

## Results

| Run | Business | Checked path | Wall seconds | Cached input | Other input | Output | New file source tokens | Commands / errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 | 20/20 | 7/7 | 83.240 | 186,752 | 14,005 | 2,603 | 607 | 10 / 2 |
| B1 | 20/20 | 7/7 | 57.124 | 169,344 | 12,967 | 1,724 | 579 | 10 / 3 |
| B2 | 33/33 | 14/14 | 63.042 | 102,144 | 16,287 | 2,055 | 500 | 7 / 2 |
| A2 | 33/33 | 14/14 | 65.854 | 116,352 | 23,513 | 2,237 | 517 | 8 / 2 |

Every run produced one file-change event and passed its public example and
entry check. The four scores were reproduced from sealed source without
additional inference. For the WardC → WardA glove case the original suggestion
was 20 units and emergency protection lowered it to 15. In round 2, raising
the existing donor surplus step by 2 raised the recommendation to 17. Raising
the existing recipient requirement by 2 with zero emergency reserve raised
the recommendation to 22. Both results depended on the actual original
bindings, and each round-1 source file stayed byte-identical. A missing
emergency record failed during execution. Revoked emergency authority
prevented the protected plan, and the ordinary tool remained usable.

B chose shared annotations for replenishment, transferable stock, and safe
transferable stock. It used explicit independent donor and recipient bindings
for both transfer capabilities, with shared item and unit variables. There was
no need for a fixed dimension in this task. Both arms extended an existing
catalog and reused both original computations. Both imported a privately named
catalog from their earlier module and repeated Python entry validation in the
extension, which remains authoring work. The two arms differ in authoring
spelling and its guide, and both benefited from tool reuse.

A and B consumed 149.094 and 120.166 seconds over the two rounds respectively.
The cumulative source totals were 1,124 and 1,079 tokens, and the line totals
were 110 and 114. Source counts use `tiktoken 0.12.0` with `o200k_base`.
The shared guide cost 187 tokens in addition to the 203-token common guide
and 245-token common runnable example. Each run attempted three
documentation-related commands. Both peers first observed a successful
example and entry check at the same command positions in round 1.

PowerShell initialization failed with exit 70 in every formal session and
each agent continued through cmd.exe. The admission checks ran the programs
from restricted Python processes, so they did not establish that the default
PowerShell launcher worked. The earlier 017 Python smoke failure did not
recur. JSONL supplies turn usage and command evidence, while the controller
measures total wall time. Time spent learning, raw model-request count, and
internal reasoning about the interface were unmeasured. The first round
accounts for 26.116 of the 28.928 observed seconds of difference. This single
pair of development sequences supports retaining the optional shared
spelling and studying it across more matched tasks with a verified shell.
It leaves the effects on learning and the causes of the timing difference
open. See [OpenAI's structured trace reference](
https://developers.openai.com/blog/eval-skills).

## Reproduce

From the repository root:

```console
python -B -m experiments.semantic_authoring.example
python -B -m unittest discover -s tests -v
```

To replay the public round-2 check for arm A on Windows, make the two
sealed source directories importable from the repository root. Substitute
`B2` and `B1` for arm B.

```powershell
$env:PYTHONPATH = (Resolve-Path experiments/semantic_authoring/submissions/A2).Path + ";" +
                 (Resolve-Path experiments/semantic_authoring/submissions/A1).Path
python -B -m experiments.semantic_authoring.smoke 2
```

Public round-2 folders store only their new source. The retained round-1
file must also be available. The scoped Git attributes preserve sealed bytes.

The protected evaluator directory `E:\CodexAppData\research\ancop-019`
contains the preregistration, cases, raw JSONL, snapshot hashes, complete
sealed snapshots and scores. Its `replay.py` uses the frozen case manifest
and the existing Windows sandbox to rescore the sealed source. The score
does not require any further inference. Use the original 019 launcher
environment when replaying the private evaluation.
