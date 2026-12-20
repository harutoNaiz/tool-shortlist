# Decisions

| decision | why | cost |
|---|---|---|
| Requests may not use their endpoint's words | Otherwise the eval measures string matching: the circular control scores 99.3% R@10 | A harder, less flattering benchmark |
| Glossary keyed to the API (URL segments, verbs, id prefixes), never to requests | It generalises to unseen requests and is the work an integration engineer actually does | Same-author vocabulary bias (see limits) |
| Compact tool cards (summary + 300 chars + top-level params) | The full nested schemas would be at least 446k tokens for all tools | The model sees less detail per tool |
| BM25 written here instead of a library | 30 lines over a sparse matrix, tested against the formula, one less dependency | None measured |
| Settings and LLM-tier strategy chosen on dev only | Held-out stays a one-shot measurement | Dev picked hybrid+glossary; on held-out bm25+glossary is 2.4 points better at R@10 |
| Embedding baseline: bge-small-en-v1.5 via onnxruntime, run in CI | Small (133 MB), MIT, no torch; the laptop had < 1.5 GB free, the start gate for a model load, so a 2-CPU CI runner measures it and CI re-checks it | 677 MB peak, 15 ms p95 per request, 31 s index build; numbers are from a runner, not the laptop |
| LLM rows stubbed with their ceiling | No API key yet; a guessed number would be worse than none | Tool-selection accuracy is unknown |
| Long operationIds shortened with a hash | Function names are limited to 64 characters; 5 operations exceed it | One name map to maintain |
| External test set from Stack Overflow titles | The only phrasing nobody on this project wrote; public API, no key | Developers, not end users: 33 of 43 titles use API words |
| Glossary frozen by a sha256 test before fetching titles | Otherwise the external set leaks into the method, the very mistake it checks for | Known fixes waited for a second, fresh draw |
| Draw 1 became a tuning set; fixes chosen on it, frozen, then draw 2 fetched | The only honest way to fix failures found on a test set is to test again on new data | 88 labelled titles instead of one bigger test set |
| Fixes added as `+fix` strategies, old ones kept unchanged | The before/after comparison stays in one table and CI checks both | Three more rows |
| Report the external result as the headline, with CIs | It contradicts the 88%, and the contradiction is the finding | A less flattering README |

## Known limits

- The glossary and the requests share an author. On real Stack Overflow titles the dev-chosen strategy scores 62.8% and 60.0% R@10 (two draws, n=43 and 45, 95% CIs about ±14 points), not 86%.
- Two external draws of 43 and 45 titles can't separate strategies that are within about 10 points of each other.
- The external set is small, terse and written by developers; it doesn't stand in for end users talking to a support agent.
- I labelled the external set, so the labels share the glossary author's judgement even though the phrasing doesn't.
- Prompt caching would lower the cost of sending all tools; the $ comparison ignores it.
- Token counts use o200k_base; Llama and Gemini tokenisers differ.

## Interview questions this answers

1. **Why not send all 612 tools?** About 108k tokens per request ($0.32 on the frontier model picked) and the model has to choose among 612 near-duplicates.
2. **How do you know your eval isn't circular?** A test bans endpoint words, and the circular control shows how much they inflate recall (99.3% vs 22.7%).
3. **What closed the gap?** On our own requests, a domain glossary plus id-prefix expansion: 22.7% to 88.3% R@10 for BM25 on held-out. On real titles it barely moved (55.8% to 60.5%, and 48.9% to 53.3% on the second draw): see Q4.
4. **Why don't you trust 88%?** Because I measured it: on real Stack Overflow titles, with the glossary frozen before I read them, it adds -2 to +9 points instead of 62-66, and recall is about 49-65%. The 88% mostly measured how well the glossary matched its author's vocabulary.
5. **What fails most?** Right resource, wrong operation (8 of 18 misses), so offer whole resource groups when the group is clear.
6. **Multi-step requests?** Retrieve per step: only 14-36% get every step into one shortlist.
7. **Why not embeddings?** I measured them. bge-small, with no glossary and no tuning, gets 69.8% and 60.0% R@10 on the two Stack Overflow draws: ahead of every lexical strategy not tuned on draw 1 (best 65.1%), tied with the best of them on draw 2 (60.0%) and 4.4 points below the version tuned on draw 1 (64.4%), and the best R@20 of anything (88%, 80%). All inside each other's confidence intervals. On our own requests it gets 39%, because those requests were written by the glossary's author to avoid the API's words. It costs 15 ms per request instead of under 1 ms and 677 MB instead of 250 MB. For developer traffic I'd now put embeddings first; the glossary only wins on text its author wrote.
8. **How do you keep runs safe on a small machine?** A guard checks free RAM and process memory every 25 requests and records peak RSS (about 250 MB).
9. **What did you do about the failures?** Fixed the two causes (stemming of -ing/-ed, 32 SDK-concept aliases) using draw 1 only, committed them with a hash pin, then fetched and labelled a fresh draw. On draw 1 they add 9-12 points; on the fresh draw 0, 0 and +7. They mostly don't carry over: the aliases listed what draw 1 happened to mention. That's the second time hand-written vocabulary fitted the text it was written from.
10. **What would you build next?** Nothing more on this benchmark; returns are diminishing. With real traffic: embeddings first, logged requests as the eval set, and a per-step retriever for multi-step requests.
