# The request set

`tasks/tasks.jsonl` is 329 requests to a Stripe account in user language. Each request lists the operationId(s)
that correctly handle it. It is generated from [tasks/author.py](tasks/author.py), and a test checks that the two
match.

## How the requests were written

The requests were written with an AI assistant (Claude) and then checked against rules, not by eye alone. Every
rule below is enforced by [tests/test_tasks.py](tests/test_tasks.py).

1. **No endpoint words.** A request may not contain any word from its gold operation's URL path, or from any
   acceptable operation's path when there are several. The check stems words and matches prefixes, so "refunded"
   breaks a `/v1/refunds` request and "chargeback" breaks a `/v1/charges` one. Users say "give the money back",
   "bill" and "seller", not "refund", "invoice" and "connected account".
2. **Ids, e-mails, URLs and domains are exempt.** They are arguments, not phrasing. Some Stripe id prefixes do give
   away the resource (`pi_` is a payment intent), as they do in real traffic, so results are also reported separately
   for requests with and without an id. The ids are made up; their prefixes follow Stripe's public formats.
3. **Every gold and step is a real operation** in the pinned spec.
4. **Arguments match the spec.** 166 requests carry `args`, which must be exactly the gold operation's required
   parameters (path, required query and required body fields) with the values the request states. The LLM tier
   checks these values.
5. **Ambiguity is labelled, not dropped.** 50 requests have more than one right answer, for example a legacy and a
   current endpoint, `/persons` and `/people`, or search versus list. Any of them counts.
6. **Multi-step requests are tagged.** 20 requests need several calls ("find X, then do Y"). `gold` is the step
   that makes the main change and `steps` lists every step, with alternatives allowed.
7. **The split is a hash, not a choice.** A request is held out when sha1 of its id mod 3 == 0: 128 held out and 201
   dev. Strategy settings (which card fields to index, how many groups the router keeps, which strategy the LLM tier
   uses) are chosen on dev only.

## Coverage

There are 612 operations in 78 resource groups, and 302 distinct operations are a right answer somewhere. Coverage
is weighted towards what a payments team uses daily: customers, taking money, refunds, chargebacks, payouts,
recurring billing, invoices and marketplace sellers. It still reaches the long tail: Issuing, Terminal, Treasury,
Tax, Identity, usage billing, Climate and the sandbox test helpers.

## Changes made after a retrieval result was seen

- **t273:** the id `cg_...` became `credgr_...`, Stripe's real prefix for credit grants, and the glossary's prefix
  map changed with it.
- **t035** ("checkout attempts still waiting for the shopper"): an open Checkout Session is arguably also right. I
  widened the gold to include it, then reverted, because the request contains "checkout", a path word of that
  endpoint, and the label stays as first written. It costs the chosen strategy one held-out hit. FAILURES.md
  discusses it.
- Eleven requests broke rule 1 when it was first run. They were reworded before any retrieval was run.

## Known weaknesses

- **One author.** The glossary and the requests come from the same author and the same assistant, so they share
  vocabulary. The held-out split protects against tuning on specific requests, not against that. Requests from real
  users, or from someone who never saw the glossary, would be the stronger test.
- **Synthetic requests are tidier than real ones.** Real requests carry typos, two intents at once and missing ids.
- **Some ambiguity is unlabelled.** A request can have a fair second answer that isn't in its gold set (see t035).

# The external sets: Stack Overflow titles

The caveat above ("one author") needed a measurement, so there is a second set that nobody on this project wrote.

