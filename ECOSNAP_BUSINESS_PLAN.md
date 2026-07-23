# EcoSnap 🌱 — Business Plan

**The one rule:** progress must be *earned* through verified real-world eco-action. Leaves (hard currency) are only earnable through camera-verified action — money can never buy them. Everything below flows from that constraint.

---

## 1. The Product

A mobile game where the only way to progress is doing real green things in real life. You photograph eco-actions (biking, recycling, litter pickup, meat-free meals); every verified snap feeds a living virtual planet you grow over real days and weeks.

**Core loop:** Snap a real action → Earn currency → Grow your planet.

- **Snap** — native live camera only (no gallery imports), perceptual-hash dupe detection, optional GPS for full rewards.
- **Earn** — coins (soft), Leaves (hard, earn-only), Bloom, and Energy.
- **Grow** — *Green Planet*, an idle eco-builder: place/upgrade buildings (solar, greenhouses, windmills), collect production, clear pollution, attract wildlife, plant saplings that grow over real days. Bloom levels the world and unlocks biomes. Snaps are the only energy source. Pip's hint chip always points to your next best move.

**Supporting systems:** Mystery Crates (5 leaves, surge Energy/Bloom, grant land buffs — *see §4 risk*), Pip's Goods shop (6-hour rotating stall, leaf-paid restocks, sponsor-funded real-world redemptions), streaks/quests/leagues/badges, visitable friends' planets, and Pip the mascot (moods, tutorials, shopkeeper).

**Tech:** React + Vite client, hand-drawn flat SVG art (zero emoji/images), full motion system. Pure-TypeScript server-authoritative economy engine guarded by **98 vitest tests**. Zero-dependency Node server, state in `data/state.json`, multi-account (Google/Apple/device). iOS via Capacitor with camera + geolocation. Demo/wrench panel (server-gated) for showcasing.

**Status:** Fully playable end-to-end. **Three pre-launch gaps:** (1) StoreKit billing not wired, (2) no production API deployment, (3) no real vision-based snap verification.

---

## 2. Differentiation & Moat

EcoSnap unites two proven-but-separate consumer mechanics that no one has combined:

| Incumbent | Verification | Gap vs. EcoSnap |
|---|---|---|
| **Forest** (25M+ downloads, 2M+ payers) | None — timer only | Proxy behavior (phone-off), not a real eco-action |
| **Finch** | None — self-reported | Wellness, not sustainability; no verification layer |
| **JouleBug / Oroeco** | Self-reported taps | Honor-system data — easy to game, no sponsor confidence |
| **Pokémon GO** | GPS only | Proves you *moved*, not that you did something good |
| **Ecosia** | None — ad-funded | Passive; no daily loop, no game |

EcoSnap = Niantic's real-world anchoring + Forest/Finch's grow-and-care loop, unlocked only by **camera-verified proof of an actual pro-social act**.

**Three moats:**
1. **Verification** — a server-authoritative anti-fraud pipeline is months of engineering, not a design sprint to clone.
2. **Data** — every verified snap is a labeled, geotagged, timestamped example — a proprietary dataset for the vision model (§4) that honor-system rivals never accumulate.
3. **Brand integrity** — "Leaves are never purchasable" is an *architectural constraint enforced server-side*, not a slogan; a genuine trust asset amid rising scrutiny of dark-pattern monetization aimed at minors.

**The honest tradeoff:** requiring a live photo per action adds friction Forest/Finch don't have. That's a deliberate trust investment but also the single biggest funnel risk — model install→first-snap drop-off and snaps-per-user-per-day explicitly.

---

## 3. Monetization

**Hard rule: money buys convenience and cosmetics, never progress or Leaves.**

- **Green Pass — $4.99/mo:** unlimited snaps (vs. 5/day free), ×1.2 coins, +1 streak freeze, cosmetic exclusives. Structurally sound — removes friction and adds soft-currency velocity without skipping the verified-action requirement. Price/feature mix sits within the range Finch's model already proves. *(Billing UI only; StoreKit not wired.)*
- **Sponsored quests & real-world redemptions:** the more durable stream — scales with MAU and fraud-rejection credibility, not individual willingness-to-pay. Primary near-term revenue while Green Pass conversion is unproven.

