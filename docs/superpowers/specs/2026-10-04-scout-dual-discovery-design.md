# Scout Dual-Discovery Architecture

**Date:** 2026-10-04  
**Status:** User-approved design; awaiting written-spec review  
**Scope:** Extend Scout’s source-neutral lead discovery architecture with an AnySite-inspired multi-source planner and two explicitly separate opportunity tracks.

## 1. Goal and product boundary

Scout should combine two complementary discovery methods:

1. **Active demand:** a person or organization has publicly expressed a current need matching a campaign (for example, a request for a website, a leasing inquiry, or a request for a tour).
2. **Prospective account with a signal:** an organization/persona fits a campaign’s defined customer profile and has a verifiable, timely signal that makes the offer plausibly relevant now.

These are distinct opportunity types, stored, displayed, counted, and evaluated separately. A company match, a decision-maker, or enriched contact data is not by itself a confirmed purchase request and must never inflate the active-demand lead count.

The design borrows the public product principle demonstrated by AnySite—describe a task once, orchestrate multiple data sources, combine and enrich their results—without copying proprietary implementation. Scout remains a campaign-specific demand and prospecting system; it does not depend on AnySite or any one provider.

## 2. Existing architecture and relationship to prior decisions

This is an additive design to `2026-09-16-scout-radar-unification-design.md`, not a replacement for its approved production boundaries. Existing source-neutral adapters, source registry, scheduled polling, per-source cursors, raw-signal provenance, freshness, deduplication, intent classification, and read-only operation remain applicable.

The existing Lead Hunter documents describe parts of this target architecture, but their presence is not evidence that a feature or connector is implemented or production-active. Implementation plans must first inspect the current code and production configuration, then mark each component as implemented, partial, or missing.

The source catalog and campaign planner are orchestration components; adapters still own platform-specific access and parsing. Intent/qualification decides whether retrieved evidence represents demand or a prospecting signal. Neither the planner nor a source adapter may label a result a commercial lead by itself.

## 3. Campaign profile and planning

At campaign setup, Scout converts the saved offer, customer type, geography, language, exclusions, freshness limit, and any budget/size constraints into a versioned campaign profile. It must not infer unspecified products, geographies, customer criteria, or minimum budgets.

The profile declares which discovery tracks apply:

- Active-demand track: enabled where public customer requests can be found.
- Prospect-with-signal track: enabled where organization/persona targeting and useful public buying signals are appropriate.

The operator can review and adjust the generated plan before activation. Any uncertain or unsupported constraint is surfaced as a gap; Scout does not silently broaden the campaign.

## 4. Source catalog and planner

Each source endpoint has a record for platform/class, URL or endpoint identity, supported data and query capabilities, geography/language coverage, permitted access mode, authentication requirements, freshness characteristics, rate/cost limits, parser/adapter version, campaign relevance, health, cursor, and last actual read metrics.

For a campaign profile, a planner selects a source plan from eligible, permitted endpoints. It can fan out source-specific queries in bounded batches, prioritize healthy/high-yield endpoints, and propose newly discovered endpoints for review. Discovery does not equal activation: an endpoint is counted as connected only after its access mode is approved, adapter is working, and a real read is verified. A successful page load without new-record retrieval is not demand coverage.

Provider integrations such as AnySite may be implemented as optional adapters when their endpoint capabilities, terms, freshness, provenance, and cost are verified. The provider abstraction must allow equivalent direct adapters and future providers; provider failure or removal must not corrupt canonical Scout data.

## 5. Data flow

```text
Campaign profile
      ↓
Source planner → bounded parallel source adapters → per-source checkpoints
      ↓
Immutable raw evidence (URL, original publication time, detected time, source)
      ↓
Normalization → policy/access checks → stable identity and cross-source dedupe
      ↓
Track routing
  ├─ Active demand → intent/need qualification → confirmed-demand candidate
  └─ Prospect + signal → account/persona fit → signal verification → prospect candidate
      ↓
Optional, policy-compliant enrichment for qualified prospect candidates
      ↓
Campaign match → separate opportunity records and metrics → operator review/feedback
```

