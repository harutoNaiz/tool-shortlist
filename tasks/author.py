"""Source of tasks/tasks.jsonl. Run `python tasks/author.py` to regenerate it.

Each row: gold operationId(s) ("A|B" = any of them is correct), the request in user language, optional required
args (for the LLM tier's argument check) and optional steps for multi-step requests (">" between steps, "|" between
alternatives inside a step). The gold of a multi-step request is the step that makes the main change.
Written with an AI assistant, then checked by the rules in DATASET.md (tests/test_tasks.py enforces them).
"""
import hashlib
import json
from pathlib import Path

R = []


def T(gold, text, args=None, steps=None):
    R.append({"gold": gold.split("|"), "text": text, "args": args, "steps": steps})


# ---------------------------------------------------------------- buyers (customers)
T("GetCustomersCustomer", "Show me the profile we have on file for buyer cus_NfJ3kQ2a", {"customer": "cus_NfJ3kQ2a"})
T("GetCustomersCustomer", "what do we know about cus_Wk81Ld? address, email, all of it", {"customer": "cus_Wk81Ld"})
T("PostCustomers", "Add a new shopper named Priya Raman with email priya@example.com to our records")
T("PostCustomers", "new client signing up: Arjun Mehta, arjun@example.com, phone +91 98450 00000. save him so we can bill him later")
T("PostCustomersCustomer", "Change the email address of client cus_P0aZ81mX to new.address@example.com", {"customer": "cus_P0aZ81mX"})
T("PostCustomersCustomer", "The buyer cus_Sh1pTo moved; put Flat 4B, MG Road, Pune as their shipping address", {"customer": "cus_Sh1pTo"})
T("DeleteCustomersCustomer", "Permanently remove client cus_Lm28dQ from our books, they asked us to erase them", {"customer": "cus_Lm28dQ"})
T("GetCustomers", "Give me everyone who has bought from us, newest first")
T("GetCustomersSearch|GetCustomers", "Look up which shopper has the email rahul.k@example.com")
T("GetCustomersSearch|GetCustomers", "find buyers whose name starts with 'Kumar' and who signed up this year")
T("PostCustomersCustomerBalanceTransactions", "Give client cus_X1aB a store credit of 500 rupees they can use on the next bill",
  {"customer": "cus_X1aB", "amount": -50000, "currency": "inr"})
T("GetCustomersCustomerBalanceTransactions", "History of credit adjustments on the prepaid ledger of client cus_Ab12Q", {"customer": "cus_Ab12Q"})
T("GetCustomersCustomerPaymentMethods", "Which saved cards and wallets does client cus_Zz9Kp have on file?", {"customer": "cus_Zz9Kp"})
T("DeleteCustomersCustomerDiscount", "Stop the promotional markdown that client cus_K2mN currently gets", {"customer": "cus_K2mN"})
T("PostCustomersCustomerTaxIds", "Record the GST number 29ABCDE1234F1Z5 for client cus_T5gS",
  {"customer": "cus_T5gS", "type": "in_gst", "value": "29ABCDE1234F1Z5"})
T("GetCustomersCustomerTaxIds", "What VAT or GST registrations have we stored for client cus_77Hq?", {"customer": "cus_77Hq"})
T("GetCustomersCustomerCashBalance", "How much unapplied money from wire deposits is sitting with us for client cus_Q1wE?", {"customer": "cus_Q1wE"})
T("PostCustomersCustomerFundingInstructions", "Give client cus_W4rT the virtual account number and IFSC they should wire money to")
T("GetCustomersCustomerSubscriptions|GetSubscriptions", "Which recurring plans is client cus_R3dX currently enrolled in?")
T("PostCustomerSessions", "Issue a short-lived client secret so the embedded pricing table can recognise the logged-in shopper")
T("PostCustomersCustomerCashBalance", "Change client cus_Cr8L's setup so money they wire us is applied to open bills automatically", {"customer": "cus_Cr8L"})
T("GetCustomersCustomerCashBalanceTransactions", "Show each wire deposit from client cus_Wd3Z and how it was applied", {"customer": "cus_Wd3Z"})
T("PostTestHelpersCustomersCustomerFundCashBalance", "In the sandbox, simulate client cus_Sim4 wiring us 10,000 rupees",
  {"customer": "cus_Sim4", "amount": 1000000, "currency": "inr"})

# ---------------------------------------------------------------- taking money
T("PostPaymentIntents|PostCharges", "Take 1,499 rupees from a shopper for order #5512", {"amount": 149900, "currency": "inr"})
T("PostPaymentIntents|PostCharges", "bill the buyer's card 2,000 rupees for their cart", {"amount": 200000, "currency": "inr"})
T("PostPaymentIntentsIntentCapture", "We held the money on the card at checkout; collect it now that the order shipped, pi_3PxyA1", {"intent": "pi_3PxyA1"})
T("PostPaymentIntentsIntentCancel", "The shopper abandoned the order; release the hold on pi_3QabB2 so the money isn't blocked", {"intent": "pi_3QabB2"})
T("GetPaymentIntentsIntent", "What's the status of pi_3RcdC3? did it go through?", {"intent": "pi_3RcdC3"})
T("PostPaymentIntentsIntentIncrementAuthorization", "The hotel guest extended their stay; raise the amount held on pi_3HotD4 by 2,000 rupees")
T("PostPaymentIntentsIntentConfirm", "The shopper has picked their card; finalise and submit pi_3KfgE5 for processing", {"intent": "pi_3KfgE5"})
T("GetPaymentIntentsSearch|GetPaymentIntents", "Find every attempt to charge someone tagged with order_id 7781 in metadata")
T("PostPaymentIntentsIntentVerifyMicrodeposits|PostSetupIntentsIntentVerifyMicrodeposits",
  "The buyer saw two tiny deposits of 32 and 45 cents in their checking; submit those amounts to prove they own it")
