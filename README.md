# tool-shortlist

[![ci](https://github.com/harutoNaiz/tool-shortlist/actions/workflows/ci.yml/badge.svg)](https://github.com/harutoNaiz/tool-shortlist/actions/workflows/ci.yml) [![quickstart](https://github.com/harutoNaiz/tool-shortlist/actions/workflows/quickstart.yml/badge.svg)](https://github.com/harutoNaiz/tool-shortlist/actions/workflows/quickstart.yml)

An agent can't be shown all 612 of Stripe's API operations: that's about 108,000 prompt tokens per request. So something
cheap has to pick the ten it sees. This repo measures how well CPU-only pickers do on 329 user-style requests, and on
88 real Stack Overflow questions nobody on the project wrote.

```mermaid
flowchart LR
    SP[Stripe OpenAPI spec<br/>612 operations, pinned] --> TC[Tool cards]
    U[Request:<br/>'customer wants their money back'] --> SL
    TC --> SL[Shortlister: BM25, char n-grams,<br/>embeddings, + payments glossary]
    SL --> K[Top 10 tools]
    K --> LLM[LLM picks the call]
    K --> EV[Scored: is the right tool in the 10?<br/>own requests vs Stack Overflow]
```

## The headline: our own 88% does not survive real phrasing

Right tool in the top 10 (recall@10):

| how the shortlist is picked | our requests, held-out (n=128) | Stack Overflow, draw 1 (n=43) | Stack Overflow, draw 2 (n=45) |
|---|---|---|---|
| BM25 over the tool cards | 22.7% | 55.8% | 48.9% |
| BM25 + payments glossary | **88.3%** | 60.5% | 53.3% |
| fused BM25 + char n-grams + glossary (dev's pick) | 85.9% | 62.8% | 60.0% |
| ... + fixes chosen on draw 1 (stemming, SDK aliases) | 87.5% | 72.1% *(tuned here)* | 60.0% |
| off-the-shelf embeddings (bge-small, no glossary) | 39.1% | 69.8% | 60.0% |
| no shortlist: all 612 tools in the prompt (107,891 tokens) | always present | always present | always present |

95% intervals on the Stack Overflow columns are about ±14 points, so differences of a few points there are noise.

## Run it in 60 seconds

```bash
git clone https://github.com/harutoNaiz/tool-shortlist && cd tool-shortlist
pip install -e ".[dev]"
python -m tool_shortlist fetch      # Stripe's spec at a pinned commit, sha256-checked (not redistributed)
python -m tool_shortlist eval       # every lexical strategy on all four splits, ~20 s on a laptop CPU
```

CI runs this block literally from a fresh clone on every README change ([quickstart](.github/workflows/quickstart.yml)): 30-40 s on a GitHub runner, pip install included.
The embedding baseline, the LLM tier and the tests are under [Run it](#run-it).

## Why the 88% didn't survive

The glossary was frozen (pinned by a sha256 test) before any Stack Overflow title was fetched. On requests written
for this repo it adds 62-66 points of top-10 recall; on real developer titles it adds 2-9 (draw 1) and -2 to +7
(draw 2), depending on the base strategy.
**The 88% measured how well the glossary matches its own author's vocabulary, more than how well it bridges real
users.** Two things explain the gap:

- **Stack Overflow askers are developers, and they talk API.** 72 of the 88 titles use a word from their own
  endpoint's path ("Creating a Stripe Subscription"), so plain BM25 already does 2-3 times better on them than on
  our user-language requests. The glossary was built for the other population: support staff and end users who say
  "money back" and "seller".
- **Developers name things the spec doesn't have.** `redirectToCheckout`, "Apple Pay token" and "Laravel Cashier" are
  client-side or library terms with no endpoint behind them, and the original stemmer didn't map "Creating" to
  "Create".

### What we did about the failures: fixed on draw 1, measured on draw 2

Both causes above were fixed, using draw 1 only: a stemmer that handles -ing/-ed and camelCase, and an alias layer
for 32 SDK and client concepts. The fixes were committed and hash-pinned, *then* draw 2 was fetched and labelled.

| adding the fixes to | draw 1 (chosen on) | draw 2 (unseen) | our held-out |
|---|---|---|---|
| BM25 + glossary | +11.6 pts | +0.0 pts | -2.3 pts |
| router + glossary | +11.6 pts | +6.7 pts | -1.6 pts |
| fused + glossary | +9.3 pts | +0.0 pts | +1.6 pts |

**The fixes mostly don't carry over.** Ten points on the titles I read while writing them, 0 to +7 points on
titles I hadn't seen, within noise. The aliases were a list of the specific things draw 1 happened to mention, and draw 2 mentions
different ones. Hand-written vocabulary fitted the data it was written from, twice now.

### Why not embeddings? Measured: on real phrasing they match everything above

`BAAI/bge-small-en-v1.5` (MIT, 133 MB, onnxruntime on CPU, no torch), given no glossary, no aliases and no tuning,
gets 69.8% and 60.0% top-10 on the two Stack Overflow draws: ahead of every lexical strategy not tuned on draw 1,
tied with the best of them (60.0%) on draw 2, and the best top-20 of anything (88% and 80%). On our own requests it gets 39%, because those were written to avoid the API's
words and the glossary was written by the same person. Fusing it with BM25 + glossary keeps most of both on our
requests (72.7%) but adds nothing on draw 2. The price: about 15 ms per request against under 1 ms, a 31 s
index build, and 677 MB peak memory on a 2-CPU CI runner, against 251 MB for the lexical eval on a laptop.

If I were shipping this, I would put embeddings first for developer traffic and keep the glossary only where the
users are end users. Then I would measure on logged real requests, not on text written by the person who built the
retrieval. Sampling, labels and attribution: [DATASET.md](DATASET.md). Every number:
[results/RESULTS.md](results/RESULTS.md).

## Results on our own requests (held-out: 128, settings chosen on the other 201)

| how the shortlist is picked | top 1 | top 5 | top 10 | top 20 | prompt tokens at k=10 | p95 latency |
|---|---|---|---|---|---|---|
| BM25 over the tool cards | 7.8% | 14.8% | 22.7% | 28.9% | 2,491 | 0.4 ms |
| BM25 + char n-gram TF-IDF (fused) | 5.5% | 14.1% | 23.4% | 29.7% | 2,538 | 3.8 ms |
| BM25 + payments glossary | 43.0% | 71.1% | 88.3% | 93.8% | 2,100 | 0.2 ms |
| fused + payments glossary (dev's pick) | 39.8% | 74.2% | 85.9% | 94.5% | 1,963 | 4.7 ms |
| no shortlist: all 612 tools in the prompt | (always present) | | | | 107,891 | none |

Full tables (11 lexical strategies and the embedding baseline, $ per 1,000 requests, confidence intervals, slices, dev tuning):
[results/RESULTS.md](results/RESULTS.md). Five real misses and why they happened: [FAILURES.md](FAILURES.md).

![recall vs prompt tokens](results/recall_vs_tokens.png)

**What else this shows**

1. **Circular evals flatter retrieval.** Our requests never contain a word from their own endpoint's URL path
   (enforced by a test). Queried with the operations' own summaries ("Create a refund"), the same BM25 scores
   99.3% top-10 instead of 22.7%. An eval whose requests reuse the API's words is measuring the 99%.
2. **Shortlists are about 50 times cheaper than sending everything.** At k=10, prompts are about 2,000 tokens
   against 107,891 for all tools (est. $6.79 vs $324.57 per 1,000 requests on the frontier model).
3. **Multi-step requests need retrieval per step.** "Refund the most recent order from rahul@..." needs a lookup and
   then a refund. At best 36% of multi-step requests (BM25 + glossary; 14% for dev's pick) get every step into one
   top-10 shortlist. An agent should retrieve again after each step, not once per request.

**Does a model then pick the right tool? Measured with a small local model.** qwen3:4b-instruct on a CPU runner
(temperature 0, one pass) gets the request and a list of operations (id, method, path, summary) and must name one
([protocol, written before the run](docs/PROTOCOL_LLM_CHOICE.md); [full results](results/LLM_CHOICE.md)). Held-out
requests (128):

| list given to the model | right operation in the list | model chose right |
|---|---|---|
| BM25 + glossary, top 10 | 88.3% | **72.7%** |
| plain BM25, top 10 | 22.7% | **18.8%** |
| the right one + 9 random operations (ceiling) | 100% | **93.0%** |
| BM25 + glossary, top 30 | 98.4% | **68.0%** |

All three pre-registered predictions held, the third narrowly (top 30 is 4.7 points below top 10; the limit was 5,
and each number's interval is about +/-8). What it adds to the retrieval numbers: retrieved neighbours are harder to
tell apart than random ones (82% chosen right when the answer is in the top 10, against 93% among random
distractors), and a 30-item list puts the answer in front of the model 98% of the time but it picks it only 69% of
those times, so nothing is gained and the median call takes about 57 s instead of 7 s on this CPU. On the Stack
Overflow draws (43 and 45 requests) the glossary's edge disappears (46.5% vs 41.9%, 28.9% vs 35.6%), as it did for
retrieval; those gaps are inside the noise. Not measured: arguments, and any other model or prompt. The key-based LLM
tier below (small and frontier models through OpenRouter) is still not run.

## Run it

```bash
pip install -e ".[dev]"
python -m tool_shortlist fetch      # Stripe's spec at a pinned commit, sha256-checked, into data/ (not committed)
python -m tool_shortlist eval       # lexical strategies on all four splits, ~20 s on a laptop CPU, peak ~250 MB
pip install -e ".[embed]" && python -m tool_shortlist embed   # bge-small baseline; needs >= 1.5 GB free RAM
python -m tool_shortlist report     # results/RESULTS.md + chart
python -m pytest -q                 # 54 tests

# LLM tier: small and frontier model picked by scripts/pick_models.py from OpenRouter's public list
export OPENROUTER_API_KEY=...       # read from the environment only, never written anywhere
python -m tool_shortlist llm --picked   # 2 x 128 calls; about $0.01 (small) and $0.90 (frontier) at k=10
```

The eval guards the machine it runs on: it checks free RAM and its own memory at start and every 25 requests, and
stops below 1.0 GB free or above 400 MB used. The embedding run won't start below 1.5 GB free. CI re-runs the
whole eval from the pinned spec and fails if any recall figure differs from the committed results; the embedding
numbers come from CI's own run (my laptop had too little free RAM) and CI checks them to within one request.

## How it works

- **Tool cards** ([spec.py](tool_shortlist/spec.py)): each operation becomes an OpenAI-format function with its
  summary, the first 300 characters of its description and its top-level parameters. Five operationIds are longer
  than the 64 characters a function name may have; they get a stable shortened name that is mapped back.
- **Strategies** ([retrieve.py](tool_shortlist/retrieve.py)): BM25 (written here, tested against the formula), TF-IDF
  over character 3-5 grams, a two-stage router (BM25 picks the top resource groups, then ranks operations inside
  them), and reciprocal-rank fusion of BM25 and char. Each also has a `+glossary` variant
  ([glossary.py](tool_shortlist/glossary.py)).
- **Requests** ([tasks/](tasks/), [DATASET.md](DATASET.md)): 329 requests; 302 distinct operations are a right answer somewhere. Tags mark
  ambiguous requests (50, several right answers) and multi-step ones (20). Held-out is a fixed hash of the id, not a
  hand-picked set.
- **Cost** ([tokens.py](tool_shortlist/tokens.py)): prompt tokens are counted with tiktoken's o200k_base. Dollar figures
  multiply those by the picker's prices and are labelled estimates until the LLM tier measures real usage.

## Data and licence

Stripe's OpenAPI spec is MIT-licensed ([stripe/openapi](https://github.com/stripe/openapi), copyright Stripe, Inc.).
It is downloaded at commit `2d76dce` and checked against a sha256, not redistributed here. The requests, glossary and
code are this repo's own, under the MIT licence. `tasks/stackoverflow_raw.jsonl` holds Stack Overflow question
titles, which are user contributions licensed under CC BY-SA (2.5, 3.0 or 4.0 by post date). Each row keeps its
question link and licence, and that file is shared under those terms, not MIT. This project isn't affiliated with Stripe, and no request was sent
to Stripe's API.

## AI assistance

Built with Claude Code (Anthropic's coding agent), which wrote most of the code, experiments and docs. I set the
goals and the rules it works under: synthetic or public data only, no number without a committed result behind it,
real commit dates. Why each design choice was made is in [DECISIONS.md](DECISIONS.md).
