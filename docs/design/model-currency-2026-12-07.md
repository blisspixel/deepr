# Model currency, 2026-12-07 (#377)

Decision before implementation: register `gpt-6.2-sol`, `gpt-6.2-astra`,
`gemini-4-neon`, and `gemini-4-hydrogen`, move OpenAI new-request defaults,
allowlists, Azure Foundry deep research default, and retiring `gpt-5`/`o3`
successors onto `gpt-6.2-sol` (with `gpt-6.2-astra` as explicit flagship), and
mark `gemini-4-argon` deprecated effective 2026-12-15 with `gemini-4-carbon` as
successor. Preserve all historical rows and prices so old records still settle.
Do not silently rewrite explicit requests (`auto_migrate=False`). Do not change
embedding models or widen metered dispatch authority.

## Current ids (checked 2026-12-07)

- **OpenAI:**
  - `gpt-6.2-sol` ($2.00 input, $0.10 cached input, $10.00 output, $2.50 30-min
    cache write per 1M tokens; 1.05M context, 128K max output; >272K long-context
    tier doubles input/cache and 1.5x output). New research default, shipped
    preview baseline, Azure Foundry deep research deployment default, and
    successor for `gpt-5` and `o3` (shutting down 2026-12-11).
  - `gpt-6.2-astra` ($8.00 input, $0.40 cached input, $40.00 output, $10.00
    30-min cache write per 1M tokens; 1.05M context, 128K max output; >272K
    long-context tier). Explicit flagship, never the silent default.
  - `gpt-6.1-terra` ($1/$0.05/$5) and `gpt-6-luna` ($0.10/$0.01/$0.50) stay in
    the current four-model OpenAI choice set. `gpt-6.1-sol` and `gpt-6-astra`
    remain priced and explicitly accepted for historical continuity.
- **Google Gemini:**
  - `gemini-4-argon` is marked `deprecated=True` in the capability registry and
    recorded in `DEPRECATION_REGISTRY` with sunset `2026-12-15` and successor
    `gemini-4-carbon` (`auto_migrate=False`, `match_prefix=False`). Effective
    2026-12-15, Google AI Studio drops `gemini-4-argon` and API requests
    automatically route to `gemini-4-carbon` at Carbon rates. Marking it
    deprecated excludes it from automatic selection immediately while keeping
    historical pricing intact.
  - `gemini-4-neon` ($3.00 input, $0.15 cached input, $15.00 output per 1M
    tokens; 1,048,576 context, 65,536 max output) and `gemini-4-hydrogen`
    ($1.50 input, $0.075 cached input, $7.50 output per 1M tokens; 1,048,576
    context, 65,536 max output) are registered as selectable Gemini 4 models
    using `thinking_level` (`LOW`/`MEDIUM`/`HIGH`).
  - `gemini-4-carbon` stays the Pro alias target; `gemini-3.8-flash` and
    `gemini-3.5-flash-lite` keep their existing defaults.
- **Unchanged (verified 2026-12-04 / 2026-12-07):**
  - Anthropic (`claude-fable-5-2`, `claude-opus-5-5`, `claude-sonnet-5-5`,
    `claude-haiku-5-5`; Opus 4.5 and Sonnet 4.5 deprecated).
  - xAI (`grok-4.7`, `grok-4.3`; `grok-build-0.1` and `grok-code-fast-1`
    retired with no replacement).
  - Embeddings (`text-embedding-3-small`).

## Rejected alternatives

- Leaving `gemini-4-argon` active until 2026-12-15 would let automatic routing
  pick an id that silently redirects to Carbon days later.
- Setting `auto_migrate=True` on `gemini-4-argon` or `gpt-5`/`o3` would silently
  substitute another model on explicit user requests.
- Using `gpt-6.2-astra` as the silent default would quadruple default research
  token cost relative to `gpt-6.2-sol`.
- Deleting `gpt-6.1-sol` or `gpt-6-astra` rows would break settlement and
  explicit historical requests.

Primary sources:

- <https://developers.openai.com/api/docs/models>
- <https://developers.openai.com/api/docs/deprecations>
- <https://ai.google.dev/gemini-api/docs/models>
- <https://ai.google.dev/gemini-api/docs/pricing>
- <https://ai.google.dev/gemini-api/docs/deprecations>
