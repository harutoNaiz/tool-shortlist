"""SDK and client-concept aliases (P8c). Developers name what they touch: stripe.js methods, mobile SDK classes,
Laravel Cashier, "Elements". None of those is an API path, so the request is expanded with the API words behind them.

Chosen while reading the 43 "tuning" Stack Overflow titles' misses, from general knowledge of Stripe's client
libraries, then frozen before the fresh external draw (DATASET.md). Matching is case-insensitive on whole phrases.
"""
import re

ALIASES = {
    "redirecttocheckout": "checkout session create",
    "stripe checkout": "checkout session create",
    "checkout page": "checkout session",
    "apple pay token": "charge payment intent create confirm",
    "google pay token": "charge payment intent create confirm",
    "card token": "charge payment intent create token",
    "createtoken": "token create charge",
    "createpaymentmethod": "payment method create",
    "confirmcardpayment": "payment intent confirm",
    "confirmpayment": "payment intent confirm",
    "confirmsetup": "setup intent confirm",
    "handlecardaction": "payment intent confirm",
    "retrievepaymentintent": "payment intent retrieve",
    "payment element": "payment intent create",
    "card element": "payment method payment intent",
    "elements": "payment intent payment method",
    "paymentsheet": "payment intent create customer ephemeral key",
    "payment sheet": "payment intent create customer ephemeral key",
    "stppaymenthandler": "payment intent confirm",
    "cashier": "subscription invoice customer",
    "newsubscription": "subscription create",
    "customer portal": "billing portal configuration session",
    "stripe connect": "account connected",
    "express account": "account connected",
    "custom account": "account connected",
    "stripe cli": "event test helper",
    "stripe trigger": "event test helper",
    "webhook": "event",
    "one-time payment": "checkout session payment intent",
    "one time payment": "checkout session payment intent",
    "recurring payment": "subscription",
    "monthly charge": "subscription invoice",
}
_PATTERNS = [(re.compile(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])"), v) for k, v in ALIASES.items()]


def expand(text: str) -> str:
    low = text.lower()
    extra = [v for p, v in _PATTERNS if p.search(low)]
    return text + (" " + " ".join(extra) if extra else "")