T("PostPaymentIntentsIntentApplyCustomerBalance", "Use the money the client already wired us to settle pi_3LmF6", {"intent": "pi_3LmF6"})
T("PostPaymentIntentsIntent", "Change the amount on the not-yet-paid order pi_3AmtG7 to 1,799 rupees", {"intent": "pi_3AmtG7"})
T("GetPaymentIntents|GetCharges", "Show checkout attempts that are still waiting for the shopper to act")
T("PostPaymentMethods", "Turn raw card details from our PCI vault into a reusable Stripe object")
T("GetChargesCharge", "Pull the details of ch_3MnoH8, I need the last four digits used", {"charge": "ch_3MnoH8"})
T("GetCharges|GetPaymentIntents", "List yesterday's card transactions")
T("GetCharges|GetChargesSearch|GetPaymentIntents", "show me card attempts that got declined today")
T("GetChargesSearch|GetCharges", "Find all card transactions over 50,000 rupees that failed last week")
T("PostChargesCharge", "Add an internal note 'VIP' to the metadata of ch_3NoteJ9", {"charge": "ch_3NoteJ9"})
T("PostChargesChargeCapture|PostPaymentIntentsIntentCapture", "Collect the money we only held on ch_3CapK1 at booking time", {"charge": "ch_3CapK1"})

# ---------------------------------------------------------------- giving money back
T("PostRefunds|PostChargesChargeRefunds|PostChargesChargeRefund", "Give the money back to the shopper for ch_3AbL2, the item arrived broken")
T("PostRefunds", "Return half of what we took on pi_3HalfM3 to the buyer")
T("PostRefunds|PostChargesChargeRefunds|PostChargesChargeRefund", "customer says the shoes didn't fit, send them back their 2,300 rupees")
T("PostRefunds", "reverse just the 99 rupee shipping fee on pi_3RvN4, keep the rest")
T("GetRefundsRefund", "Has the money we sent back under re_3XyzP5 reached the buyer's bank yet?", {"refund": "re_3XyzP5"})
T("PostRefundsRefundCancel", "Stop the pending reversal re_3PendQ6 before it is processed", {"refund": "re_3PendQ6"})
T("GetRefunds|GetChargesChargeRefunds", "Show all money-back transactions issued this month")
T("PostRefundsRefund", "Tag the money-back re_3TagR7 with our support ticket number in metadata", {"refund": "re_3TagR7"})
T("PostTerminalReadersReaderRefundPayment", "Give back the 650 rupees to the shopper in person on device tmr_1RfS8 by tapping their card", {"reader": "tmr_1RfS8"})

# ---------------------------------------------------------------- chargebacks
T("GetDisputes", "Which chargebacks are open against us right now?")
T("GetDisputes", "how many chargebacks did we lose last quarter")
T("PostDisputesDispute", "Upload our shipping proof and the delivery receipt as evidence for chargeback dp_1QtT9", {"dispute": "dp_1QtT9"})
T("PostDisputesDispute", "submit our side of the story for dp_3SdU1, with the courier tracking number", {"dispute": "dp_3SdU1"})
T("PostDisputesDisputeClose", "We won't fight chargeback dp_2WxV2; accept the loss", {"dispute": "dp_2WxV2"})
T("GetDisputesDispute", "What reason did the bank give for chargeback dp_3EyW3?", {"dispute": "dp_3EyW3"})
T("GetChargesChargeDispute|GetDisputes", "Did the cardholder's bank open a reversal claim on ch_3ChbX4?", {"charge": "ch_3ChbX4"})
T("GetRadarEarlyFraudWarnings", "Have card networks flagged any of our sales as likely stolen-card use?")

# ---------------------------------------------------------------- our money: funds, sending to bank
T("GetBalance", "How much money do we have available right now, and how much is still pending?")
T("GetBalance", "can we afford to send out 5 lakh today? how much is ready to withdraw")
T("GetBalanceTransactions|GetBalanceHistory", "Export every movement of funds in our ledger for November, including fees")
T("GetBalanceTransactions|GetBalanceHistory", "why is our available amount lower than sales? show fees and holds line by line")
T("GetBalanceTransactionsId|GetBalanceHistoryId", "Break down the fee on ledger entry txn_1FeeY5", {"id": "txn_1FeeY5"})
T("PostBalanceSettings|PostAccountsAccount", "Change how often we get paid out to weekly, on Fridays")
T("GetBalanceSettings", "What is our current schedule for sending money to our bank, and do we keep a minimum reserve?")
T("PostPayouts", "Send 50,000 rupees from our available funds to our bank right now", {"amount": 5000000, "currency": "inr"})
T("PostPayouts", "withdraw today's earnings to the company bank")
T("GetPayouts", "When did money last land in our bank from Stripe, and how much?")
T("PostPayoutsPayoutCancel", "Stop po_1AbcZ6 from going out, the bank details are wrong", {"payout": "po_1AbcZ6"})
T("PostPayoutsPayoutCancel", "halt the bank withdrawal po_1HltA7 we just started", {"payout": "po_1HltA7"})
T("PostPayoutsPayoutReverse", "po_1SentB8 already went out to the wrong bank; pull it back", {"payout": "po_1SentB8"})
T("GetPayoutsPayout", "Why did po_1FailC9 bounce?", {"payout": "po_1FailC9"})
T("PostPayoutsPayout", "Add a memo 'Dec settlement' to po_1MemoD1", {"payout": "po_1MemoD1"})
T("PostTopups", "Add 1,00,000 rupees from our bank into Stripe so we can cover upcoming withdrawals", {"amount": 10000000, "currency": "inr"})
T("PostTopupsTopupCancel", "Stop the pending funding transfer tu_1CnE2 from our bank", {"topup": "tu_1CnE2"})
T("GetTopups", "Show the times we added funds from our bank to cover a negative amount")

# ---------------------------------------------------------------- recurring billing
T("PostSubscriptions|PostCustomersCustomerSubscriptions", "Sign client cus_9QrF up for the monthly Pro plan, price_ProM1")
T("PostSubscriptions|PostCustomersCustomerSubscriptions", "start a 14-day trial of the Team tier for cus_TrG3")
T("DeleteSubscriptionsSubscriptionExposedId|DeleteCustomersCustomerSubscriptionsSubscriptionExposedId",
  "End sub_1CanH4 immediately, the client churned")