**Mystery Crates — the one design risk to fix before launch.** The CS:GO-style spin + "legendary" cutscene sits close to loot-box mechanics regulators now target (Australia's 2024 age-classification scheme, the EU Digital Fairness Act expected H2 2026, PEGI's new interactive-risk categories). Several frameworks classify by *randomized-reveal presentation*, not whether real money is involved — so leaf-gating reduces legal exposure but not reputational risk, especially with teen users and an education channel ahead.
- **Rename/re-skin** away from casino-reel language → transparent "choose 1 of 3 revealed rewards" or milestone-chest.
- **Publish drop-rate odds** voluntarily (a trust signal for investors and school procurement).
- **Ship an education build** with crates removed or converted to non-randomized choice rewards.

---

## 4. Verification & Anti-Fraud

**Shipped (solid first layer, ahead of any honor-system rival):** native-camera-only capture, perceptual-hash dupe detection, optional GPS, server-authoritative economy (98-test suite).

**Still vulnerable:**
- **Staged/unrelated photos** — nothing yet confirms the subject matches the claimed action.
- **GPS spoofing** — treat GPS as corroborating only; pair with device-attestation / mock-location detection.
- **Cross-account photo reuse** — per-user hashing misses coordinated multi-account reuse; need cross-account matching.
- **Temporal gaps** — add EXIF/timestamp validation and short capture→upload windows.

**Path to vision-based verification (the named pre-launch gap):** a two-stage classifier — (1) a coarse scene/object classifier (bike, recycling bin, plant-based meal) confirming the scene plausibly matches the claimed action, and (2) an embedding-level duplicate/anomaly model harder to evade than pixel hashing. **Responsible-AI commitments** investors and schools will both ask for: (a) flag for human/community review rather than auto-reject; (b) no verification image used beyond fraud detection and model training without explicit separate consent (critical with minors); (c) track and report false-positive/negative rates as a core product metric.

---

## 5. Stakeholders & Customer Segments

### B2C player archetypes
- **Eco-conscious Gen Z gamer (13–24)** — plays idle/collector games; hook: planet-building, crates, social leagues.
- **Habit-building young adult (22–35)** — uses trackers/Duolingo; hook: streaks, quests, Green Pass utility.
- **Family / parent-mediated (kids 8–16)** — wants a values-reinforcing screen-time alternative; hook: real-world redemptions, safe camera-only.
- **Student (school-acquired, 11–18)** — via teacher/club; hook: class leagues, badges tied to club identity.

### B2B / institutional buyers

| Buyer (persona) | Wants | Gives → Gets | Traction gate | Cycle | Commitment | Influence / Likelihood |
|---|---|---|---|---|---|---|
| **Corporate ESG sponsor** *(Elena Rostova — VP Sustainability, $500M–$5B brand)* | Verified impact data for ESG reports + Gen Z reach | Quest funding, rewards, co-branding → verified data, brand placement, opt-in UGC | 50k–100k MAU, 97%+ fraud-rejection, Quest case study | 3–6 mo | $10k–$75k pilot; $100k+ national | High / Medium |
| **Local business** *(Marcus Chen — zero-waste shop/eco-cafe)* | Near-zero-cost customer acquisition; local-hero status | In-store vouchers → verified foot traffic, in-app presence | 500–2,000 local MAU; anti-gaming proof | 2–4 wk handshake | In-kind, ~$100–$1k/mo | Low / High |
| **Municipal / gov** *(Dr. Angela Ferris — city Climate office)* | Defensible behavior-change data for public targets | Grants, promotion → anonymized data, positive press | Mandatory data-privacy review; thousands of local users | 4–9 mo | $0 (promo) → $25k–$100k grant | Med–High / Medium |
| **Environmental NGO** *(Priya Nandakumar — youth programs, $1M–$50M budget)* | Engagement/measurement layer for cleanups & plantings | Co-branded Quests, volunteer promotion → verified participation, volunteer pipeline | Proof verification maps to auditable actions | 2–4 mo | $0–$15k, mostly in-kind | Medium / High |
| **Impact VC** *(David Okafor — climate seed GP, $20M–$150M AUM)* | Anti-fraud moat + engagement loop + real monetization without pay-to-win | Capital, network → equity, LP-reportable impact | MAU growth, D30/D90 retention, sponsor LOI, fraud-rejection rate | 6–12 wk post-traction | $250k–$2M seed | High / Medium |