**Source.** Question titles tagged `stripe-payments` (the only Stripe tag; `stripe-api` doesn't exist), fetched from
the public Stack Exchange API v2.3 with no key, using about 100 calls in all, including a re-fetch of batch 1 after a
script bug overwrote it (the anonymous quota is 300 a day). Only
titles, question ids, links, dates and tags are kept. Stripe's docs were not used.
[scripts/fetch_stackoverflow.py](scripts/fetch_stackoverflow.py) reproduces the sample as long as the questions
still exist.

**Sampling.** Anonymous calls can't page past page 25, so: count questions per year (2011-2025), draw years in
proportion to those counts, pick a random moment in each drawn year, take the first 20 questions from that moment,
keep 5 at random. Batch 1 (seed 20261208, so001-so080) gave only 21 titles about a single operation. Before running
any strategy on either batch, I drew batch 2 (seed 20261209, so081-so160) to reach a usable size. Every draw landed
in 2016-2024.

**Order of events.** The glossary was frozen first: commit `57ac647` pins its sha256 in
[tests/test_frozen.py](tests/test_frozen.py), and it is unchanged since `82f6770`, before any title was fetched.
Titles were fetched and labelled after that. Every strategy then ran unchanged, and none of its settings were
chosen with this set.

**Labels** ([tasks/stackoverflow_labels.json](tasks/stackoverflow_labels.json)). The phrasing is independent; the
labels are not. I (Claude, working for this repo) labelled every title, and the same judgement that wrote the
glossary picked the gold operations. Each title got one of three labels:

| label | count | meaning |
|---|---|---|
| op | 43 | one API operation answers it. 29 list several acceptable operations, e.g. Charges or PaymentIntents for "charge a token". |
| no_single_op | 27 | about the API, but it is design, debugging or semantics ("which webhook events", "deposit then final payment"). Not scored. |
| drop | 90 | not about choosing an operation: SDK or setup errors 26, app code 23, vendor or policy 16, frontend 15, webhook or CLI plumbing 10. Not scored. |

**Licence and attribution.** Stack Overflow titles are user contributions under CC BY-SA: 2.5 before 2011-04-08, 3.0
before 2018-05-02 and 4.0 after. Each row in [tasks/stackoverflow_raw.jsonl](tasks/stackoverflow_raw.jsonl) keeps
its question link, post date and licence. The authors are the askers of the linked questions. That file is shared
under CC BY-SA, not MIT.

**Known weaknesses.** 43 scored titles give wide intervals: R@10 has a 95% CI about ±14 points. Titles are terser
than real requests to an agent. One title (so094) came back tagged only `stripe.net`, presumably through a tag
synonym.

## Draw 2: the fresh set (P8c)

Since P8c, draw 1 above (so001-so160) is the **tuning** set: the two fixes, a stemmer for -ing/-ed/camelCase and the
32 SDK-concept aliases in [sdk_aliases.py](tool_shortlist/sdk_aliases.py), were chosen by reading its misses.

**Order of events.** Commit `b0adfcf` added the fixes and pinned them, with the glossary, by sha256 in
[tests/test_frozen.py](tests/test_frozen.py). Draw 2 was fetched after that, labelled, and committed in `7bc4f8f`
before any strategy ran on it. Nothing in the method changed after it was scored.

**Sampling.** The same script, filters and year weighting, excluding every question in draw 1: seed 20261210 with 30
draws (fr001-fr150), then seed 20261211 with 8 draws (fr151-fr190), because the first gave 32 single-operation titles
and the target was about 40. The second batch was also drawn before any strategy ran on the set. About 40 more API
calls in all.

```
python scripts/fetch_stackoverflow.py 20261210 --draws 30 --prefix fr --out tasks/stackoverflow_fresh_raw.jsonl --exclude tasks/stackoverflow_raw.jsonl
python scripts/fetch_stackoverflow.py 20261211 --append --draws 8 --prefix fr --out tasks/stackoverflow_fresh_raw.jsonl --exclude tasks/stackoverflow_raw.jsonl
```

**Labels** ([tasks/stackoverflow_fresh_labels.json](tasks/stackoverflow_fresh_labels.json)), same rules and same
labeller (Claude):

| label | count | |
|---|---|---|
| op | 45 | 31 list several acceptable operations |
| no_single_op | 31 | not scored |
| drop | 114 | app code 32, SDK or setup 26, frontend 25, vendor or policy 18, webhook or CLI plumbing 13; not scored |

39 of the 45 scored titles use a word from their own endpoint's path, so only 6 test the vocabulary gap, which is
too few to say anything about it. [tasks/stackoverflow_fresh_raw.jsonl](tasks/stackoverflow_fresh_raw.jsonl) keeps
link, date and CC BY-SA licence per row, as above, and is shared under CC BY-SA, not MIT.
