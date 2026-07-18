# Part 2 — Governed customer data layer for support AI

Today’s anti-pattern: the bot scrapes other services’ logs. That is unauthenticated,
unversioned, easy to mix customers, and invisible to compliance. This note proposes
a thin **Customer Context API** that AI use-cases call instead of reaching into
owning systems (or their logs).

There is no single correct cloud diagram. The point is ownership, contracts,
authorization, failure behavior, residency, and how the design grows.

---

## Position in one paragraph

**Domain services keep owning their data.** A dedicated **Customer Context Service
(CCS)** — owned by a platform/AI-enablement team with Support + Compliance as
stakeholders — exposes a purpose-built, field-filtered read model for AI agents.
CCS never becomes the system of record. Owning services remain authoritative for
balance, cards, KYC, and transactions; a product-analytics tool remains
authoritative for behavioural events. CCS aggregates *authorized projections*
under a verified customer identity and an AI use-case policy.

---

## Ownership boundaries

| Data | System of record | Exposed to AI via |
|------|------------------|-------------------|
| Balance, ledger | Accounts / Ledger service | CCS → Accounts API (scoped) |
| Card status, freeze | Cards service | CCS → Cards API |
| KYC status | Identity / KYC service | CCS → KYC API |
| Transactions | Transactions / Ledger | CCS → Transactions API |
| Behavioural analytics | Product analytics (Segment/Amplitude/etc.) | CCS → Analytics export or CDP API |
| Help-center policy | Content / CMS (approved corpus) | Knowledge service (separate from CCS) |

**Who owns what:**
- **Owning services** own schemas, SLAs, correctness, and write paths.
- **CCS** owns the AI-facing contract, field allowlists per use-case, caching
  policy, and audit trail of access.
- **Support AI / other AI products** own prompts, grounding, escalation UX —
  they must not embed service credentials that allow unconstrained reads.

```
                    ┌─────────────────────────┐
                    │  Support AI / other AI  │
                    │  use-cases              │
                    └───────────┬─────────────┘
                                │ mTLS + use-case token
                                │ customer_id (verified)
                                ▼
                    ┌─────────────────────────┐
                    │ Customer Context Service│
                    │ - authz / field policy  │
                    │ - aggregation           │
                    │ - audit + residency     │
                    └───────────┬─────────────┘
          ┌─────────────┬───────┴───────┬──────────────┐
          ▼             ▼               ▼              ▼
     Accounts API   Cards API      KYC API      Analytics API
     (owner: …)     (owner: …)     (owner: …)   (owner: …)
```

---

## How customer data is exposed to AI systems

AI systems call **one** CCS endpoint shaped for agents, not raw microservice DTOs:

```http
GET /v1/customer-context/{customer_id}?usecase=support_bot
Authorization: Bearer <workload-identity>
X-Request-Id: …
```

Response (illustrative):

```json
{
  "customer_id": "cust_002",
  "usecase": "support_bot",
  "as_of": "2026-07-17T19:00:00Z",
  "fields": {
    "firstName": "Hamza",
    "accountStatus": "active",
    "balance": { "amount": "12.00", "currency": "PKR" },
    "cardStatus": "frozen",
    "kyc": "verified",
    "recentTransactions": [ … ]
  },
  "unavailable": ["analytics.last_app_open"],
  "policy_version": "support_bot.v3"
}
```

Notes:
- **No restricted fields** appear for `support_bot` (CNIC, PAN, IBAN omitted by
  policy, not by prompt instructions).
- `unavailable` lists signals that timed out or failed — the bot can escalate
  instead of guessing.
- `policy_version` makes allowlist changes auditable.

Knowledge / help-center content stays on a **separate** path (CMS → knowledge
index). Mixing policy text into CCS would couple content releases to account
reads and blur “approved to say” with “allowed to see.”

---

## Authentication and authorization

**Authentication (who is calling):**
- Service identity via workload identity / mTLS (not long-lived API keys in the
  bot repo).
- Human-facing channels authenticate the *end customer* upstream (app session /
  support console). The bot passes a **verified customer_id** derived from that
  session — never a customer_id typed freely by an untrusted client without a
  bind check.

**Authorization (what they may see):**
1. **Use-case policy** — `support_bot` allowlist ≠ `collections_agent` ≠
   `fraud_llm`.
2. **Customer bind** — token or session must include `customer_id`; CCS rejects
   mismatches (`cust_001` token asking for `cust_002`).
3. **Field-level permissions** — enforced in CCS before serialization. Downstream
   services may also enforce scopes (`accounts:read:balance`) so a CCS bug cannot
   exfiltrate PAN from Cards.
4. **Purpose limitation** — purpose claim in the token (`support`) logged for
   audit.

**Preventing wrong-customer access:**
- Bind check at CCS edge (session customer_id == path customer_id).
- No “search by phone/email” from the bot use-case token.
- Correlation ids + immutable access logs (who, which use-case, which fields,
  which customer, when).
- Automated tests / canaries that attempt cross-customer reads and expect 403.