**Top objection, per buyer:** *"Are the actions real / can it be spoofed?"* → camera-only capture, dupe detection, no gallery imports, liveness roadmap. For NGOs specifically: *"Using our credibility to sell subscriptions?"* → free NGO Quests are cleanly separated from the optional Green Pass layer. For gov: *"Can't share resident data."* → fully anonymized/aggregated, DPA available.

**Go-to-market sequencing:** land local businesses + one NGO first (cheap, fast, builds the reward catalog and social proof) → use NGO/municipal credibility as a trust bridge to shorten the "are these real?" objection for corporate sponsors → corporate + institutional deals once 50k–100k MAU and a published fraud-rejection rate exist.

---

## 6. Education Vertical (new primary segment)

**Why it's structural, not opportunistic:**
- **Demand gap:** >70% of U.S. teachers say sustainability instruction makes science more accessible, yet only ~half who value it actually teach it; coverage is superficial and disconnected from behavior change. EcoSnap sits exactly in the knowledge→action gap and needs no new lesson plan.
- **Market growth:** gamification-in-education is forecast at strong double-digit CAGR (~$2.5B 2025 → $8.28B 2030 on one model; other models agree on the trend).
- **Compliance tailwind:** states beginning to mandate climate education (e.g., New York) convert whole districts into scheduled, compliance-driven buyers.
- **Better revenue shape:** annual/multi-year site licenses (thousands of seats per contract) beat one-by-one $4.99 consumer churn; the institution is itself a natural, brand-safe sponsor for reward pools.

**Required for the education SKU:**
1. **Classroom/cohort mode** — teacher/admin dashboard: aggregate class Bloom/Energy + per-student verified-action counts (highest-leverage feature).
2. **Curriculum alignment** — quests mapped to state science standards + UN SDG 4, so it's procurable as instructional material.
3. **Compliance-first privacy** — COPPA/GDPR-K from day one, no ad SDKs in the edu build, guardian consent for under-13, published photo retention/deletion policy.
4. **Crate removal/redesign** — transparent "choice chest," no chance-based reveal (§3).
5. **Offline/low-bandwidth mode** — queued local capture, verify when connectivity allows (school Wi-Fi is flaky).
6. **Teacher/local-sponsor quests** — let a teacher, PTA, or local business fund a small geo-scoped quest.

**Channel:** bottom-up teacher/club adoption (free), top-down budget confirmation timed to the **Jan–June primary procurement window** (secondary Aug–Sept as grants land); reach decision-makers (superintendent, CTO, curriculum director) via environmental-literacy nonprofit intermediaries + Clever/ClassLink rostering rather than cold district outreach. Individual students never pay — the transaction is a school/sponsor-funded license.

**Competitive position:** no eco-gamification incumbent (Forest, Finch, JouleBug) has a classroom product; existing edtech sustainability content is informational (watch/read), not behavioral. EcoSnap is the only tool where a student's participation evidence is a *verified real-world action*. Frame as a parallel B2B2C go-to-market motion, not a feature bolt-on.

---

## 7. Revenue, Unit Economics & Funding

**Four streams:** Green Pass subscription · sponsored quests/rewards · institutional licensing (schools/districts/NGOs/cities) · (future) data-licensing/API to municipalities & NGOs.

**Model conservatively:**
- **Green Pass at *freemium* conversion (2–4%)**, not hard-paywall (~10.7%) — core value must stay free to protect the positioning. Underwrite education-category refund rates (~4.9%) into churn, especially for bulk school sales.
- **Institutional license structure:** per-school/district annual license (bulk-priced below $4.99/mo consumer rate) + institution-specific sponsor-funded reward pool. Converts fickle B2C bets into fewer, larger, renewable contracts.
- **CAC discipline:** report organic/referral CAC (near-zero) separately from paid — cost per paying user is 20–50× CPI for freemium; blended numbers mislead.
- **LTV:CAC ≥ 3:1**, modeled per payer cohort (freemium is bimodal — a large near-zero-LTV base + a small whale segment). Track LTV at D7/D30/D90/D365; most churn hits before the second billing cycle.
- **Fraud-rejection rate is a fundable KPI** — it gates every B2B deal; report it to investors with MAU/revenue rigor.

