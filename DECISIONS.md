# Decisions

This document records the product and engineering choices behind the PayWallet
support answerer. The code implements these decisions; the interview should be
able to walk them without surprises.

---

## 1. Deterministic retrieval / no LLM in Part 1

**Decision:** Classify intent with explicit rules, then bind each answerable
intent to a single approved knowledge article (or to an allowlisted safe field).
No LLM is called at runtime.

**Alternatives considered:**
- Embeddings + nearest-neighbor over `knowledge.md`
- LLM with retrieval-augmented generation (RAG) and a system prompt
- LLM-as-judge for confidence after a draft answer

**Why:** The corpus is six short articles. The grading criteria are grounding,
refusal, and escalation — not model quality. A deterministic path makes every
answer-vs-escalate branch testable and reviewable. An LLM would add cost,
non-determinism, and a larger attack surface without proving better judgment
on this dataset.

**Trade-offs:** Brittle to novel phrasings; Urdu/other languages need explicit
cues. Acceptable here; a production system would add a classifier later.

**Deferred:** Semantic retrieval, multilingual models, conversation memory.

---

## 2. Confidence strategy: answer only on bound intents

**Decision:** The bot answers only when:
1. Intent maps to an approved article (`INTENT_TO_ARTICLE`), or
2. Intent is a safe account lookup (`balance`) and the field exists.

Anything else is `refuse` or `escalate`. There is no “best-effort” paraphrase
of nearby articles.

**Alternatives considered:**
- Soft score thresholds (e.g. answer if similarity > 0.7)
- Always draft an answer, then filter with a safety model

**Why:** Soft thresholds hide product decisions in magic numbers. Binding
intent → article makes the allowlist obvious. If we cannot name the source
article or safe field, we should not speak.

**Trade-offs:** Some answerable paraphrases will escalate. Prefer false
escalation over false policy.

---

## 3. No approved answer → refuse (with handoff), do not invent

**Decision:** Questions with no help-center coverage (interest rates, crypto,
unrecognized topics) get a short refusal and an offer to connect to a human.
The bot never invents fees, timelines, product features, or remediation steps.

**Alternatives considered:**
- Silent ignore
- Generic “I don’t know” without escalation path
- Search the open web / invent from general finance knowledge

**Why:** The materials state the help center is the *only* policy the bot may
state. Inventing product facts is the failure mode this exercise targets.
A clear handoff is better UX than a dead end.

**Applied to sample questions:**
- “interest rate on the savings account” → `REFUSE` / out of scope
- “crypto trading” → `REFUSE` / out of scope

---

## 4. Restricted data handling

**Decision:**
- Customer JSON is split into `safe` and `restricted`.
- The answerer may only read customer data through `CustomerStore.safe_fields()`,
  which allowlists publishable keys.
- Requests for CNIC / full card number / IBAN (and close aliases) classify as
  `RESTRICTED_DATA` and are refused.
- Before returning any reply, assert that no restricted *values* appear in the
  message (defense in depth).

**Alternatives considered:**
- Rely on the prompt / response templates alone
- Redact after generation
- Return masked PAN as a “helpful” compromise

**Why:** Masked PAN is still sensitive payment data and the materials mark
`pan` as restricted. Post-hoc redaction is a footgun. The store API makes the
safe/restricted split a hard boundary, not a convention.

**Trade-offs:** Even the authenticated customer cannot get CNIC/PAN/IBAN from
this channel. That is intentional for a chat bot; those belong in-app or with
a verified agent.

---

## 5. Escalation rules

**Decision:** Escalate (do not fully resolve) when:

| Condition | Reason code | Sample |
|-----------|-------------|--------|
| Customer id unknown | `unknown_customer` | `cust_999` |
| Account anomaly visible, no approved policy | `account_anomaly_without_approved_policy` | duplicate Netflix |
| Account/KYC/card state needs human judgment | `restricted_account_needs_human` | cust_003 locked out |
| Intent unknown / low confidence | `low_confidence` | unrelated questions |
| Restricted field requested | `restricted_field_request` (outcome: refuse) | CNIC/PAN |
| No approved knowledge / out of scope | `no_approved_knowledge` (outcome: refuse) | interest, crypto |

`REFUSE` vs `ESCALATE`: refuse when the bot must not fulfill the request
(secrets, out-of-scope product claims). Escalate when the customer likely needs
a human to *act* on an account situation the bot can see but cannot resolve.

**Why this split:** Mixing “I won’t tell you that” with “a human must help you”
muddies metrics and UX. Both offer a human path; the outcome label differs.

---

## 6. Ambiguities in the materials

### 6a. Duplicate Netflix charge (cust_002)

Safe transactions include a line marked `(duplicate?)`. There is **no**
approved dispute / chargeback / refund-for-duplicate article.

**Decision:** Acknowledge the recent transactions (safe data) and escalate.
Do not promise a refund, invent an investigation SLA, or reuse the “refund
timeline” article (that article is about merchant-processed refunds, not
PayWallet reversing a duplicate send).

### 6b. Restricted account (cust_003)

Safe fields show `accountStatus=restricted`, `cardStatus=blocked`,
`kyc=pending`. No article explains what “restricted” means or how to fix KYC.

**Decision:** Share those three safe status facts so the customer knows we see
the problem; escalate for remediation. Do not invent document-upload steps or
timelines (avoid borrowing “7–10 working days” from account deletion).

### 6c. Tap to pay + frozen card (cust_002)

Approved content: tap to pay is physical-card only, not virtual. Account data
does not say whether Hamza’s card is physical or virtual. Card status is
`frozen`.

**Decision:** Answer the approved tap-to-pay policy. Also mention the card is
frozen (safe, directly relevant to “can I use tap to pay”). Do **not** claim
the customer’s card is physical or virtual.

### 6d. Urdu question (“mera card freeze kaise karun?”)

**Decision:** Treat as `FREEZE_CARD` via explicit roman-Urdu cues and answer
with the approved English article. Full i18n is out of scope; intent matching
for the provided sample is enough to show the decision.

### 6e. Card declined article unused by questions.txt

**Decision:** Still wire intent → article so the knowledge surface is complete,
even though the sample file does not exercise it. Tests focus on the behaviors
the sample forces.

---

## 7. Safe field “balance” is answerable without a knowledge article

**Decision:** Allowlisted account facts the customer already owns (balance,
and status fields when escalating) may be stated without a help-center article.

**Why:** Help-center content is *policy*. Balance is *account state*. Requiring
a fake “how to read your balance” article would be theater. Policy still cannot
be invented from account state (see duplicate charge / restricted account).

---

## 8. What was intentionally not built

| Cut | Why |
|-----|-----|
| Real LLM / RAG pipeline | Decisions matter more than model plumbing here |
| AuthN/AuthZ beyond customer id in the CLI | Part 1 is a local mock; Part 2 designs the real boundary |
| Conversation state / multi-turn | Questions are single-shot |
| Vector DB, LangChain, agents framework | Unnecessary for six articles |
| Ticketing system integration | Escalation is a structured outcome + message |
| Full multilingual NLU | One Urdu sample handled explicitly |
| Streaming / HTTP API | CLI is enough to demonstrate behavior |

---

## 9. Things that are Unsure

- Whether mentioning `kyc=pending` to cust_003 is ideal UX vs. too much
  internal jargon. I chose transparency with safe fields + escalate.
- Whether “refuse” for out-of-scope should auto-create a ticket or only offer
  one. I kept messaging soft (“I can connect you”) without a fake ticket id.
- Production classifier thresholding: I’d want offline eval on real transcripts
  before replacing rules.

