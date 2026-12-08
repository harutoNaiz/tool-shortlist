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