T("PostSubscriptionsSubscriptionExposedId|DeleteSubscriptionsSubscriptionExposedId",
  "they want to stop being billed monthly; end sub_1StJ5 at the end of the current period")
T("PostSubscriptionsSubscriptionPause", "Put sub_1PzK6 on hold for two months while the client travels", {"subscription": "sub_1PzK6"})
T("PostSubscriptionsSubscriptionResume", "Restart billing for sub_1RsL7 which we had put on hold", {"subscription": "sub_1RsL7"})
T("PostSubscriptionsSubscriptionExposedId", "Move sub_1UpM8 from the Basic tier to the Pro tier starting next cycle",
  {"subscription_exposed_id": "sub_1UpM8"})
T("GetSubscriptionsSearch|GetSubscriptions", "Which recurring plans are past due right now?")
T("DeleteSubscriptionsSubscriptionExposedIdDiscount", "Take the 20% promo off sub_1DcN9", {"subscription_exposed_id": "sub_1DcN9"})
T("PostSubscriptionItems", "Add the analytics add-on to sub_1AddP1 as an extra line on the same bill", {"subscription": "sub_1AddP1"})
T("PostSubscriptionItemsItem", "Bump the seat count to 12 on si_SeatQ2", {"item": "si_SeatQ2"})
T("DeleteSubscriptionItemsItem", "Drop the analytics add-on si_1DrR3 from the client's plan", {"item": "si_1DrR3"})
T("GetSubscriptionItems", "Show the individual add-ons on sub_1LiS4", {"subscription": "sub_1LiS4"})
T("PostSubscriptionSchedules", "Set up a plan change that switches the client to annual billing on 1 March")
T("PostSubscriptionSchedulesScheduleRelease", "Detach the timeline from sub_sched_1RelT5 so the plan just continues as it is", {"schedule": "sub_sched_1RelT5"})
T("PostSubscriptionSchedulesScheduleCancel", "Abort the planned change sub_sched_1AbU6 and stop billing altogether", {"schedule": "sub_sched_1AbU6"})
T("GetSubscriptionSchedules", "Which plan changes are set to kick in next month?")
T("GetSubscriptionsSubscriptionExposedId", "When does the current period end for sub_1PerV7?", {"subscription_exposed_id": "sub_1PerV7"})

# ---------------------------------------------------------------- bills (invoices)
T("PostInvoices", "Draft a bill for client cus_InvW8 for the consulting work in November")
T("PostInvoicesInvoiceFinalize", "Lock in_1FinX9 so no more changes can be made and it gets a number", {"invoice": "in_1FinX9"})
T("PostInvoicesInvoiceSend", "Email in_1SndY1 to the client so they can settle it by bank transfer", {"invoice": "in_1SndY1"})
T("PostInvoicesInvoicePay", "Charge the client's saved card right now for in_1PyZ2 instead of waiting", {"invoice": "in_1PyZ2"})
T("PostInvoicesInvoiceVoid", "in_1VdA3 was issued by mistake; cancel it so nobody owes anything", {"invoice": "in_1VdA3"})
T("PostInvoicesInvoiceVoid", "kill finalised bill in_1KlB4, wrong amount, we'll issue a fresh one", {"invoice": "in_1KlB4"})
T("PostInvoicesInvoiceMarkUncollectible", "Write off in_1BadC5 as bad debt, we're never getting that money", {"invoice": "in_1BadC5"})
T("DeleteInvoicesInvoice", "Throw away the draft bill in_1DrD6, it was never sent", {"invoice": "in_1DrD6"})
T("GetInvoicesInvoice", "How much is still owed on in_1OwE7?", {"invoice": "in_1OwE7"})
T("GetInvoices|GetInvoicesSearch", "Which bills are overdue?")
T("GetInvoices|GetInvoicesSearch", "which bills went unpaid last month")
T("PostInvoicesCreatePreview", "Show what the client's next bill will look like if we upgrade them to Pro mid-cycle")
T("PostInvoiceitems", "Add a one-off 2,000 rupee setup fee to client cus_FeeF8's next bill")
T("PostInvoicesInvoiceAddLines", "Append three new charges to draft bill in_1AlG9")
T("GetInvoicesInvoiceLines", "List each charge that makes up in_1LsH1", {"invoice": "in_1LsH1"})
T("PostInvoicesInvoiceAttachPayment", "Link the bank transfer we already received, pi_3WireJ2, to bill in_1AtK3", {"invoice": "in_1AtK3"})
T("GetInvoicePayments", "Show how bill in_1SplL4 was settled across multiple partial transfers")
T("PostInvoicesInvoice", "Change the due date on draft bill in_1DueM5 to 30 days out", {"invoice": "in_1DueM5"})
T("PostInvoicesInvoiceLinesLineItemId", "Fix the quantity on row il_1RowN6 of bill in_1QtyP7",
  {"invoice": "in_1QtyP7", "line_item_id": "il_1RowN6"})
T("GetInvoiceitems", "Show pending one-off fees that haven't been put on a bill yet")
T("DeleteInvoiceitemsInvoiceitem", "Remove the pending one-off fee ii_1RmQ8 before the next bill goes out", {"invoiceitem": "ii_1RmQ8"})
T("GetInvoiceRenderingTemplates", "Which branded bill layouts have we designed?")
T("PostInvoiceRenderingTemplatesTemplateArchive", "Retire branded bill layout inrtmpl_1OldR9", {"template": "inrtmpl_1OldR9"})
T("PostCreditNotes", "Reduce the amount owed on in_1CnS1 by 500 rupees because of a late delivery", {"invoice": "in_1CnS1"})
T("PostCreditNotesIdVoid", "Undo the bill adjustment cn_1VdT2 we issued by mistake", {"id": "cn_1VdT2"})
T("GetCreditNotesPreview", "Before issuing it, show me what a 300 rupee reduction on in_1PvU3 would look like")
T("GetCreditNotes", "List the adjustments we've issued against bills this quarter")