---

## Field-level permissions

Model policies as data, not code forks:

```yaml
# policies/support_bot.yaml
usecase: support_bot
residency: PK
fields:
  allow:
    - firstName
    - accountStatus
    - balance
    - cardStatus
    - kyc.status
    - recentTransactions  # last N, no merchant tax ids
  deny:
    - cnic
    - pan
    - iban
    - kyc.document_images
    - full_transaction_rail_ids
```

Changes go through review (Support Ops + Security). The bot cannot “ask harder”
to unlock deny fields.

---

## Unavailable downstream services (timeouts, retries, fallback)

**Principles:**
- Fail **closed** on identity/auth errors.
- Fail **soft** on optional enrichment (analytics): return partial context +
  `unavailable[]`.
- Fail **closed or escalate** on critical fields needed for the turn
  (e.g. balance when the user asked for balance).

**Concrete behavior:**
| Dependency | Timeout | Retries | If down |
|------------|---------|---------|---------|
| Accounts (balance) | ~200–300ms | 1 retry, idempotent GET | `unavailable: balance` → bot escalates for balance questions |
| Cards | ~200ms | 1 retry | omit cardStatus; escalate if question needs it |
| KYC | ~300ms | 1 retry | omit; escalate for account-restriction questions |
| Transactions | ~500ms | no heavy retry | empty list + unavailable |
| Analytics | ~500ms | none | omit; never block the answer |

Use bulkheads (separate connection pools) so analytics slowness cannot stall
balance. Circuit breakers prevent stampedes. **Do not** fall back to log
scraping — that reintroduces the anti-pattern.

Caching: short TTL (e.g. 30–60s) for card status / KYC; near-real-time for
balance if product requires it; never cache restricted fields in shared Redis
without encryption + per-customer keys.

---

## Financial data residency

Assume Pakistan-hosted customers and PKR balances (materials are PK-shaped).

- Keep **systems of record** and CCS processing for financial PII/account data
  in-region (PK or approved regional boundary).
- If an LLM provider is out-of-region, send **prompts without raw financial
  identifiers** where possible; prefer stating “your balance is X” from CCS
  server-side templates rather than shipping full transaction dumps abroad.
- Tokenize / vault PAN; CCS should not retrieve PAN for `support_bot` at all.
- Document subprocessors and retain access audit for regulators.
- Analytics vendors: prefer regional hosting or aggregated events without
  account numbers.

Exact legal constraints need Compliance; engineering’s job is to make residency
a **deploy-time and policy-time** control, not a prompt instruction.

---

## Adding a new data signal later

1. Owning service exposes a versioned, authenticated read API (not logs).
2. Define the field in the **use-case policy** (allow/deny + residency tag).
3. CCS mapper adds the fetch with timeout/budget; contract tests updated.
4. Support AI opts into the field in orchestration (and DECISIONS-style product
   rules: is this safe to say? does it need escalation when present?).
5. Roll out behind policy_version; monitor access logs.

No AI team hot-patch to scrape a new log line.

---

## Scaling across many AI use-cases

- **One CCS, many policies** — avoid a new aggregator per bot.
- Shared identity and audit; separate rate limits per use-case.
- Knowledge/RAG stacks stay per product; only **account context** centralizes.
- As use-cases multiply, invest in policy CI (diff allowlists), chaos tests for
  partial outages, and a catalog of fields (“what exists, who owns it, who may
  see it”).
- Optional later: async context snapshots for voice/chat if fan-out latency
  becomes painful — still filled by CCS, still policy-filtered.

---

## What I would build now vs defer

### Build now
- CCS skeleton with one use-case policy (`support_bot`) and bind-checked reads
- Contracts with Accounts, Cards, KYC, Transactions (even if stubs)
- Timeouts, partial responses, audit log
- Kill the log-scraping path for the bot

### Defer
- Full behavioural-analytics richness (start with 1–2 events max)
- Multi-region active-active
- GraphQL universal data graph
- Real-time event streaming into CCS for every field
- Self-serve policy UI (YAML + review is enough initially)
- Shared embedding store for account data (usually wrong place for financial PII)

### Why
Part 1 already shows that **most risk is over-sharing and under-governing**, not
lack of features. A small CCS with harsh field policies and clear failure modes
beats a lakehouse that every bot can query.

---

## Trade-offs

| Choice | Upside | Downside |
|--------|--------|----------|
| CCS aggregator | Single AI contract, central audit | Extra hop; CCS must not become a junk drawer |
| Policy-as-data allowlists | Reviewable, testable | Process overhead per new field |
| Partial responses | Bot can still escalate usefully | Callers must handle `unavailable` |
| No log fallback | Forces real ownership | Painful until APIs exist — that pain is the point |

---

## Relation to Part 1

Part 1’s `CustomerStore.safe_fields()` is the local stand-in for CCS’s
use-case allowlist. Part 2 replaces the JSON file with live, governed fetches
without changing the bot’s product rules: if a field is not allowed or not
available, do not invent it — refuse or escalate.
