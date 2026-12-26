# Model Selection Guide

Status: Deepr v2.51.33+. Lifecycle notices and OpenRouter/Gemini currency reviewed 2026-12-21 (see [provider review](design/model-currency-2026-12-17.md) and [2026-12-21 OpenRouter check](validation/openrouter-2026-12-21.json)). Earlier reviews: 2026-12-17, 2026-12-14, 2026-12-07, 2026-11-16, 2026-11-15, 2026-11-03, 2026-10-27, 2026-10-14, 2026-10-06.

The source of truth for model IDs, pricing estimates, context windows, and
routing metadata is [src/deepr/providers/registry.py](../src/deepr/providers/registry.py),
with the preview-only OpenRouter catalog in
[src/deepr/providers/openrouter_catalog.py](../src/deepr/providers/openrouter_catalog.py).
New public releases awaiting adapter validation live in
[src/deepr/providers/reviewed_catalog.py](../src/deepr/providers/reviewed_catalog.py).
This guide explains how to use that registry safely. Provider docs and prices
change faster than prose, so treat this document as an operating guide, not a
billing authority.

`deepr help providers` projects retained task/provider defaults and reviewed
preview-only candidates. `deepr providers list` retains the wider historical
inventory. A registered contract does not establish provider currency, account
access, dispatch eligibility or tested answer quality.

The [lifecycle correction](design/model-lifecycle-presentation.md) records the
2026-10-18 primary-source check. Shut-down IDs disappear from advertised CLI
choices; typing a known historical ID retains its notice and identity. Original
GPT-5 snapshots have a 2026-12-11 deadline; the notice does not migrate them.
`gemini-2.5-pro` and `gemini-2.5-flash` are provider-deprecated and shut down
on 2026-12-01. Google routes those API requests to `gemini-3.8-flash` and
`gemini-3.5-flash-lite`. Deepr keeps the exact ids and historical prices,
names that date, and does not send Google's substitute. `gemini-2.5-flash-lite`
stays `legacy_access_only` with no announced shutdown. Dispatch for all three
stays blocked without account eligibility proof. New-project guidance names
Gemini 3.5 Flash-Lite or 3.8 Flash. No new-project credential was exercised.

