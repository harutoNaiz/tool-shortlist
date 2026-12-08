# Five real misses

These come from the strategy dev chose (`hybrid+glossary`) on held-out requests, where the right tool was not in the
top 10. The full list, with what was ranked instead, is generated in [results/misses.md](results/misses.md); 18 of
128 held-out requests miss. In 8 of those 18, the top-ranked tool came from the right resource group but was the
wrong operation within it. That is the most common shape of miss, and it matters for the fix.

### 1. The glossary caused the miss (t196, rank 27)

> Update seller acct_1UpL7's support phone number

Top 5: `GetAccountsAccountBankAccountsId`, `DeleteAccountsAccountBankAccountsId`, `PostAccountsAccountBankAccounts`,
`GetAccountsAccount`, `PostAccountsAccountPersonsPerson`. Gold: `PostAccountsAccount`.

The bank-account cards carry the alias "ifsc routing **number**", so "phone number" pulled them up. Every
`/accounts/{account}/...` card also gets the seller aliases, so nothing separates the account itself from its
sub-resources. An alias that helps one request can hurt another. A glossary needs its own regression set, and
generic words such as "number" should carry no weight in it.

### 2. Two Stripe objects with nearly the same meaning (t110, rank 18)

> List each charge that makes up in_1LsH1

Top 5: four `invoiceitems` operations, then `GetInvoices`. Gold: `GetInvoicesInvoiceLines`.

Stripe has *invoice items* (pending charges waiting to be put on a bill) and *invoice line items* (the rows of an
issued bill). A user says "the charges on this bill" for both. The id `in_` points at an invoice, which is a real
signal, but the invoice-items cards matched "charge" more strongly. An LLM that sees both families could choose
correctly, but here the right one never reached the top 10.

### 3. Multi-step: the lookup step crowds out the action (t318, rank 45)

> Put every active plan of client cus_PsF2 on hold

Top 1: `GetCustomersCustomerSubscriptions`, which is the right *first* step. Gold (the main change):
`PostSubscriptionsSubscriptionPause`.

The request is about the client's plans, so the customer-scoped list wins and the pause endpoint sinks to rank 45.
Retrieving once per request is the wrong unit here. An agent should shortlist for the next step, act, then shortlist
again. Across all 14 held-out multi-step requests, this strategy gets every step into one top-10 only 14% of the time.

### 4. Near-duplicate families flood the shortlist (t297, rank 32)

> Simulate a staff member buying coffee with company plastic ic_1SimV1 in the sandbox

Top 5: five sandbox card-shipping helpers (`.../cards/{card}/shipping/return`, `deliver`, `fail`, `ship`, then a
settlement helper). Gold: `PostTestHelpersIssuingAuthorizations`.

"Sandbox", "company plastic" and the `ic_` card id all point at the Issuing test helpers for cards, a family of five
near-identical operations. They fill the shortlist before the authorization helper, the only one meaning "a
purchase", gets a slot. Ranking each operation separately can't spread the slots across families. Capping each
family at one or two places would.

### 5. Right resource, wrong verb, because the request has no verb (t289, rank 14)

> the sales team needs a formal offer document for a 3-year deal with Acme

Top 5: `GetQuotesQuotePdf`, `GetQuotesQuote`, `PostQuotesQuoteAccept`, `PostQuotesQuoteCancel`, `GetQuotes`.
Gold: `PostQuotes`.

The resource is exactly right: every top-5 hit is a quote operation. But "needs" isn't a verb the glossary maps to
*create*, and "document" matched the PDF download alias. The miss is caused by the shortlist's size, not by its
direction. This is the most common pattern (8 of 18 misses), and it suggests a cheap design: when the top groups are
clear, offer the whole group (quotes has 10 operations) rather than the top-k operations across all groups.

### Not counted as a fix: a label I could have changed (t035)

> Show checkout attempts that are still waiting for the shopper to act

The retriever ranked Checkout Sessions first, and an open Checkout Session is a fair reading of this request. The
gold says PaymentIntents or Charges. I left the label as first written, because the request contains "checkout",
and widening the gold would break the rule that a request never uses its endpoint's words. The chosen strategy loses
one held-out hit to this.