# ---------------------------------------------------------------- catalogue, rates, deals
T("PostProducts", "Add 'Gold Membership' to our catalogue", {"name": "Gold Membership"})
T("PostProducts", "we're launching a new thing called Team Workspace, put it in the catalogue", {"name": "Team Workspace"})
T("PostPrices", "Set a 999 rupees per month rate for prod_GoldV4", {"currency": "inr"})
T("PostPrices", "add a 4,999 rupees per year option for prod_YrW5", {"currency": "inr"})
T("PostPricesPrice", "Retire the old annual rate price_OldX6 so new shoppers can't pick it", {"price": "price_OldX6"})
T("GetPricesPrice", "What is the billing interval on price_1IntY7?", {"price": "price_1IntY7"})
T("GetPrices|GetPricesSearch", "List all the rates we charge for the Gold tier")
T("PostPrices|PostPlans", "Create a yearly 9,999 rupee recurring rate", {"currency": "inr"})
T("PostProductsId", "Rename prod_RenZ8 to 'Gold Plus' and update its picture", {"id": "prod_RenZ8"})
T("DeleteProductsId", "Remove prod_DelA9 from our catalogue entirely", {"id": "prod_DelA9"})
T("GetProductsId", "Show the catalogue entry prod_ShB1 with its images and description", {"id": "prod_ShB1"})
T("GetProducts|GetProductsSearch", "List everything we sell")
T("GetProductsSearch|GetProducts", "Find the catalogue entries whose name contains 'yoga'")
T("PostCoupons", "Create a 20% off deal that lasts three months")
T("PostCoupons", "Set up a flat 200 rupees off deal for first orders")
T("DeleteCouponsCoupon", "Get rid of the BLACKFRIDAY deal, it shouldn't be usable anymore", {"coupon": "BLACKFRIDAY"})
T("GetCouponsCoupon", "How many times has the WELCOME10 deal been redeemed?", {"coupon": "WELCOME10"})
T("PostPromotionCodes", "Make a shareable voucher string DIWALI20 that customers type at checkout to get our existing 20% off deal")
T("PostPromotionCodesPromotionCode", "Deactivate voucher promo_1OldC2", {"promotion_code": "promo_1OldC2"})
T("GetPromotionCodes|GetCoupons", "Which discount vouchers are live right now?")
T("PostShippingRates", "Add a 99 rupee express delivery option that customers can pick at checkout", {"display_name": "Express"})
T("PostShippingRatesShippingRateToken", "Deactivate the 99 rupee express delivery option shr_1ExD3", {"shipping_rate_token": "shr_1ExD3"})
T("PostProductCatalogTrialOffers", "Let new subscribers use it free for 14 days before the 499 rupees monthly rate kicks in")
T("PostEntitlementsFeatures", "Define a new capability 'advanced_reports' that paying tiers can unlock",
  {"lookup_key": "advanced_reports", "name": "advanced_reports"})
T("GetEntitlementsActiveEntitlements", "Which unlocked perks does client cus_EntE4 have access to right now?")
T("PostProductsProductFeatures", "Grant the 'advanced reports' perk to everyone on prod_ProF5")

# ---------------------------------------------------------------- hosted pages and links
T("PostCheckoutSessions", "Give me a hosted page URL where the shopper can enter card details and buy two T-shirts")
T("PostCheckoutSessions", "I need a one-time URL to collect 3,500 rupees for a workshop seat")
T("PostCheckoutSessionsSessionExpire", "Kill the hosted order page cs_test_a1G6 so it can't be used anymore", {"session": "cs_test_a1G6"})
T("GetCheckoutSessionsSessionLineItems", "What did the buyer put in their cart on cs_test_b2H7?", {"session": "cs_test_b2H7"})
T("GetCheckoutSessionsSession", "Did the shopper finish the hosted order page cs_test_c3J8?", {"session": "cs_test_c3J8"})
T("GetCheckoutSessions", "Show all hosted order pages created today and whether they were completed")
T("PostPaymentLinks", "Make a shareable URL I can post on Instagram so people can buy our 499 rupee tote bag")
T("PostPaymentLinks", "a reusable buy button URL for our ebook that never expires")
T("PostPaymentLinksPaymentLink", "Turn off the shareable buy URL plink_1OffK9, we're out of stock", {"payment_link": "plink_1OffK9"})
T("GetPaymentLinks", "List all the shareable buy URLs we've made")
T("GetPaymentLinksPaymentLinkLineItems", "What's being sold through buy URL plink_1LiL1?", {"payment_link": "plink_1LiL1"})
T("PostBillingPortalSessions", "Send the client to a self-serve page where they can update their card and download past receipts")
T("PostBillingPortalSessions", "let the user manage their own plan from a Stripe-hosted page")
T("PostBillingPortalConfigurations|PostBillingPortalConfigurationsConfiguration",
  "Let clients switch plans themselves from the self-serve page, but not cancel")

# ---------------------------------------------------------------- saved cards and wallets
T("PostSetupIntents", "Save a shopper's card now so we can bill it later without them present")
T("PostSetupIntents", "collect bank details for future direct debits without charging anything now")
T("PostSetupIntentsIntentCancel", "The shopper closed the save-card form; abandon seti_1AbM2", {"intent": "seti_1AbM2"})
T("PostSetupIntentsIntentConfirm", "The shopper filled the save-card form for seti_1CfN3; submit it now", {"intent": "seti_1CfN3"})
T("GetSetupIntentsIntent", "Did the card save for seti_1StP4 succeed?", {"intent": "seti_1StP4"})
T("GetSetupAttempts", "Show every try at saving the card for seti_1TrQ5, including failures", {"setup_intent": "seti_1TrQ5"})
T("PostPaymentMethodsPaymentMethodAttach", "Link card pm_1AttR6 to client cus_AtS7 so it can be reused", {"payment_method": "pm_1AttR6"})
T("PostPaymentMethodsPaymentMethodDetach", "Remove the saved card pm_1DetT8 from whoever it belongs to", {"payment_method": "pm_1DetT8"})
T("GetPaymentMethodsPaymentMethod", "When does card pm_1ExpU9 expire?", {"payment_method": "pm_1ExpU9"})
T("PostPaymentMethodDomains|PostApplePayDomains", "Register shop.example.com so the phone-wallet buttons show up at checkout on that site",
  {"domain_name": "shop.example.com"})