The [2026-10-27 lifecycle repair](design/model-lifecycle-2026-10-27.md)
(#292) marks every retired or retiring direct OpenAI row deprecated with a
validated GPT-5.6 successor: `gpt-4.1-nano`, `o4-mini` and `gpt-4o-2024-05-13`
shut down 2026-10-23; `gpt-5`, `gpt-5-mini`, `gpt-5-nano` and `o3` shut down
2026-12-11; `gpt-4o`, `gpt-4o-mini`, `gpt-4.1` and `gpt-4.1-mini` shut down
2027-01-14. Automatic routing and registry selectors never return an id with a
direct-API retirement record (Azure rows follow Azure's dates) and fail closed
when nothing current remains. The 2026-10-27 repair used `gpt-5.6-sol` for
planning and research, `gpt-5.6-terra` for balanced reasoning, and
`gpt-5.6-luna` for cheap utility calls. On 2026-11-15 those new-request roles
moved to `gpt-6.1-sol`, `gpt-6.1-terra`, and `gpt-6-luna`. On 2026-12-07 (#377),
the OpenAI research default, preview baseline, Azure Foundry deep research
default, and `gpt-5`/`o3` successor moved to `gpt-6.2-sol` ($2/$0.10/$10), with
`gpt-6.2-astra` ($8/$0.40/$40) as the explicit flagship. On 2026-12-14,
`gpt-6.3-astra` ($8/$0.40/$40, released 2026-12-11) became the advertised
explicit flagship in CLI choices, deploy allowlists, and dashboard selectors
(`gpt-6.2-sol`, `gpt-6.1-terra`, `gpt-6-luna`, `gpt-6.3-astra`), while
`gpt-6.2-astra`, `gpt-6.1-sol`, and `gpt-6-astra` remain priced and selectable.
`gemini-4-argon` is marked deprecated effective
2026-12-15 (the provider routes existing projects to `gemini-4-carbon` at Carbon rates and refuses new projects). Deepr blocks Argon selection. Both
`gemini-4-neon` ($3/$0.15/$15) and `gemini-4-hydrogen` ($1.50/$0.075/$7.50) are
registered as selectable Gemini 4 models. `gemini-3.8-flash` stays the
Gemini environment default, and Pro aliases resolve to `gemini-4-carbon`.
`gpt-6-luna` is
selectable. `gpt-6-sol` and `claude-fable-5-1` stay preview-only. Retired
rows keep their prices so historical usage still settles.

Latest public text-model listings and relevant prices were reviewed on
2026-10-06. This does not establish every historical model's currency. The
OpenRouter public endpoint check was rerun without a key on that date;
current-key and spend-control documentation were also rechecked on that date:

- OpenAI Models and Pricing:
  <https://developers.openai.com/api/docs/models>,
  <https://developers.openai.com/api/docs/models/gpt-5.6-sol>,
  <https://developers.openai.com/api/docs/models/gpt-5.6-terra>,
  <https://developers.openai.com/api/docs/models/gpt-5.6-luna>
- Claude Platform Models, Pricing, and Thinking:
  <https://platform.claude.com/docs/en/about-claude/models/overview>,
  <https://platform.claude.com/docs/en/about-claude/pricing>,
  <https://platform.claude.com/docs/en/about-claude/models/whats-new-sonnet-5>,
  <https://platform.claude.com/docs/en/build-with-claude/extended-thinking>,
  <https://platform.claude.com/docs/en/release-notes/overview>
- Google Gemini Models and Pricing:
  <https://ai.google.dev/gemini-api/docs/models>,
  <https://ai.google.dev/gemini-api/docs/pricing>,
  <https://ai.google.dev/gemini-api/docs/generate-content/latest-model>,
  <https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-6-flash-3-5-flash-lite-3-5-flash-cyber/>
- xAI Models and Pricing:
  <https://docs.x.ai/developers/models>,
  <https://docs.x.ai/developers/pricing>
- Azure OpenAI and Azure AI Foundry:
  <https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure>,
  <https://learn.microsoft.com/azure/ai-foundry/agents/overview>
- OpenRouter models, provider routing, and current-key controls:
  <https://openrouter.ai/docs/guides/overview/models>,
  <https://openrouter.ai/docs/guides/routing/provider-selection>,
  <https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key>,
  <https://openrouter.ai/docs/guides/features/router-metadata>,
  <https://openrouter.ai/docs/cookbook/administration/usage-accounting>,
  <https://openrouter.ai/docs/guides/overview/auth/byok>,
  <https://openrouter.ai/docs/guides/features/service-tiers>

## 2026-10-06 Currency Review

On 2026-10-06 the newest reviewed models were catalog candidates, excluded
from automatic routing and new benchmark targets. On 2026-11-15 the current
GPT-6, Claude 5.5, Grok 4.7, and Gemini 4 Carbon rows became selectable.
`gpt-6-sol` and `claude-fable-5-1` stay preview-only. A provider listing
establishes availability in its documentation; account access and Deepr
compatibility still need proof.

| Provider | Newest reviewed public candidates | Remaining compatibility work |
|----------|----------------------------------|------------------------------|
| OpenAI | `gpt-6.3-astra`, `gpt-6.2-astra`, `gpt-6.2-sol`, `gpt-6.1-terra`, `gpt-6-luna` (plus retained `gpt-6-astra`, `gpt-6.1-sol`, `gpt-6-sol`) | Reasoning settings, Responses versus Chat tool constraints, 922K input limit, cache writes, and settlement. |
| Anthropic | `claude-fable-5-2`, `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`. `claude-fable-5-1` stays preview-only. | Adaptive thinking, refusal accounting, and cache duration prices. Haiku 5.5 uses the over-100,000-token rates as its stored cap. Mythos 5.1 stays absent while access is limited. |
| Google | `gemini-4-carbon`, `gemini-4-neon`, `gemini-4-hydrogen`, `gemini-helium`, `gemini-3.8-flash` (`gemini-4-argon` deprecated 2026-12-15 -> `gemini-4-carbon`) | Carbon is the Pro alias target. Neon, Hydrogen, and Helium join the selectable lineup. Flash (`gemini-3.8-flash`) is the selectable Gemini default. |
| xAI | `grok-4.7` | Encrypted reasoning and long-context accounting. Product-only Grok 4.7 Fast is absent. |
| Azure | Deployment-specific inventory | Published GPT-6 entries do not create verified deployments or globally selectable routes. |
| OpenRouter | All 13 pinned routes passed the [2026-12-21 public check](validation/openrouter-2026-12-21.json) (`$0` attended posture in [smoke record](validation/openrouter-attended-smoke-2026-12-21.md)) | Default route is `openai/gpt-6-luna`. Seven legacy slugs stay retained (`deprecated=True`). Each attended attempt still rechecks the requested slug before reserving funds. |

See [the dated decision and sources](design/provider-currency-2026-10.md) and
[the 2026-12-14 currency review](design/model-currency-2026-12-14.md).
The lock now uses OpenAI 3.75.0, Anthropic 1.13.0, Google GenAI 3.12.0,
Azure AI Projects 2.12.1, HTTPX 0.29.0, and HTTPX2 2.18.1. OpenAI-compatible and Anthropic
custom clients use HTTPX2 with the existing proxy, redirect, retry, endpoint,
and local sanitation guards. Google and raw HTTP adapters retain HTTPX, without
global aliasing. Azure AI Agents 1.2.0b6 is the newest published preview;
downgrading it to stable 1.1 would discard the existing preview API contract.
Offline serialization tests establish SDK compatibility, not live account
access or the answer quality of the new candidate models.

## Retained 2026-08-13 Implementation Matrix

This historical matrix explains the established entries below. The October
review above supersedes its external-currentness descriptions. Its
task-default cells record August 2026. Current new-request ids are in the
2026-11-15 posture above.

| Provider | Current external signal | Deepr status | Action |
|----------|-------------------------|--------------|--------|
| OpenAI | Official API docs list GPT-5.6 Sol, Terra, and Luna as self-serve API models with published prices and limits. | All three are registered with cached-input and long-context pricing. Sol is the OpenAI task default. | Keep the exact tier visible in previews because the GPT-5.6 alias resolves to Sol and prompts above 272K input tokens cost more. |
| Anthropic | Claude docs list Fable 5, Opus 5, Sonnet 5, and Haiku 4.5 as current. Sonnet 5's $2/$10 launch price is now permanent. | All four are registered. Opus 5 is the research default and Sonnet 5 is the balanced default. Mythos remains invitation-only. | Use current first-party prices and keep limited-access Mythos outside automatic routing. |
| Google Gemini | Google released Gemini 3.6 Flash and Gemini 3.5 Flash-Lite as GA production API models on 2026-07-21. The same launch limits Gemini 3.5 Flash Cyber to a CodeMender pilot for governments and trusted partners. | Both GA API models are registered with standard pricing, cached-input pricing, context metadata, and the new thinking-level request shape. Flash Cyber is deliberately absent. Managed Gemini Deep Research remains gated because its autonomous loop lacks a complete request ceiling. | Use the GA API models for explicit bounded requests. Do not represent Flash Cyber as selectable Gemini API capacity. |
| xAI | Grok 4.6 launched on 2026-08-12. xAI also publishes Grok Build 0.1 and revived `grok-code-fast` aliases with current prices. | Grok 4.6 and Grok Build 0.1 are registered. Generic flagship aliases resolve to 4.6; quick routing can retain cheaper Grok 4.3. | Keep fast service tiers and server-side tools outside base estimates unless their separate charges are explicitly bounded. |
| Azure AI Foundry | Microsoft lists GPT-5.6 Sol, Terra, and Luna, but availability and billing remain deployment, quota, region, and service-tier dependent. | Azure entries remain tested deployment targets, not mirrors of every public OpenAI model. | Do not promote a catalog listing into Azure routing without deployment-specific pricing and adapter verification. |
| OpenRouter | Public endpoint metadata exposes provider tags, parameters, context, status, and price classes. A base provider tag can match non-tier variants. Router and generation metadata report provider display names, not the selected tag. BYOK can override ordering, while account defaults can force plugins. | Seven exact model slugs stay excluded from automatic routing. A no-key check requires one currently matched standard tag and bounded text-inference prices. An explicit-source check produces a sanitized key-control observation. Both deny dispatch authority. Attended `deepr research --provider openrouter` can run one pinned completion after wallet credits and `budget authorize openrouter`. | Keep MCP, schedules, and automatic fallback blocked. Unattended graphs still need BYOK/default exclusion, composite route evidence, generation-id post-mortem, and final billing-export join. |

## Current External Watchlist

These are visible in current provider docs but are not automatic Deepr routing
defaults unless the registry, adapter behavior, cost settlement, and tests are
explicitly updated.

- Anthropic lists Claude Mythos 5 and the Mythos preview as limited
  availability. Keep them out of Deepr's public registry and auto-routing until
  API access and pricing are normal enough to test and settle.
- Selectable Gemini text models are `gemini-4-carbon`, `gemini-4-neon`,
  `gemini-4-hydrogen`, `gemini-3.8-flash`, and `gemini-3.5-flash-lite`.
  `gemini-4-argon` is deprecated effective 2026-12-15 (routes to
  `gemini-4-carbon`) and is excluded from automatic selection. Carbon is the
  Pro alias target. The provider omits sampling parameters for these
  models and sends `thinking_level`. Argon also rejects `thinking_budget`.
  Regular generation stays on generateContent. Moving that path to the
  Interactions API still needs a separate contract review for usage, tools,
  streaming, and settlement. Gemini Deep Research is already on Interactions.
- Gemini 3.5 Flash Cyber is limited-access CodeMender capacity, not a general
  Gemini API model. It remains outside the registry unless Google later
  publishes ordinary API access, pricing, identifiers, and terms that Deepr can
  test and settle.
- Gemini also lists media models. Deepr's registry covers text and research
  backends; media models must stay explicit and cost-gated before any image or
  video path uses them.
- Google shut down `gemini-3-pro-preview` on 2026-03-09. Deepr keeps that id,
  `gemini-3.1-flash-lite-preview`, and other older Gemini ids only so historical
  usage can still be priced. New research and provider submission refuse them.
- xAI offers a 2x-priced fast Grok 4.6 variant and separately billed
  server-side tools. Deepr registers standard token pricing only and does not
  silently select fast service or provider tools.
- xAI image, video, and voice surfaces are dedicated APIs with separate pricing.
  Deepr should continue treating xAI image generation as premium explicit
  capacity.
- Azure and Microsoft Foundry model availability is deployment and region
  dependent. A model appearing in Foundry docs is not enough to make it a
  globally selectable Deepr model.

Pricing notes:

- GPT-5.6 standard rates reviewed on 2026-10-06 per MTok are `$4/$0.40/$20` for Sol,
  `$2/$0.20/$12` for Terra, and `$0.20/$0.02/$1.20` for Luna, in
  input/cached-input/output order.
- GPT-5.6 prompts above 272K input tokens use 2x input and cached-input rates
  plus 1.5x output rates for the full request. Deepr applies this boundary in
  both preflight and settlement pricing.
- Anthropic made Sonnet 5's $2 input and $10 output per MTok launch rates
  permanent. Deepr uses those current rates plus $0.20 cache hits and $2.50
  five-minute cache writes. Sonnet 5.5 cache hits are $0.10 per MTok.
  Haiku 5.5 is selectable and still uses the over-100,000-token rates.
- Gemini free-tier and quota-inclusive entries are useful for setup guidance,
  but automatic routing still depends on the local Deepr capacity profile,
  provider keys, quota posture, and budget gates.
- Gemini 3.8 Flash standard text rates through 2026-12-31 are
  `$0.75/$0.075/$3.75` in input/cached-input/output order. Deepr retains
  `$1.50/$0.15/$7.50`, the published January 2027 rates, as conservative
  estimates. Cache storage and tool charges remain separate.
- Gemini 4 Argon standard rates through 2026-11-30 are `$2/$0.10/$10` in the
  same order. Deepr retains the December 1, 2026 caps, `$4/$0.20/$20`. Argon
  is paid-only and rejects explicit context caches. It has no long-context
  multiplier.
- Gemini 4 Carbon uses the same December 1, 2026 caps, `$4/$0.20/$20`.
  Introductory rates through 2026-11-30 are `$2/$0.10/$10`. Cache is implicit
  only. Carbon is the Pro alias target.

## Operating Rules

- Run `python scripts/discover_models.py --show-registry` to see the local
  registry. This command is offline and does not call providers.
- `deepr providers models` and live `python scripts/discover_models.py` remain
  gated because endpoint, proxy, retry, and account cost cannot be proven. Use
  official sources and an explicit reviewed registry change instead.
- `python scripts/discover_models.py --llm` is gated before any model
  call. Restore it only with an exact estimate, explicit approval, durable
  reservation, and canonical settlement.
- Use `deepr research ... --dry-run` or the web preflight estimate before any
  metered research.
- Use admitted local Ollama for routine maintenance. All production plan
  adapters are execution-blocked, including Claude because managed-policy
  hooks survive safe mode. Metered APIs and the attended absorb transaction
  remain execution-blocked. Budget gates do not authorize production dispatch.
- Premium image generation is never a background default. Deepr only
  auto-selects local image endpoints for portraits; OpenAI, Gemini, and xAI
  image generation require explicit provider selection or the single premium
  auto opt-in `DEEPR_ALLOW_METERED_IMAGE_AUTO=1`.
- Treat official model listings as candidates until Deepr has registry pricing,
  provider-adapter behavior, usage settlement, and tests. Invitation-only,
  preview, product-surface-only, or region-only models should not become
  automatic routing candidates just because a provider page mentions them.
- Deprecated registry entries stay visible only for migration and cost safety.
  A deprecated model must not be promoted as a preferred default.
  Sonnet 4.5 was deprecated on 2026-09-30; its announced retirement is
  2026-11-30. Opus 4.5 was deprecated on 2026-11-23; its announced retirement
  is 2027-01-22 and the replacement is `claude-opus-5-5`. Pricing for both
  remains available for historical reconciliation.

## Current Deepr Registry Snapshot

The registry currently contains 106 models (65 active): 86 direct-provider
entries across OpenAI, Gemini, xAI, Anthropic, and Azure AI Foundry, plus 20
OpenRouter entries (13 active live-verified routes and 7 retained historical
slugs), all excluded from automatic routing. Two direct-provider entries
remain reviewed preview-only candidates (`openai/gpt-6-sol` and
`anthropic/claude-fable-5-1`), also excluded from automatic routing.
`gemini-3.8-flash` left that candidate set and is now selectable, and
`gemini-helium` is registered for selectable Gemini use. The
2026-11-15, 2026-12-07, 2026-12-14, and 2026-12-21 updates made the current
GPT-6 (including `gpt-6.3-astra`), Claude 5.5/Fable 5.2, Grok 4.7, Gemini 4
Carbon/Neon/Hydrogen, and Gemini Helium rows selectable too.
The lists below describe the established entries; run the
offline command above for exact pricing and context values. The web
Models page counts registry rows that are not deprecated or otherwise
selection-blocked, not Azure AI Foundry deployments, and not image-generation
entries. That count is 58, and it still includes preview-only rows.

### OpenAI

Environment variable: `OPENAI_API_KEY`

Registered IDs:

- `openai/gpt-6.3-astra`
- `openai/gpt-6.2-astra`
- `openai/gpt-6.2-sol`
- `openai/gpt-6.1-sol`
- `openai/gpt-6.1-terra`
- `openai/gpt-6-luna`
- `openai/gpt-6-astra`
- `openai/gpt-6-sol` (preview-only)
- `openai/gpt-5.6-sol`
- `openai/gpt-5.6-terra`
- `openai/gpt-5.6-luna`
- `openai/gpt-5.5`
- `openai/gpt-5.5-pro`
- `openai/gpt-5.4`
- `openai/gpt-5.4-pro`
- `openai/gpt-5.4-mini`
- `openai/gpt-5.4-nano`
- `openai/gpt-5.2`
- `openai/gpt-5`
- `openai/gpt-5-mini`
- `openai/gpt-5-nano`
- `openai/gpt-4o-mini`
- `openai/gpt-4.1`
- `openai/gpt-4.1-mini`
- `openai/gpt-4.1-nano`
- `openai/o3`
- `openai/o4-mini`
- `openai/o3-deep-research`
- `openai/o4-mini-deep-research`

Default posture:

- Use GPT mainline models for synthesis, planning, and general research when
  OpenAI is the selected provider.
- OpenAI shut down `o3-deep-research` and `o4-mini-deep-research` on 2026-07-23.
  Use `gpt-6.2-sol` for those workloads. `o4-mini` and `gpt-4.1-nano` shut
  down 2026-10-23; `gpt-5`, `gpt-5-mini`, `gpt-5-nano` and `o3` shut down
  2026-12-11; `gpt-4o-mini`, `gpt-4.1` and `gpt-4.1-mini` shut down
  2027-01-14. Those rows are deprecated, priced for settlement, and never
  auto-selected.
- Use `gpt-6-luna` for cheap classification, summaries, and routing only
  when quality risk is acceptable.
- GPT-6.2 Sol is the OpenAI task default. Terra (`gpt-6.1-terra`) is the
  balanced tier, Luna (`gpt-6-luna`) is the cost-sensitive tier, and Astra
  (`gpt-6.3-astra`, with `gpt-6.2-astra` retained) is the explicit flagship.
  The `gpt-5.6` provider alias is still priced as Sol.
- A 272K-token prompt is still base price. At 272,001 input tokens, Deepr
  applies the documented full-request long-context multipliers before a budget
  reservation can be admitted.

Manual verification:

- Models: <https://developers.openai.com/api/docs/models>
- GPT-5.6 Sol: <https://developers.openai.com/api/docs/models/gpt-5.6-sol>
- GPT-5.6 Terra: <https://developers.openai.com/api/docs/models/gpt-5.6-terra>
- GPT-5.6 Luna: <https://developers.openai.com/api/docs/models/gpt-5.6-luna>

### Google Gemini

Environment variable: `GEMINI_API_KEY`

Selectable IDs:

- `gemini/gemini-4-carbon`
- `gemini/gemini-4-neon`
- `gemini/gemini-4-hydrogen`
- `gemini/gemini-helium`
- `gemini/gemini-3.8-flash`
- `gemini/gemini-3.5-flash-lite`
- `gemini/deep-research` (`deep-research-max-preview-04-2026`)

Older and deprecated ids remain in the registry for historical settlement and
are not selected: `gemini-4-argon` (deprecated 2026-12-15 -> `gemini-4-carbon`),
`gemini-3.6-flash`, `gemini-3.5-flash`, `gemini-3-flash-preview`,
`gemini-3.1-flash-lite`, `gemini-3.1-flash-lite-preview`,
`gemini-3.1-pro-preview`, `gemini-3-pro-preview`, `gemini-2.5-pro`,
`gemini-2.5-flash`, `gemini-2.5-flash-lite`, and
`deep-research-pro-preview-12-2025`.

Default posture:

- `gemini-pro` and `gemini-3.1-pro` resolve to `gemini-4-carbon`.
  `gemini-flash` resolves to `gemini-3.8-flash`. `gemini-flash-lite` resolves
  to `gemini-3.5-flash-lite`. `deep-research` and `gemini-deep-research`
  resolve to `deep-research-max-preview-04-2026`. These aliases select a model
  but do not bypass explicit budget, tool, or provider gates. Alias resolution
  is shared by adapter dispatch, canonical pricing, bounded preflight, and the
  REST API.
- Gemini 4 Carbon is the Pro alias target. Stored rates are the December 1,
  2026 caps, `$4` input, `$20` output, and `$0.20` cached input per million
  tokens. Introductory rates through November 30, 2026 are `$2` / `$10` /
  `$0.10`.
- Gemini 4 Argon is paid-only. Stored rates are the December 1, 2026 caps,
  `$4` input, `$20` output, and `$0.20` cached input per million tokens.
  Explicit context caches are rejected. Deepr omits `temperature`, `top_p`,
  `top_k`, and `thinking_budget`, and sends `thinking_level`.
- Gemini 3.8 Flash is the default. Stored rates are the January 1, 2027 caps,
  `$1.50` / `$7.50` / `$0.15`. Input and output have a free tier. Gemini Helium
  (`gemini/gemini-helium`, 1M context, `$1.50` / `$7.50` / `$0.15`) is selectable
  alongside the Gemini 4 lineup. Gemini 3.5
  Flash-Lite is the budget model at `$0.30` / `$2.50` / `$0.03`.
- Provider-reported cached-content tokens settle at each model's documented
  cached-input rate; uncached prompt and billable output or thinking tokens use
  their standard rates.
- Gemini Deep Research Max stays gated. The autonomous loop has no provider
  spend ceiling. The planning reserve is `$5` per task. The previous agent,
  `deep-research-pro-preview-12-2025`, shuts down on 2026-10-23.
- Use Gemini for large-context document work and cost-sensitive multimodal or
  research workflows when the registry price and quality floor fit the task.
- Do not select an older Gemini id for a new run. `gemini-2.5-pro` and
  `gemini-2.5-flash` shut down on 2026-12-01; Google routes them to
  `gemini-3.8-flash` and `gemini-3.5-flash-lite`. `gemini-2.5-flash-lite`
  has no announced shutdown. Bounded research and provider submission refuse
  an older id and name the successor. Historical rows can still be priced.
  `gemini-3.1-pro-preview` is still served by Google; Deepr does not select
  it, and no shutdown date is invented for it.
- Keep Gemini image generation explicit. The registry's text/research support
  does not mean portraits or other image calls should run automatically.
- Do not target Gemini 3.5 Flash Cyber. Its announced CodeMender pilot is not a
  generally available Gemini API surface.

Manual verification:

- Models: <https://ai.google.dev/gemini-api/docs/models>
- Pricing: <https://ai.google.dev/gemini-api/docs/pricing>

### xAI Grok

Environment variable: `XAI_API_KEY`

Registered IDs:

- `xai/grok-4.7`
- `xai/grok-4-6`
- `xai/grok-4-5`
- `xai/grok-4-3`
- `xai/grok-build-0-1` (retired 2026-11-19)
- `xai/grok-4-20-reasoning`
- `xai/grok-4-20-non-reasoning`
- `xai/grok-4-20-multi-agent`
- `xai/grok-4-1-fast-reasoning` (deprecated)
- `xai/grok-4-1-fast-non-reasoning` (deprecated)
- `xai/grok-4-fast-reasoning` (deprecated)
- `xai/grok-4-fast-non-reasoning` (deprecated)
- `xai/grok-code-fast-1` (deprecated)
- `xai/grok-4-0709` (deprecated)
- `xai/grok-3` (deprecated)
- `xai/grok-imagine-image-pro` (deprecated premium media capacity)

Default posture:

- Prefer current Grok text models only for explicitly selected bounded xAI work
  without unpriced server-side tools.
- Generic `grok`, `grok-flagship`, and `grok-reasoning` aliases resolve to
  `grok-4.7`. Explicit `grok-4.6` still resolves to `grok-4.6`. Quick and
  fact-check routing retains Grok 4.3 because it is cheaper.
- Grok Build 0.1 retired on 2026-11-19. xAI named no successor. Historical
  `grok-code-fast`, `grok-code-fast-1`, and dated alias settle against the same
  $1/$2 standard rate and $0.20 cached-input rate.
- Grok 4.20 multi-agent dispatch is gated because its fan-out is not yet
  covered by one durable parent reservation.
- Legacy Grok IDs and `xai/grok-imagine-image-pro` remain in the registry as
  deprecated migration entries. They are excluded from active web benchmark
  target counts and must not be promoted as defaults.
- xAI image generation is premium capacity. Deepr must not call it for
  background portraits, demo data, profile refresh, or screenshots.

Manual verification:

- Models: <https://docs.x.ai/developers/models>
- Pricing: <https://docs.x.ai/developers/pricing>
- Grok 4.6: <https://docs.x.ai/developers/models/grok-4.6>
- Grok Build 0.1: <https://docs.x.ai/developers/models/grok-build-0.1>

### Anthropic Claude

Environment variable: `ANTHROPIC_API_KEY`

Registered IDs:

- `anthropic/claude-opus-5-5`
- `anthropic/claude-sonnet-5-5`
- `anthropic/claude-haiku-5-5`
- `anthropic/claude-fable-5-2`
- `anthropic/claude-fable-5-1` (preview-only)
- `anthropic/claude-fable-5`
- `anthropic/claude-sonnet-5`
- `anthropic/claude-opus-5`
- `anthropic/claude-opus-4-8`
- `anthropic/claude-opus-4-7`
- `anthropic/claude-opus-4-6`
- `anthropic/claude-opus-4-5` (deprecated, retires 2027-01-22; successor `claude-opus-5-5`)
- `anthropic/claude-sonnet-4-6`
- `anthropic/claude-sonnet-4-5` (deprecated, retired 2026-11-30; successor `claude-sonnet-5-5`)
- `anthropic/claude-haiku-4-5`

Default posture:

- `claude-sonnet-5-5` is the balanced Anthropic chat and synthesis default.
  `claude-sonnet` and `claude-5-sonnet` resolve to it. Explicit
  `claude-sonnet-5` stays that id.
- `claude-opus-5-5` is the Anthropic research default. `claude-opus` and
  `claude-5-opus` resolve to it. Explicit `claude-opus-5` stays that id.
- `claude-haiku-5-5` is the fast tier. `claude-haiku` resolves to it.
- `claude-fable-5-2` is the current frontier tier. Select it deliberately.
  `claude-fable` resolves to it. `claude-fable-5-1` stays preview-only.
- Adaptive-thinking capable models are handled by the Anthropic provider. Do
  not hardcode unsupported sampling or thinking parameters outside the provider
  adapter.
- Anthropic product-surface features and API model availability are not the
  same thing. Register only Messages API models whose pricing and usage buckets
  Deepr can settle.

Manual verification:

- Models: <https://platform.claude.com/docs/en/about-claude/models/overview>
- Pricing: <https://platform.claude.com/docs/en/about-claude/pricing>
- Sonnet 5 migration notes:
  <https://platform.claude.com/docs/en/about-claude/models/whats-new-sonnet-5>
- Extended and adaptive thinking:
  <https://platform.claude.com/docs/en/build-with-claude/extended-thinking>

### OpenRouter Preview Catalog

The current-key check uses a hidden prompt by default. For an explicit local
workflow, put `OPENROUTER_API_KEY=...` in the checkout-local `.env` and add
`--from-env`; Deepr uses a quarantined process copy when available or parses
only that key from the bounded file without exporting it. It does not
unquarantine or export the key, pass it to a child process, or construct an
inference client. The repository ignores `.env`, but operators must still keep it out of
backups, logs, screenshots, and shared archives. An OS credential store is the
preferred future long-lived source.

On 2026-12-21, `deepr providers openrouter-check --json` verified all 13 active
routes across OpenAI, Anthropic, Google, xAI, Qwen, DeepSeek, and MoonshotAI
with exit 0, no API key, and zero paid requests
([2026-12-21 public receipt](validation/openrouter-2026-12-21.json)).
The earlier [2026-12-17 check](validation/openrouter-2026-12-17.json) refused
4 of 7 previous slugs; those 7 earlier slugs (`openai/gpt-5.6-sol`,
`anthropic/claude-sonnet-5`, `google/gemini-3.6-flash`, `x-ai/grok-4.6`,
`qwen/qwen3.8-flash`, `moonshotai/kimi-k3`, `deepseek/deepseek-v4-flash-0731`)
remain in the catalog with `deprecated=True` and explicit `successor` pointers
for historical settlement.
The attended path checks the requested route again after confirmation and
before any reservation. A failed check cannot trigger a replacement model.
Public metadata eligibility does not authorize inference (see the
[$0 attended smoke posture](validation/openrouter-attended-smoke-2026-12-21.md)).

| Model slug | Required endpoint metadata tag | Input / output cap per 1M | Cached input cap per 1M | Cache-write cap per 1M |
|---|---|---:|---:|---:|
| `openai/gpt-6.2-sol` | `openai` | `$2.00 / $10.00` | `$0.10` | `$2.50` |
| `openai/gpt-6-luna` | `openai` | `$0.10 / $0.50` | `$0.01` | `$0.125` |
| `openai/gpt-6.3-astra` | `openai` | `$8.00 / $40.00` | `$0.40` | `$10.00` |
| `anthropic/claude-sonnet-5.5` | `anthropic` | `$2.00 / $10.00` | `$0.10` | `$4.00` |
| `anthropic/claude-opus-5.5` | `anthropic` | `$4.00 / $20.00` | `$0.20` | `$8.00` |
| `anthropic/claude-haiku-5.5` | `anthropic` | `$0.50 / $2.50` | `$0.05` | `$1.00` |
| `google/gemini-3.8-flash` | `google-ai-studio` | `$0.75 / $3.75` | `$0.075` | `$0.05` |
| `google/gemini-helium` | `google-ai-studio` | `$1.50 / $7.50` | `$0.075` | `$0.00` |
| `x-ai/grok-4.7` | `xai/zdr` | `$2.00 / $6.00` | `$0.50` | `$0.00` |
| `qwen/qwen3.8-omni-flash` | `alibaba` | `$0.15 / $0.47` | `$0.016` | `$0.15` |
| `qwen/qwen4-max` | `alibaba/us-east-1` | `$1.425 / $4.275` | `$0.07125` | `$1.78125` |
| `deepseek/deepseek-v4.1-flash-1214` | `deepseek` | `$0.30 / $1.20` | `$0.006` | `$0.30` |
| `moonshotai/kimi-k3.1-pro` | `moonshotai/mxfp4` | `$2.00 / $10.00` | `$0.20` | `$0.00` |

Default posture:

- The model argument uses the exact portion after `openrouter/`, such as
  `openai/gpt-6-luna`. That slug is the default when
  `deepr research --provider openrouter` omits `--model`. All 13 active
  OpenRouter slugs remain explicit and preview-only.
- Catalog rates define preview caps for the proposed standard endpoint
  tags above, not the lowest route across OpenRouter. Base tags filter out
  opt-in service tiers (`/fast`, `/flex`, `/priority`, `/ultrafast`) and fail
  if an unexpected sibling non-tier endpoint appears.
  DeepSeek v4.1 Flash caps incorporate the conservative UTC-window pricing
  override.
- The checker bounds prompt, completion, cached input, cache-write, reasoning,
  and fixed-request pricing. It rejects negative discount markups, malformed or
  unknown pricing classes, and a fixed request charge above zero. Reasoning
  tokens remain inside the completion-token ceiling and are not double counted.
- The checker reads every reported cache-write price, including Claude's
  one-hour rate. Where endpoint metadata omits the field, the documented xAI
  and Moonshot free-write posture or DeepSeek prompt-equivalent rate is
  explicit. A changed nonzero metadata rate fails the check.
- OpenRouter's prompt/completion `max_price` fields do not cap cache writes.
  Preview estimates therefore add a full-input cache-write reserve to ordinary
  input, even when the upstream may charge only one bucket.
- All tools are disabled. Automatic model routing, expert routing, benchmark
  evaluation, model fallbacks, and provider fallbacks cannot select these
  entries.
- Catalog entries stay excluded from automatic routing. Attended
  `deepr research --provider openrouter --model <slug>` can run one pinned
  completion after wallet credits and `deepr budget authorize openrouter`.
  That request pins one upstream provider, disables fallback, requires
  parameter support, sets `max_price` to no more than the registered prompt,
  completion, and zero fixed-request rate, sends `X-OpenRouter-Cache: false`
  and `X-OpenRouter-Metadata: enabled`, and omits service tiers, media,
  explicit prompt-cache controls, paid server features, and deprecated usage
  opt-ins. MCP, schedules, and automatic fallback stay blocked.
- `deepr providers openrouter-check` makes up to 13 pinned public metadata
  requests with no key, no redirects, no ambient proxy, bounded response bytes,
  and strict duplicate-key rejection. This no-key endpoint behavior is observed,
  not authenticated dispatch authority. The check fails nonzero if the matched
  route set, status, reachable prices, required parameters, or context drift.
- `deepr providers openrouter-key-check --required-headroom 5` prompts without
  echo for one key. Add `--from-env` only to opt into the bounded local secret
  source. The command makes one read-only current-key request and requires a
  finite limit at or below the Deepr ceiling in force, sufficient remaining
  headroom, reconciling usage counters, and a live expiry when one is
  configured. A non-renewing total cap is accepted. Lifetime usage is preserved
  separately and may exceed the current month's usage. `deepr keys check
  --provider openrouter` uses the stored or quarantined key and does not take a
  key argument. `deepr budget authorize openrouter` binds a control-eligible
  key limit as hard-stop evidence. This check does not fire inference.
- OpenRouter permits nullable limit and reset controls. The v2 sanitized
  observation preserves an observed `null`, reports missing or non-monthly
  authority as ineligible, and never renders an absent limit as zero spend.
- A future shared-capacity adapter must prove that no applicable BYOK key or
  account-enforced paid plugin exists. It must require direct, one-attempt,
  non-BYOK router metadata with no pipeline stage, default or null service tier,
  no cache status, search, fetch, media, or preset, and matching response and
  generation total cost. Neither metadata surface exposes the endpoint tag.

Manual verification:

- Model catalog: <https://openrouter.ai/docs/guides/overview/models>
- Provider routing: <https://openrouter.ai/docs/guides/routing/provider-selection>
- Router metadata: <https://openrouter.ai/docs/guides/features/router-metadata>
- Usage accounting: <https://openrouter.ai/docs/cookbook/administration/usage-accounting>
- BYOK routing: <https://openrouter.ai/docs/guides/overview/auth/byok>
- Service tiers: <https://openrouter.ai/docs/guides/features/service-tiers>
- Current-key limits:
  <https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key>
- Generation usage metadata:
  <https://openrouter.ai/docs/api/api-reference/generations/get-request-&-usage-metadata-for-a-generation>
- Prompt caching: <https://openrouter.ai/docs/guides/best-practices/prompt-caching>
- Response caching: <https://openrouter.ai/docs/guides/features/response-caching>
- Design: [openrouter-metered-gateway.md](design/openrouter-metered-gateway.md)

### Azure AI Foundry and Azure OpenAI

Environment variables:

- `AZURE_PROJECT_ENDPOINT` for Azure AI Foundry Agent Service.
- `AZURE_OPENAI_ENDPOINT` and `AZURE_OPENAI_KEY` for Azure OpenAI compatible
  deployments.

Registered Azure AI Foundry IDs:

- `azure-foundry/o3-deep-research`
- `azure-foundry/gpt-5`
- `azure-foundry/gpt-5-mini`
- `azure-foundry/gpt-4.1`
- `azure-foundry/gpt-4.1-mini`
- `azure-foundry/gpt-4o`
- `azure-foundry/gpt-4o-mini`

Default posture:

- Azure model availability is deployment and region dependent. The registry
  names Deepr-tested deployment targets, not every model Microsoft may expose
  in a given subscription.
- Azure Foundry retired `azure-foundry/o3-deep-research` on 2026-11-19; the row
  is deprecated. New Azure deep-research deployments should target
  `gpt-6.2-sol`. Historical deployment map keys, including `gpt-5.6-sol`,
  remain so old records still resolve. Azure keeps its own schedule for the
  other rows: `gpt-4o-2024-05-13` retires 2027-01-14, the GPT-5 family retires
  2027-02-09, and other `gpt-4o`/`gpt-4o-mini`/GPT-4.1 versions retire
  2027-04-14, later than the direct OpenAI API dates. Lifecycle lookups are
  provider-scoped, so automatic selection keeps Azure rows until their Azure
  date. Foundry dispatch stays gated until the agent run exposes the complete
  output and tool ceiling.
- Refresh Azure registry entries only after adapter behavior and deployment
  names are tested locally or in CI-like validation.

Manual verification:

- Azure OpenAI models:
  <https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure>
- Azure AI Foundry Agent Service:
  <https://learn.microsoft.com/azure/ai-foundry/agents/overview>
- Azure AI Services pricing:
  <https://azure.microsoft.com/pricing/details/cognitive-services/>

## Selection by Workload

| Workload | Preferred capacity order | Notes |
|----------|--------------------------|-------|
| Scheduled expert maintenance | Local admitted model, then observed non-metered plan quota | Background loops wait or stop when owned capacity is unavailable; automatic and explicit metered maintenance are gated. |
| Quick lookup or lightweight synthesis | Cheapest capable registered model from configured provider, or local/plan backend if admitted | Keep quality floor and budget estimate visible. |
| Large inline prompt analysis | A registered long-context model whose declared request bound fits its context window | Hosted file and vector context is gated; preview the complete inline envelope. |
| Deep research | Bounded OpenAI or Azure OpenAI research envelopes | Gemini managed research, xAI multi-agent, and Azure Foundry agents are registered but gated until their complete run cost is enforceable. |
| Expert consultation | Local or explicit plan query/consult; metered API council synthesis is preview-only | Production metered dispatch is blocked until authenticated account controls and current credential identity are proven; tools and streaming are not implied. |
| Portraits and images | Existing portrait or explicit local image endpoint | Paid portrait dispatch is gated. |

## Safe Refresh Workflow

1. Check official provider docs and pricing pages linked above.
2. Run `python scripts/discover_models.py --show-registry` to confirm current
   local entries.
3. Run `deepr providers list` to inspect the registered offline inventory
   (`deepr providers models` live discovery remains blocked until endpoint,
   proxy, retry, and account cost controls can be proven).
4. Update `src/deepr/providers/registry.py` for direct-provider contracts or
   `src/deepr/providers/openrouter_catalog.py` for preview-only OpenRouter
   routes. Keep model names, prices, context windows, and routing metadata in
   those registries.
5. Add or update provider-adapter tests when a model needs changed API
   parameters, thinking controls, streaming behavior, tool policy, or usage
   settlement.
6. Update docs qualitatively. Avoid duplicating exact prices outside the
   registry unless the text is explicitly a dated snapshot.
7. Rebuild and regenerate screenshots only from local/demo data. Do not use
   premium image APIs for docs or screenshots.
8. Run the no-key unit gate. Live provider validation stays explicit and
   opt-in.

## Cost and Capacity Policy

Deepr's default stance is no surprise bills:

- Local Ollama is `$0` marginal cost but still consumes hardware and must pass
  task-specific admission before automatic routing.
- Plan-quota CLIs are treated as non-metered only when auth mode and quota
  observation support that claim. A CLI authenticated by an API key is refused
  as plan capacity.
- Metered provider APIs require estimates, reservations, budget ceilings, and
  append-only settlement.
- Provider-reported usage is not optional for settlement. Missing or
  unpriceable usage must fail closed or use conservative registry pricing.
- Image generation is premium unless it is a local endpoint. Background
  profile updates and screenshots should reuse existing portraits or local
  demo assets.

## Known Gaps

- The model-freshness loop is still manual. The roadmap keeps the automated
  periodic discovery and opt-in registry update flow open.
- Azure model availability is region and deployment specific. Registry support
  should lag official listings until deployment behavior is verified.
- Provider docs may expose invitation-only, preview, or product-surface models
  that Deepr should not register until API behavior, pricing, and safety gates
  are clear.
- Registry support does not imply automatic routing. A model becomes an
  automatic candidate only when backend capability declarations, quality
  priors, budget gates, usage settlement, and tests support the task.

## See Also

- [FEATURES.md](FEATURES.md) - feature guide with model-related commands
- [CAPACITY.md](CAPACITY.md) - local, plan-quota, metered API, and scheduler
  capacity rules
- [BENCHMARKS.md](BENCHMARKS.md) - scoring and model-quality evidence
- [../ROADMAP.md](../ROADMAP.md) - active model-freshness and capacity work
