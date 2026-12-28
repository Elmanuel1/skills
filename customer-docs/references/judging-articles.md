# Judging a help article

How to grade a help article against a list of checks, by a person or by a model acting as judge (an "LLM judge":
a model that reads an output and decides whether it meets a stated condition). The skill's evals use it, and so does
anyone asked to review a draft. The rules come from Anthropic's "Develop tests" and "Demystifying evals for AI
agents", Google Vertex AI's metric templates, AWS Bedrock and Databricks judge guides, Zheng et al. 2023
(MT-Bench), Liu et al. 2023 (G-Eval), Hamel Husain on LLM judges, and Shankar et al. 2024 ([sources](#sources)).

## Quickstart

1. Run `scripts/check_article.py` first. Anything code can check (length, banned words, leaked internal terms, the
   support line) is a code check, not a judge question.
2. For each remaining check, run one judge call with the template below: one check, one article, the reference
   facts, PASS, FAIL or UNKNOWN.
3. Check in code that every quote the judge gives appears in the article. A quote that is not there makes the
   verdict FAIL.
4. Before trusting a judge, compare it with a person's verdicts on the same articles (Validating the judge).

## Running the skill's evals

The cases are in `evals/<case>/`: `prompt.md`, `case.yaml`, `graders/` (one check per file), `files/` (inputs) and
`code-checks.json` (what code grades). With a workspace laid out by skill-creator
(`<workspace>/<case>/with_skill|without_skill/outputs/`):

```bash
python3 -I scripts/grade_evals.py code  <workspace>               # check script and code checks
python3 -I scripts/grade_evals.py blind <workspace> <judge-dir>   # anonymous folders, one per article
# one judge per folder: it reads judge-prompt.md there and writes judged.json
python3 -I scripts/grade_evals.py merge <workspace> <judge-dir>   # grading.json per run, for the viewer
```

Then skill-creator's `aggregate_benchmark` and `generate_review.py` show the round to a person. The same case
folders also run under `claude plugin eval`.

## Writing a check

- **One condition per check, stated so two experts would reach the same verdict** (Anthropic). "The article says
  Owner, Admin and Staff can accept, and names no other role as able to" is a check. "The roles section is
  clear" is not.
- **Say what fails.** List the fail conditions under the check: a missing fact, a fact the reference contradicts, an
  extra claim the reference does not support.
- **Name the property, not a quality**: "quotes the closed-order message exactly", not "handles errors well".
- **Style is not a check.** Length, tone and wording choices do not change a verdict unless the check is about
  them; the check script and the skill's rules cover style.
- **A check with several facts** (three roles) passes only when all of them hold; write the fail condition for each.

## The reference the judge reads

The judge sees what the writer was told is true, and the same sources the skill sends the writer to:

- the facts or notes file the task gave;
- the code, when the skill tells the writer to check it: the judge may search the web app's repo and the backend's repo
  for a label or rule, and a label found there is not invented, even if the facts file lacks it.

Without the code, a judge marks real labels as invented.

Check the test's own facts file against the code before a round, too. A wrong fact there
fails a writer for an error the test put in.

Always add one check that the code contradicts no claim in the article. It is the check that most often separates a
careful article from a plausible one.

Always add two checks for what the article gives away, because the help center is public, and one for term tooltips:

- "The article says what each feature does for the reader and never how the product does it." Fails on a model,
  vendor, AI technique, scoring, ranking or order of internal steps.
- "No number in the article reveals a threshold the reader cannot act on." Fails on a match score, a confidence
  level, the cut-off between two labels, or how many lines or categories the import makes. A number the reader
  needs to act (a file size limit, a daily cap) passes.
- "Each term tooltip wraps the term's first use only, and the article still says the meaning in the sentence where the
  task needs it." Fails on a second tooltip for the same term, or on a step the reader cannot follow without opening a
  tooltip.

## The judge template

```
You are grading one customer help article against ONE check.

<reference>
{the facts or notes file; and: "You may search <the web app's repo> and <the backend's repo>
to confirm a UI label or rule."}
</reference>

<check>
{one check}
</check>

<fail_conditions>
{one line per way it fails}
Length, tone and style do not affect the verdict.
</fail_conditions>

<article>
{the article}
</article>

Steps:
1. Quote every sentence of the article that bears on the check, word for word.
2. Compare each quote with the reference and the fail conditions.
3. Answer PASS only if the check holds and no fail condition applies. If the article has no text that bears on
   the check, answer FAIL. If you cannot decide from the article and the reference, answer UNKNOWN.

Reply with only this JSON:
{"evidence": ["<quote>", ...], "reasoning": "<2 to 4 sentences>", "verdict": "PASS" | "FAIL" | "UNKNOWN"}
```

## Keeping the judge fair

- **One article at a time, never side by side**, and never told which configuration wrote it: side-by-side judging
  favours the first or the longer answer (Zheng et al., position and verbosity bias).
- **A different model from the writer when one is available**: judges favour text from their own model
  (Anthropic; Zheng et al., self-enhancement bias). When only one model is available, say so in the results.
- **Reason before the verdict** (Anthropic; G-Eval), and score only the verdict field.
- **UNKNOWN is not a pass.** Count it as a failure in the pass rate and list it for a person to decide.
- **Watch leniency.** A judge that passes everything can agree with people 95% of the time when only 5% of articles
  are bad (Husain). Track how often it fails the articles a person failed.

## Validating the judge

A judge is trusted only after it agrees with a person on articles it has not seen:

1. A person who knows the product (one domain expert, Husain) marks a set of articles PASS or FAIL per check, with a
   one-line reason. Start with 20 to 30; 50 to 100 is the usual target (Microsoft, Databricks).
2. Split them: a few as examples in the judge prompt, a development set to tune the wording, and a test set used
   once.
3. On the test set, report how many of the person's FAILs the judge also failed (true negative rate) and how many
   PASSes it passed (true positive rate). Aim for 90% on each; below 80%, rewrite the check or its fail conditions.
4. When they disagree, read the judge's reasoning, group the disagreements, and fix the check, not the article.

## When to re-validate

Criteria change once people read real outputs (Shankar et al., "criteria drift"). Re-check the judge against
people's verdicts when a check is reworded, when the judge model changes, or when the skill's rules change.

## Sources

| Source | Read |
|---|---|
| [Anthropic, Develop tests](https://platform.claude.com/docs/en/test-and-evaluate/develop-tests) | full page |
| [Anthropic, Define success criteria](https://platform.claude.com/docs/en/test-and-evaluate/define-success) | full page |
| [Anthropic Engineering, Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) | full page |
| [Google Vertex AI, metric prompt templates](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/metrics-templates) | excerpt |
| [AWS Bedrock, custom metric prompts](https://docs.aws.amazon.com/bedrock/latest/userguide/model-evaluation-custom-metrics-prompt-formats.html) | excerpt |
| [Databricks, guidelines judges](https://docs.databricks.com/aws/en/mlflow3/genai/eval-monitor/concepts/judges/guidelines) and [aligning judges](https://docs.databricks.com/aws/en/mlflow3/genai/eval-monitor/align-judges) | excerpt |
| [Microsoft Foundry, custom evaluators](https://learn.microsoft.com/azure/foundry/concepts/evaluation-evaluators/custom-evaluators) | excerpt |
| [Zheng et al. 2023, Judging LLM-as-a-Judge](https://arxiv.org/abs/2306.05685) | excerpt |
| [Liu et al. 2023, G-Eval](https://arxiv.org/abs/2303.16634) | excerpt |
| [Hamel Husain, LLM-as-a-judge](https://hamel.dev/blog/posts/llm-judge/) | excerpt |
| [Shankar et al. 2024, Who Validates the Validators](https://arxiv.org/abs/2404.12272) | excerpt |

"Excerpt" means the rule was taken from search results quoting the page; the session's network blocked the page.