T("PostPaymentMethodConfigurations|PostPaymentMethodConfigurationsConfiguration", "Turn on UPI and turn off Klarna for our checkout")
T("PostEphemeralKeys", "Our mobile app needs a temporary secret to access a shopper's saved cards directly")
T("PostTokens", "Turn a raw bank account number into a single-use reference so our server never stores it")
T("PostForwardingRequests", "Send a stored card's details securely to our travel partner's booking API")
T("GetMandatesMandate", "Show the direct-debit authorisation document a buyer agreed to")

# ---------------------------------------------------------------- marketplace sellers (Connect)
T("PostAccounts", "Onboard a new seller onto our marketplace as an Express user")
T("PostAccounts", "create a Custom connected merchant for a restaurant joining our platform")
T("PostAccountLinks", "Generate the onboarding URL for seller acct_1OnbV1 to finish KYC",
  {"account": "acct_1OnbV1", "type": "account_onboarding"})
T("PostAccountLinks", "seller acct_1ReW2 left KYC halfway, send them a fresh URL to resume",
  {"account": "acct_1ReW2", "type": "account_onboarding"})
T("PostAccountsAccountLoginLinks", "Give seller acct_1LgX3 a one-click URL into their Express dashboard", {"account": "acct_1LgX3"})
T("GetAccountsAccount", "Is seller acct_1KsY4 allowed to receive money yet, or is verification incomplete?", {"account": "acct_1KsY4"})
T("DeleteAccountsAccount", "Close and remove seller acct_1RmZ5 from our platform", {"account": "acct_1RmZ5"})
T("PostAccountsAccountReject", "Block seller acct_1FrA6, we found fraud", {"account": "acct_1FrA6", "reason": "fraud"})
T("PostAccountsAccountUnreject", "We blocked seller acct_1UnB7 by mistake; restore them", {"account": "acct_1UnB7"})
T("GetAccounts", "List every seller on our marketplace")
T("PostAccountsAccountExternalAccounts|PostAccountsAccountBankAccounts",
  "Add a new destination where seller acct_1BkC8's earnings should be deposited, IFSC HDFC0001234")
T("DeleteAccountsAccountExternalAccountsId|DeleteAccountsAccountBankAccountsId",
  "Remove the old deposit destination ba_1OldD9 from seller acct_1OlE1", {"account": "acct_1OlE1", "id": "ba_1OldD9"})
T("GetAccountsAccountPersons|GetAccountsAccountPeople", "Who are the directors and owners we have on file for seller acct_1OwF2?",
  {"account": "acct_1OwF2"})
T("PostAccountsAccountPersons|PostAccountsAccountPeople", "Add the company's CFO as a representative for seller acct_1CfG3",
  {"account": "acct_1CfG3"})
T("GetAccountsAccountCapabilities", "Which payment methods is seller acct_1CpH4 enabled for?", {"account": "acct_1CpH4"})
T("PostAccountsAccountCapabilitiesCapability", "Request card acceptance for seller acct_1CapJ5",
  {"account": "acct_1CapJ5", "capability": "card_payments"})
T("PostAccountSessions", "Embed the onboarding widget for seller acct_1EmK6 directly inside our app")
T("GetAccount", "Show our own platform's business profile and settings")
T("PostAccountsAccount", "Update seller acct_1UpL7's support phone number", {"account": "acct_1UpL7"})
T("PostTransfers", "Move 8,000 rupees of the order proceeds to seller acct_1TrM8",
  {"currency": "inr", "destination": "acct_1TrM8"})
T("PostTransfers", "split the 1,000 rupee order: send 850 to the restaurant acct_1RsN9", {"currency": "inr", "destination": "acct_1RsN9"})
T("PostTransfersIdReversals", "Claw back the 8,000 rupees we sent with tr_1ClP1, the order was returned", {"id": "tr_1ClP1"})
T("GetTransfers", "Show all money we've moved to sellers this week")
T("GetTransfersTransfer", "Which order did tr_1WhQ2 pay the seller for?", {"transfer": "tr_1WhQ2"})
T("GetTransfersIdReversals", "Show all claw-backs on tr_1RvR3", {"id": "tr_1RvR3"})
T("PostApplicationFeesIdRefunds|PostApplicationFeesIdRefund", "Return our platform commission fee_1CmS4 to the seller", {"id": "fee_1CmS4"})
T("GetApplicationFees", "How much commission has our marketplace earned this month?")

# ---------------------------------------------------------------- notifications, logs, files
T("PostWebhookEndpoints", "Notify https://api.example.com/hooks whenever a charge succeeds",
  {"url": "https://api.example.com/hooks", "enabled_events": ["charge.succeeded"]})
T("PostWebhookEndpointsWebhookEndpoint", "Also send chargeback notifications to we_1AddT5", {"webhook_endpoint": "we_1AddT5"})
T("DeleteWebhookEndpointsWebhookEndpoint", "Stop sending event notifications to we_1OldU6", {"webhook_endpoint": "we_1OldU6"})
T("GetWebhookEndpoints", "Which URLs are we sending event notifications to?")
T("GetEvents", "What changed on our Stripe side in the last hour? every notification")
T("GetEvents", "pull the log of everything that happened to sub_1LogV7 today")
T("GetEventsId", "Show me the full payload of notification evt_1AbW8", {"id": "evt_1AbW8"})
T("PostFiles", "Upload this PDF of the delivery receipt so I can use it later as chargeback evidence")
T("PostFileLinks", "Make a public download URL for the uploaded document file_1DlX9", {"file": "file_1DlX9"})
T("GetFiles", "List the documents we've uploaded as chargeback evidence")

# ---------------------------------------------------------------- fraud
T("PostRadarValueListItems", "Add the email scammer@example.com to our blocklist rsl_1BlY1",
  {"value": "scammer@example.com", "value_list": "rsl_1BlY1"})
