# Protocol: does a small model pick the right operation from the shortlist?

Written and committed before the run. Predictions below are not edited after results exist; the results section
scores them as written.

## Question

The repo measures whether the right Stripe operation lands in the shortlist (recall@k). It has no number for what a
model then does with the list. Given a request, does a small local model choose the right operation more often from
the README's pick (bm25 + payments glossary, k=10) than from the same-size list built by plain BM25, and what does
a longer list (k=30) or an easy list (right answer among 9 random distractors) change?

## Setup (fixed)

- **Model:** `qwen3:4b-instruct` through Ollama's OpenAI-compatible endpoint (`/v1/chat/completions`), on a GitHub
  Actions `ubuntu-latest` CPU runner. Ollama pinned to v0.40.21, tarball sha256-checked (same pins as the sibling
  repos' local-model workflows). Temperature 0, seed 0, `max_tokens` 80, context length 8192.
- **Prompt:** the request plus a compact list of candidates: operationId, method, path, summary and the first 120
  characters of the description. Not the full JSON tool schemas: the model only has to choose, not fill arguments.
  The prompt text is in `tool_shortlist/choice.py` (`SYSTEM`, `render`).
- **Answer format:** one JSON object `{"operation": "<operationId>"}`. Parsed deterministically: the first JSON object
  in the reply with a string `operation` key; it counts only if it equals an offered operationId exactly. Anything
  else is invalid, counted separately as *no JSON* or *id not offered*, and scored as wrong. No repair or fuzzy matching.
- **Arms** (candidate order is the retriever's rank order, except the random arm, which is shuffled):
  - `glossary10`: top 10 of bm25 + glossary (the README's pick).
  - `bm25_10`: top 10 of plain bm25.
  - `random10_with_gold`: one acceptable operation plus 9 random operations, shuffled, seeded by task id. This takes
    retrieval out of the picture: it is a ceiling for *choosing* when the right answer is present among easy distractors.
  - `glossary30`: top 30 of bm25 + glossary.
- **Sets:** the held-out split the README headlines (128 requests, written for this repo), and both Stack Overflow
  draws (43 + 45 titles). Same labels and rows as the retrieval eval. 4 arms x 216 requests = 864 calls, one pass,
  no reruns or prompt changes after seeing results.
- **Scoring:** chosen right = the chosen operationId is any of the request's acceptable operations. Also reported:
  the share of requests whose right operation was offered at all, right-given-offered, invalid counts, mean prompt
  tokens (as reported by Ollama), p50/p95 latency (CI runner, includes prompt processing, so it is a CPU-runner
  number, not a serving number). 95% Wilson intervals.

## Predictions (made before the run)

Each is about the held-out set unless stated. All three are falsifiable by the table in `results/LLM_CHOICE.md`.

1. **The glossary advantage survives the model.** `glossary10` chooses right at least 35 points more often than
   `bm25_10` (recall@10 differs by 65.6 points, 88.3% vs 22.7%; a model that is right about 60% of the time when the
   answer is present would show about a 40-point gap). Falsified if the gap is under 35 points.
2. **Choosing is not the bottleneck when retrieval does its job, but it is not free either.** `random10_with_gold`
   chooses right at least 85% of the time, and `glossary10` is lower than it by at least 5 points, because
   retrieved distractors are harder than random ones. Falsified if the ceiling arm is under 85%, or if
   `glossary10` is within 5 points of it (or above).
3. **Widening the list does not help.** `glossary30` chosen-right is within 5 points of `glossary10`, either
   direction, even though recall@30 is higher than recall@10 (so more is present). Falsified if the difference is
   5 points or more.

Not predicted, only reported: the Stack Overflow sets (n=43 and 45, intervals about +/-14 points; any difference
under about 15 points there is noise).

## Caveats (written in advance)

- One small model, one prompt, temperature 0, one pass: this measures that configuration, not "LLMs". Another
  model or prompt could move every number.
- Held-out requests were written by the repo's author, in language chosen to avoid the API's words; Stack Overflow
  titles are real but are developers' phrasing. The two sets measure different populations.
- The glossary was written by the same person as the held-out requests (see the README), so the glossary arm's edge
  on that set is partly about vocabulary overlap, as retrieval already showed.
- Candidates are shown in rank order, so position bias favours the retrieval arms and is absent from the shuffled
  ceiling arm. Candidate text is summary-level: some operations are close siblings (e.g. get vs list) that the
  summaries barely separate.
- 128 held-out requests: a single arm's interval is about +/-8 points.

## Results (added after the run; predictions above unchanged)

Run [50629487626](https://github.com/harutoNaiz/tool-shortlist/actions/runs/50629487626), 12 jobs, all succeeded;
model digest `0edcdef34593…` in every job. Raw rows: `results/llm_choice/` (864 rows); table: `results/LLM_CHOICE.md`.

| # | prediction (held-out) | result |
|---|---|---|
| 1 | `glossary10` at least 35 points above `bm25_10` | **held.** 72.7% vs 18.8%: 53.9 points |
| 2 | ceiling arm at least 85%, and `glossary10` at least 5 points below it | **held.** 93.0%; `glossary10` 20.3 points below |
| 3 | `glossary30` within 5 points of `glossary10` | **held, narrowly.** 68.0% vs 72.7%: 4.7 points (87 vs 93 of 128) |

Not predicted, reported only:

- Given that the right operation was offered, the model chose it 82.3% of the time from the glossary top 10, 82.8%
  from plain BM25's top 10, 93.0% among random distractors and 69.0% from the glossary top 30. Longer lists of
  close neighbours cost about as much in choosing as they gain in recall.
- Stack Overflow draws: the glossary arm's edge over plain BM25 is +4.6 points on draw 1 and -6.7 on draw 2, inside
  the noise for n=43 and 45. Top 30 is +14.0 and +11.1 points over top 10 there, also under the ~15-point noise
  level stated above.
- Invalid answers: 0 replies without JSON; 7 of 864 named an operation that was not in the list (scored wrong).
- Median latency on the CPU runner: 7.3 s (glossary top 10) vs 56.9 s (top 30) on held-out.