Every decision retains the source evidence, timestamps, campaign/profile version, source/parser version, rules/model/provider versions, confidence, explanation, and rejection/abstention reason. Reposts and cross-source copies map to one underlying opportunity while retaining all observed provenance.

## 6. Qualification, freshness, and enrichment

The active-demand track requires evidence that the author is seeking or evaluating the campaign’s offer. Seller advertisements, provider promotions, vacancies, news, general discussion, and informational questions do not qualify as active demand without supporting evidence.

The prospect track requires both a fit to the campaign’s explicit ideal-customer criteria and a separate, source-linked, time-relevant signal. It is shown as a prospect, not as a buyer inquiry. Contact enrichment runs only after this qualification, only through approved public/provider capabilities, and stores provenance and field-level confidence. Scout does not send messages, publish, or contact authors.

Freshness is calculated from the original publication time, never last-seen or crawl time. Unknown or unreliable publication dates are marked undated and cannot be represented as fresh. Campaign-specific age limits are enforced before delivery. Time zones are normalized while preserving source timestamps.

## 7. Cost and operational controls

- Planner queries and source reads have per-cycle, per-campaign, and provider budget ceilings, rate limits, concurrency limits, deadlines, and bounded retries.
- Reuse cached/source-cursor state and deterministic cheap filters before optional semantic analysis or enrichment.
- Expensive model/provider calls are limited to candidates that survive deterministic gates; every call records provider, units/credits, latency, and cost when available.
- If a cap is reached, stop the affected work safely and report partial coverage and unspent/unknown amounts accurately; do not silently switch to an unapproved paid route.
- One endpoint’s timeout, auth failure, or schema error is isolated; remaining eligible sources continue. Health status distinguishes discovered, configured, accessible, read, and read-with-new-records.

## 8. Reporting and success measures

Creator/operator reporting must show the two tracks separately and provide per-source evidence:

- eligible/configured/healthy/actually-read endpoints by source class;
- records read, new, previously seen, updated, and unreadable;
- active-demand candidates, confirmed opportunities, rejections by reason, stale/undated items, and duplicates;
- prospect candidates, verified signals, profile-fit decisions, and separately qualified enrichment fields;
- latency, failures, provider/model usage, and observed spend.

Source count, endpoint success, model-test count, or prospect/contact count cannot be presented as confirmed demand or as proof of successful coverage. Success is measured by verified real reads, freshness, provenance, qualification precision on reviewed samples, useful coverage by relevant source classes, and cost per qualified opportunity in each track.

Feedback labels and eventual outcomes are auditable input for evaluated rules/model revisions. They do not cause silent online model changes. A ruleset/provider change is versioned and regression-tested before rollout.

## 9. Failure handling and acceptance criteria

Before production rollout, tests must cover:

1. Active request accepted; provider advertisement, vacancy, general discussion, and article rejected as active demand.
2. Profile-fit organization with a verifiable timely trigger accepted only as a prospect; fit without a signal rejected/held for review.
3. Repost and cross-source duplicate counted once with all source provenance preserved.
4. Old, future-dated, timezone-offset, and unknown-date evidence handled without false freshness.
5. Source page success with zero new records reported as a read with zero records, not as demand coverage.
6. Timeout/auth/schema failures isolated; remaining batch continues; retry and spend caps enforced.
7. Optional provider unavailable without breaking direct adapters or existing Scout data.
8. No author-contact, message-send, or publication path is reachable from discovery/enrichment workers.
9. User-facing reports preserve separate active-demand and prospect totals and role-based source visibility.

Production activation requires explicit verification of each endpoint’s permitted access, actual reads and timestamps, source health, provider cost boundaries, isolation, and rollback. A running worker, `ACTIVE` label, endpoint count, or test pass alone is insufficient.

## 10. Non-goals

- Replacing Scout Radar’s approved production architecture or database.
- Claiming AnySite’s advertised coverage is available to Scout without testing each relevant capability.
- Treating a large catalog as proof that sources are connected, readable, fresh, or relevant.
- Automated outbound sequences, direct messages, group joining, or bypassing access controls.
- Combining prospect records and explicit purchase requests into one “lead” number.
- Activating new paid providers, changing campaign profiles, or deploying production changes as part of this design-only stage.