T("PostRadarValueLists", "Create a new blocklist of suspicious email domains")
T("DeleteRadarValueListItemsItem", "Unblock the email that is entry rsli_1UbZ2 on our blocklist", {"item": "rsli_1UbZ2"})
T("GetRadarValueLists", "Show all our blocklists and allowlists")
T("PostReviewsReviewApprove", "The held order prv_1OkA3 looks legit; let it through", {"review": "prv_1OkA3"})
T("GetReviews", "Which flagged orders are waiting for someone on our team to look at?")
T("GetReviewsReview", "Why was order prv_1WhyB4 held for a manual check?", {"review": "prv_1WhyB4"})

# ---------------------------------------------------------------- sales levies (tax)
T("PostTaxCalculations", "Work out how much GST to add to a 1,200 rupee order shipping to Bengaluru")
T("PostTaxCalculations", "before checkout, figure out the sales levy on a $80 order going to Austin, Texas")
T("PostTaxRegistrations", "We've registered for VAT in Germany from January; start collecting there")
T("GetTaxRegistrations", "In which countries are we set up to collect sales levies?")
T("PostTaxRates", "Add an 18% GST levy, not included in the listed amount",
  {"display_name": "GST", "inclusive": False, "percentage": 18})
T("PostTaxRatesTaxRate", "Deactivate the old 12% levy txr_1OldC5", {"tax_rate": "txr_1OldC5"})
T("GetTaxCodes", "Which product categories can I assign for sales-levy purposes, e.g. digital goods?")
T("PostTaxTransactionsCreateReversal", "The order was returned; undo the levy record we filed for it")
T("PostTaxTransactionsCreateFromCalculation", "The order was paid; commit calc taxcalc_1CmD6 as a filed levy record with reference order-881",
  {"calculation": "taxcalc_1CmD6", "reference": "order-881"})
T("GetTaxSettings", "What head-office address and default behaviour have we configured for levy collection?")
T("PostTaxSettings", "Set our head office address in Mumbai as the origin for levy calculations")
T("PostTaxIds", "Store our own platform's GSTIN 29AAAAA0000A1Z5", {"type": "in_gst", "value": "29AAAAA0000A1Z5"})

# ---------------------------------------------------------------- company spend cards (Issuing)
T("PostIssuingCards", "Give our employee ich_1EmE7 a virtual spending instrument in INR for travel expenses")
T("PostIssuingCards", "physical company plastic for the sales team lead, shipped to the office")
T("PostIssuingCardsCard", "Freeze employee spending instrument ic_1FzF8, they reported it lost", {"card": "ic_1FzF8"})
T("PostIssuingCardholders", "Register Anita Desai as a new employee allowed to spend company money, address in Bengaluru")
T("PostIssuingCardholdersCardholder", "Update the phone number for staff spender ich_1PhG9", {"cardholder": "ich_1PhG9"})
T("PostIssuingAuthorizationsAuthorizationApprove", "Allow the pending purchase iauth_1OkH1 made with our company spend instrument",
  {"authorization": "iauth_1OkH1"})
T("PostIssuingAuthorizationsAuthorizationDecline", "Reject the pending company-spend purchase iauth_1NoJ2 at the casino",
  {"authorization": "iauth_1NoJ2"})
T("GetIssuingAuthorizations", "Show purchases on company spend instruments that are waiting for a yes or no")
T("GetIssuingTransactions", "List everything our employees spent with company plastic last month")
T("GetIssuingCards", "List all company spending instruments we've handed out to staff")
T("PostIssuingDisputes", "Our employee was charged twice by a vendor on company plastic; raise a complaint with the network")
T("PostIssuingDisputesDisputeSubmit", "Send complaint idp_1SbK3 to the network now that evidence is attached", {"dispute": "idp_1SbK3"})

# ---------------------------------------------------------------- in-store devices (Terminal)
T("PostTerminalReaders", "Pair the new countertop device with code simulated-wpe at our Indiranagar store",
  {"registration_code": "simulated-wpe"})
T("PostTerminalReaders", "we unboxed a new card machine for the cafe; hook it up to our Stripe")
T("PostTerminalLocations", "Add our new Koramangala store as a physical place where in-person devices live")
T("PostTerminalLocationsLocation", "Update the address of in-store site tml_1AdL4", {"location": "tml_1AdL4"})
T("PostTerminalConnectionTokens", "Our POS app needs a short-lived credential to talk to the in-store card device SDK")
T("PostTerminalReadersReaderProcessPaymentIntent|PostTerminalReadersReaderCollectPaymentMethod",
  "Push the 650 rupee sale pi_3PosM5 to the countertop device tmr_1CtN6 so the shopper can tap their card",
  {"reader": "tmr_1CtN6", "payment_intent": "pi_3PosM5"})
T("PostTerminalReadersReaderCancelAction", "Clear whatever is currently showing on device tmr_1ClP7, the shopper walked away", {"reader": "tmr_1ClP7"})
T("PostTerminalReadersReaderSetReaderDisplay", "Show the cart total and items on the screen of device tmr_1ScQ8 before they tap",
  {"reader": "tmr_1ScQ8", "type": "cart"})
T("GetTerminalReaders", "Which in-store devices are online at the moment?")
T("DeleteTerminalReadersReader", "Unregister device tmr_1RmR9, it was stolen", {"reader": "tmr_1RmR9"})
T("PostTerminalReadersReaderCollectInputs", "Ask the shopper to sign and enter their email on device tmr_1InS1")
T("PostTerminalConfigurations|PostTerminalConfigurationsConfiguration", "Set the tipping options 10/15/20% for all our in-store devices")

# ---------------------------------------------------------------- identity checks
T("PostIdentityVerificationSessions", "Ask a new seller to upload their PAN card and a selfie so we can confirm who they are")
T("PostIdentityVerificationSessions", "KYC: check this user's passport against a live selfie")
T("PostIdentityVerificationSessionsSessionRedact", "Delete the ID document images and selfie collected in vs_1DelT2 for privacy",
  {"session": "vs_1DelT2"})
T("PostIdentityVerificationSessionsSessionCancel", "Abort the ID check vs_1AbU3, the seller withdrew", {"session": "vs_1AbU3"})
T("GetIdentityVerificationReportsReport", "Did the document check vr_1ChkV4 pass?", {"report": "vr_1ChkV4"})
T("GetIdentityVerificationSessions", "List all ID checks still waiting for the user to submit documents")

