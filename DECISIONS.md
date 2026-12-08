# Decisions

| decision | why | cost |
|---|---|---|
| Requests may not use their endpoint's words | Otherwise the eval measures string matching: the circular control scores 99.3% R@10 | A harder, less flattering benchmark |
| Glossary keyed to the API (URL segments, verbs, id prefixes), never to requests | It generalises to unseen requests and is the work an integration engineer actually does | Same-author vocabulary bias (see limits) |
| Compact tool cards (summary + 300 chars + top-level params) | The full nested schemas would be at least 446k tokens for all tools | The model sees less detail per tool |
| BM25 written here instead of a library | 30 lines over a sparse matrix, tested against the formula, one less dependency | None measured |
| Settings and LLM-tier strategy chosen on dev only | Held-out stays a one-shot measurement | Dev picked hybrid+glossary; on held-out bm25+glossary is 2.4 points better at R@10 |
| Embedding tier skipped | Needs at least 3 GB free RAM; this laptop had about 1.5 GB | The likely best retriever is unmeasured |
| LLM rows stubbed with their ceiling | No API key yet; a guessed number would be worse than none | Tool-selection accuracy is unknown |
| Long operationIds shortened with a hash | Function names are limited to 64 characters; 5 operations exceed it | One name map to maintain |
| External test set from Stack Overflow titles | The only phrasing nobody on this project wrote; public API, no key | Developers, not end users: 33 of 43 titles use API words |
| Glossary frozen by a sha256 test before fetching titles | Otherwise the external set leaks into the method, the very mistake it checks for | Known fixes (stemming "-ing", SDK terms) stay unfixed in this version |
| Report the external result as the headline, with CIs | It contradicts the 88%, and the contradiction is the finding | A less flattering README |

## Known limits

- The glossary and the requests share an author. On 43 real Stack Overflow titles the dev-chosen strategy scores 62.8% R@10 (95% CI 48-76%), not 86%.
- The external set is small, terse and written by developers; it doesn't stand in for end users talking to a support agent.
- I labelled the external set, so the labels share the glossary author's judgement even though the phrasing doesn't.
- Prompt caching would lower the cost of sending all tools; the $ comparison ignores it.
- Token counts use o200k_base; Llama and Gemini tokenisers differ.

## Interview questions this answers

1. **Why not send all 612 tools?** About 108k tokens per request ($0.32 on the frontier model picked) and the model has to choose among 612 near-duplicates.
2. **How do you know your eval isn't circular?** A test bans endpoint words, and the circular control shows how much they inflate recall (99.3% vs 22.7%).
3. **What closed the gap?** On our own requests, a domain glossary plus id-prefix expansion: 22.7% to 88.3% R@10 for BM25 on held-out. On real titles it barely moved (55.8% to 60.5%): see Q4.
4. **Why don't you trust 88%?** Because I measured it: on real Stack Overflow titles, frozen before I read them, the glossary adds 2-5 points instead of 62-66, and recall is about 61-63%. The 88% mostly measured how well the glossary matched its author's vocabulary.
5. **What fails most?** Right resource, wrong operation (8 of 18 misses), so offer whole resource groups when the group is clear.
6. **Multi-step requests?** Retrieve per step: only 14-36% get every step into one shortlist.
7. **How would you add embeddings?** As another `Strategy`, behind the same RAM guard, compared on the same held-out split.
8. **How do you keep runs safe on a small machine?** A guard checks free RAM and process memory every 25 requests and records peak RSS (about 250 MB).
9. **What would you build next?** Proper stemming and SDK-term aliases checked on a fresh external sample (not this one), a per-step retriever for multi-step requests, and embeddings once there's RAM for them; then real request logs.