**Funding milestones:**
1. **Pre-seed/seed bridge** — close the 3 technical gaps (StoreKit, prod API, vision verification); land 1–3 local + 1 NGO pilot.
2. **Seed ($250k–$2M)** — grow MAU to 50k–100k, formalize the fraud-rejection metric, close one anchor corporate-sponsor LOI + one school pilot.
3. **Series A trigger** — multiple renewed institutional licenses + a national corporate contract ($100k+), proving both retention and a repeatable B2B/B2G/B2Edu motion.

---

## 8. Cost Structure

**Fixed:** core engineering (client/server/economy engine/iOS — largest line, given the test-guarded server-authoritative design); cloud baseline (replacing single-node `state.json` with real hosting/DB/backups/auth); trust & safety / anti-fraud (credibility is the product); education account management (high-touch, relationship-based — budget as fixed headcount as the vertical stands up).

**Variable:** AI inference for snap verification (scales with engagement — model per-call cost against daily-snap volume; currently unbuilt/unbudgeted); reward fulfillment (partially sponsor-offset); cloud compute/storage (scales with MAU + snaps); payment processing (Apple commission once StoreKit is live); dev-ops/release overhead.

**Education-specific:** compliance/privacy review (minors, FERPA-adjacent), rostering/SSO integration, and a longer high-touch sales cycle — underwrite these as real costs, not "free" distribution.

---

## 9. Strengths, Risks & Gaps

**Strengths:** (1) server-authoritative economy with 98-test coverage — a rare technical de-risking signal at this stage; (2) a structurally honest monetization boundary (money never buys Leaves) that's genuinely differentiated if held through launch; (3) a real anti-fraud foundation already shipped.

**Risks/gaps before launch:** (1) the three named technical gaps — StoreKit, production deployment, vision verification — need committed timelines and cost estimates; (2) gacha-adjacent crate presentation carries regulatory/reputational exposure that compounds in the education channel; (3) verification is still honor-system-adjacent at the edges (GPS spoofing, staged photos, cross-account reuse) until the vision classifier and cross-account hashing ship.

---

## 10. Investor-Ready Language

**Product.** EcoSnap is a mobile game built on one non-negotiable rule: progress must be earned through verified real-world sustainable action. A native, gallery-blocked camera flow with perceptual-hash duplicate detection and location cross-referencing converts everyday eco-actions into the sole energy source for a living idle-builder "Green Planet" each user grows over weeks. Unlike every incumbent, EcoSnap does not run on the honor system: a server-authoritative economy engine ensures hard currency (Leaves) can never be purchased — only earned.

**Differentiation.** EcoSnap sits at the intersection of two mechanics that have each independently proven billion-dollar-scale demand but have never been combined — Pokémon GO's GPS-anchored real-world loop and Forest/Finch's care-and-growth retention loop — and is the first in category to require photographic evidence of the actual pro-social action rewarded. That verification layer is the core moat: uncopyable by cloning the art or building mechanics, and the foundation of a second revenue channel — sponsor-funded verified-outcome redemptions and licensed K-12/higher-ed deployments into a documented, under-resourced curricular gap.

**Monetization integrity.** EcoSnap monetizes convenience, cosmetics, and sponsor-funded real-world value — never in-game power. Green Pass removes daily caps and accelerates soft currency; it never grants Leaves. Amid rising regulatory scrutiny of chance-based mechanics aimed at minors, "you can't buy progress" is an architectural constraint enforced server-side, not a slogan.

**Education opportunity.** Beyond direct-to-consumer, EcoSnap is designed for a second motion into K-12 and higher-ed. National survey data shows a persistent gap between teacher demand for sustainability instruction and the tools to deliver it. EcoSnap's verified-action loop converts directly into classroom-ready, standards-aligned instruction where engagement is evidenced by real behavior — positioning it for institutional site licenses and district-level sponsor-funded challenges as a durable, less-churn-prone complement to the consumer business.