# ---------------------------------------------------------------- usage-based billing
T("PostBillingMeterEvents", "Record that client cus_ApiW5 made 120 API calls just now, for usage pricing")
T("PostBillingMeters", "Define a new usage measure that sums up tokens processed per client")
T("GetBillingMeters", "Which usage measures have we defined?")
T("PostBillingMetersIdDeactivate", "Stop accepting usage records for measure mtr_1OffX6", {"id": "mtr_1OffX6"})
T("GetBillingMetersIdEventSummaries", "How many API calls did client cus_UsY7 rack up on measure mtr_1SumZ8 last week?")
T("PostBillingMeterEventAdjustments", "We double-counted yesterday's usage record for cus_DblA9; cancel it")
T("PostBillingAlerts", "Warn me when a client's usage goes over 10,000 calls in a period")
T("PostBillingCreditGrants", "Give client cus_PrB1 5,000 rupees of prepaid usage that expires in 90 days")
T("GetBillingCreditBalanceSummary", "How much prepaid usage does client cus_CbC2 have left?")
T("PostBillingCreditGrantsIdVoid", "Revoke the prepaid allowance credgr_1VdD3 we gave by mistake", {"id": "credgr_1VdD3"})

# ---------------------------------------------------------------- stored-funds wallets (Treasury)
T("PostTreasuryOutboundPayments", "Pay a vendor $400 from our stored-funds wallet fa_1AbE4 to their bank")
T("PostTreasuryFinancialAccounts", "Open a new US-dollar holding wallet for our platform's working capital",
  {"supported_currencies": ["usd"]})
T("PostTreasuryInboundTransfers", "Pull $2,000 from our linked bank into wallet fa_1InF5")
T("PostTreasuryOutboundTransfers", "Move $1,000 from wallet fa_1OutG6 to our own company bank")
T("GetTreasuryReceivedCredits", "Show incoming wires and ACH deposits that hit wallet fa_1RcH7", {"financial_account": "fa_1RcH7"})
T("PostTreasuryFinancialAccountsFinancialAccountClose", "Shut down wallet fa_1ClJ8 permanently", {"financial_account": "fa_1ClJ8"})
T("PostTreasuryOutboundPaymentsIdCancel", "Stop the vendor disbursement obp_1CnK9 before it's sent", {"id": "obp_1CnK9"})
T("GetTreasuryTransactions", "Show every movement in and out of stored-funds wallet fa_1TxL1", {"financial_account": "fa_1TxL1"})
T("PostTreasuryFinancialAccountsFinancialAccountFeatures", "Enable ACH sending on wallet fa_1FtM2", {"financial_account": "fa_1FtM2"})
T("PostTreasuryDebitReversals", "Contest the unauthorised ACH pull rd_1UrN3 from our wallet", {"received_debit": "rd_1UrN3"})

# ---------------------------------------------------------------- reports, analytics, misc
T("PostReportingReportRuns", "Generate a downloadable CSV of all November fee activity reconciled to bank withdrawals")
T("GetReportingReportTypes", "Which kinds of downloadable financial statements are available to me?")
T("GetReportingReportRunsReportRun", "Is the statement I requested, frr_1AbP4, ready to download?", {"report_run": "frr_1AbP4"})
T("GetSigmaScheduledQueryRuns", "Show results of our saved SQL analytics that execute every night")
T("PostQuotes", "Prepare a price proposal for client cus_QpQ5 with 50 seats at the enterprise rate")
T("PostQuotes", "the sales team needs a formal offer document for a 3-year deal with Acme")
T("PostQuotesQuoteAccept", "The client signed off on proposal qt_1OkR6; turn it into an active plan", {"quote": "qt_1OkR6"})
T("GetQuotesQuotePdf", "Download proposal qt_1DlS7 as a document I can email", {"quote": "qt_1DlS7"})
T("GetExchangeRates|GetExchangeRatesRateId", "What FX conversion from USD to INR is Stripe using today?")
T("GetCountrySpecs|GetCountrySpecsCountry", "What currencies and payment methods can a seller based in Singapore accept?")
T("PostTestHelpersTestClocksTestClockAdvance", "In the sandbox, fast-forward simulated time on clock_1FfT8 by one month to see the renewal")
T("PostTestHelpersTestClocks", "Create a sandbox time simulator frozen at 1 Jan 2027 to try out renewals")
T("PostTestHelpersTerminalReadersReaderPresentPaymentMethod", "In the sandbox, simulate a shopper tapping a card on device tmr_1SimU9",
  {"reader": "tmr_1SimU9"})
T("PostTestHelpersIssuingAuthorizations", "Simulate a staff member buying coffee with company plastic ic_1SimV1 in the sandbox",
  {"card": "ic_1SimV1"})
T("PostTestHelpersRefundsRefundExpire", "In sandbox, make pending money-back re_1ExpW2 time out", {"refund": "re_1ExpW2"})
T("PostTestHelpersIssuingCardsCardShippingDeliver", "In sandbox, mark physical company plastic ic_1DlvX3 as having arrived at the employee", {"card": "ic_1DlvX3"})
T("PostClimateOrders", "Buy 2 tonnes of carbon removal for our sustainability pledge")
T("GetClimateProducts", "Which carbon-removal offerings can we purchase, and at what price per tonne?")
T("PostClimateOrdersOrderCancel", "Call off our carbon-removal purchase climorder_1CnY4", {"order": "climorder_1CnY4"})
T("GetClimateSuppliers", "Which companies actually do the carbon removal we buy?")
T("PostAppsSecrets", "Store an API credential for our Stripe dashboard extension so it can use it later")
T("PostFinancialConnectionsSessions|PostLinkAccountSessions", "Let a buyer connect their bank login so we can read their balance before debiting")
T("PostFinancialConnectionsAccountsAccountRefresh|PostLinkedAccountsAccountRefresh",
  "Get the latest balance from the bank the buyer connected, fca_1RfZ5", {"account": "fca_1RfZ5", "features": ["balance"]})
