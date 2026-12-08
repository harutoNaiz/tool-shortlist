# tool-shortlist

Stripe's public API has **612 operations**. An agent can't be shown all of them on every request: as compact tool
definitions that is about 108,000 prompt tokens, roughly $0.32 per request on a frontier model. So something has to
pick the ten or so tools the model actually sees. This repo measures how well cheap, CPU-only ways of picking do on
329 requests written the way users talk, not the way the API is named.

## Results (held-out: 128 requests, settings chosen on the other 201)

| how the shortlist is picked | right tool in top 1 | top 5 | top 10 | top 20 | prompt tokens at k=10 | p95 latency |
|---|---|---|---|---|---|---|
| BM25 over the tool cards | 7.8% | 14.8% | 22.7% | 28.9% | 2,491 | 0.2 ms |
| BM25 + char n-gram TF-IDF (fused) | 5.5% | 14.1% | 23.4% | 29.7% | 2,538 | 2.8 ms |
| BM25 + payments glossary | 43.0% | 71.1% | **88.3%** | 93.8% | 2,100 | 0.3 ms |
| fused + payments glossary (dev's pick) | 39.8% | 74.2% | 85.9% | **94.5%** | 1,963 | 3.0 ms |
| no shortlist: all 612 tools in the prompt | (always present) | | | | 107,891 | none |

Full tables (8 strategies, $ per 1,000 requests, slices, dev tuning): [results/RESULTS.md](results/RESULTS.md).
Five real misses and why they happened: [FAILURES.md](FAILURES.md).

![recall vs prompt tokens](results/recall_vs_tokens.png)

**What this shows**

1. **Users don't say "PaymentIntent".** Requests here never contain a word from their own endpoint's URL path
   (enforced by a test). On those requests, BM25 puts the right tool in its top 10 only 22.7% of the time. Queried
   with the operations' own summaries ("Create a refund"), the same BM25 scores 99.3%. A tool-retrieval eval whose
   requests reuse the API's words is measuring that second number.
2. **The fix is integration work, not a bigger model.** A payments glossary of 242 entries (aliases for 172 URL
   segments and 15 summary verbs, plus 55 Stripe object-id prefixes: `cus_` means customer), lifts top-10 recall to 86-88%. Prompts stay
   around 2,000 tokens, about 50 times fewer than sending every tool. Caveat: the glossary and the requests were
   written by the same author, so shared vocabulary flatters this number. Real user logs are the honest test (see
   [DECISIONS.md](DECISIONS.md)).
3. **Multi-step requests need retrieval per step.** "Refund the most recent order from rahul@..." needs a lookup and
   then a refund. At best 36% of multi-step requests (BM25 + glossary; 14% for dev's pick) get every step into one
   top-10 shortlist. An agent should retrieve
   again after each step, not once per request.

**LLM tier: not measured yet.** A model gets the request plus the top-10 tools and must call one, with the right
arguments for the 166 requests that carry them. The rows exist and are stubbed with their ceiling (85.9%, the share of
held-out requests whose tool is in the shortlist). They fill in with one command once a key is set (below). No
number in this README comes from an LLM.

## Run it

```bash
pip install -e ".[dev]"
python -m tool_shortlist fetch      # Stripe's spec at a pinned commit, sha256-checked, into data/ (not committed)
python -m tool_shortlist eval       # every strategy on dev and held-out, ~10 s on a laptop CPU, peak ~250 MB
python -m tool_shortlist report     # results/RESULTS.md + chart
python -m pytest -q                 # 36 tests

# LLM tier: small and frontier model picked by scripts/pick_models.py from OpenRouter's public list
export OPENROUTER_API_KEY=...       # read from the environment only, never written anywhere
python -m tool_shortlist llm --picked   # 2 x 128 calls; about $0.01 (small) and $0.90 (frontier) at k=10
```

The eval guards the machine it runs on: it checks free RAM and its own memory at start and every 25 requests, and
stops below 1.0 GB free or above 400 MB used. CI re-runs the whole eval from the pinned spec and fails if any recall
figure differs from the committed results.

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
code are this repo's own, under the MIT licence. This project isn't affiliated with Stripe, and no request was sent
to Stripe's API.