T("PostFinancialConnectionsAccountsAccountDisconnect|PostLinkedAccountsAccountDisconnect",
  "The buyer asked us to stop reading their bank data, fca_1DcA6", {"account": "fca_1DcA6"})
T("GetFinancialConnectionsTransactions", "Show the last 90 days of bank statement lines from the buyer's linked bank fca_1TxB7",
  {"account": "fca_1TxB7"})
T("PostPaymentRecordsReportPayment", "Log a sale we collected through another processor so it shows up in our Stripe history")

# ---------------------------------------------------------------- multi-step requests (gold = the main change)
T("PostRefunds|PostChargesChargeRefunds|PostChargesChargeRefund",
  "Give the money back for the most recent order from rahul@example.com",
  steps="GetCustomersSearch|GetCustomers > GetCharges|GetPaymentIntents|GetChargesSearch > PostRefunds|PostChargesChargeRefunds|PostChargesChargeRefund")
T("DeleteCustomersCustomer", "End every recurring plan for client cus_MxC8 and then erase them from our records",
  steps="GetSubscriptions|GetCustomersCustomerSubscriptions > DeleteSubscriptionsSubscriptionExposedId|DeleteCustomersCustomerSubscriptionsSubscriptionExposedId > DeleteCustomersCustomer")
T("PostDisputesDispute", "Find the chargeback on ch_3DpD9 and submit our shipping proof",
  steps="GetChargesChargeDispute|GetDisputes > PostDisputesDispute")
T("PostPayouts", "Withdraw whatever is available right now to our bank", steps="GetBalance > PostPayouts")
T("PostDisputesDispute", "Upload the courier receipt and attach it as evidence to chargeback dp_EvE1",
  steps="PostFiles > PostDisputesDispute")
T("PostPaymentLinks", "Create the Gold tier at 999 rupees a month and give me a shareable buy URL for it",
  steps="PostProducts > PostPrices > PostPaymentLinks")
T("PostAccountLinks", "Onboard the bakery as a new marketplace seller and send them the KYC URL",
  steps="PostAccounts > PostAccountLinks")
T("PostInvoicesInvoiceMarkUncollectible", "Find all bills overdue by more than 60 days and write them off as bad debt",
  steps="GetInvoices|GetInvoicesSearch > PostInvoicesInvoiceMarkUncollectible")
T("PostSubscriptionsSubscriptionPause", "Put every active plan of client cus_PsF2 on hold",
  steps="GetSubscriptions|GetCustomersCustomerSubscriptions > PostSubscriptionsSubscriptionPause")
T("PostCustomersCustomerBalanceTransactions",
  "Move client cus_UpG3 from monthly to annual and give them the unused part of this month as store credit",
  steps="PostSubscriptionsSubscriptionExposedId > PostCustomersCustomerBalanceTransactions")
T("PostTransfersIdReversals", "The marketplace order was returned: give the buyer their money and pull the seller's share back",
  steps="PostRefunds|PostChargesChargeRefunds > PostTransfersIdReversals")
T("PostInvoicesInvoiceSend", "Bill cus_BlH4 for 10 hours of consulting at 3,000 rupees an hour and email it to them",
  steps="PostInvoiceitems|PostInvoices > PostInvoicesInvoiceFinalize > PostInvoicesInvoiceSend")
T("PostRadarValueListItems", "This email keeps placing stolen-card orders: block it and refuse its pending order",
  steps="PostRadarValueListItems > PostPaymentIntentsIntentCancel")
T("PostPaymentMethodsPaymentMethodDetach", "Remove every saved card of client cus_CdJ5 that expires this year",
  steps="GetCustomersCustomerPaymentMethods > PostPaymentMethodsPaymentMethodDetach")
T("PostTerminalReadersReaderProcessPaymentIntent|PostTerminalReadersReaderCollectPaymentMethod",
  "Ring up a 450 rupee coffee order and push it to the counter device tmr_1CfK6",
  steps="PostPaymentIntents > PostTerminalReadersReaderProcessPaymentIntent|PostTerminalReadersReaderCollectPaymentMethod")
T("PostIssuingCardsCard", "Our employee Anita left the company; freeze all her company spend instruments",
  steps="GetIssuingCardholders > GetIssuingCards > PostIssuingCardsCard")
T("PostCreditNotes", "The client was overbilled by 1,000 rupees on their last bill; fix it with an adjustment",
  steps="GetInvoices|GetInvoicesSearch > PostCreditNotes")
T("PostSubscriptions|PostCustomersCustomerSubscriptions", "Sign up the new client Meera (meera@example.com) for the Team tier",
  steps="PostCustomers > PostSubscriptions|PostCustomersCustomerSubscriptions")
T("PostWebhookEndpointsWebhookEndpoint", "Check which URL gets our notifications and add chargeback events to it",
  steps="GetWebhookEndpoints > PostWebhookEndpointsWebhookEndpoint")
T("PostPayoutsPayoutCancel", "The latest withdrawal to our bank looks wrong: find it and stop it",
  steps="GetPayouts > PostPayoutsPayoutCancel")


def split_of(i: int) -> str:
    """Held-out is a fixed hash of the id, not a choice: about one in three tasks."""
    return "heldout" if int(hashlib.sha1(f"t{i:03d}".encode()).hexdigest(), 16) % 3 == 0 else "dev"


def build() -> list:
    out = []
    for i, r in enumerate(R, 1):
        tags = []
        if len(r["gold"]) > 1:
            tags.append("ambiguous")
        steps = [s.strip().split("|") for s in r["steps"].split(">")] if r["steps"] else None
        if steps:
            tags.append("multi_step")
        row = {"id": f"t{i:03d}", "split": split_of(i), "text": r["text"], "gold": r["gold"], "tags": tags}
        if r["args"] is not None:
            row["args"] = r["args"]
        if steps:
            row["steps"] = [[x.strip() for x in s] for s in steps]
        out.append(row)
    return out


if __name__ == "__main__":
    rows = build()
    path = Path(__file__).with_name("tasks.jsonl")
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(len(rows), "tasks,", sum(r["split"] == "heldout" for r in rows), "held out ->", path)
