# Model Currency Review - 2026-12-14

Reviewed against primary provider documentation on 2026-12-14. This note updates
[model-currency-2026-12-07.md](model-currency-2026-12-07.md) and resolves the
script currency and Azure Foundry retirement-date drift tracked in #388.

## Summary of Changes

1. **OpenAI (`gpt-6.3-astra`):**
   - OpenAI released `gpt-6.3-astra` on 2026-12-11 (`$8.00` input, `$0.40`
     cached input, `$40.00` output, `$10.00` 30-minute cache write, `$20.00`
     12-hour cache write; 1,050,000 context window, 922,000 max input, 128,000
     max output; prompts above 272,000 input tokens apply 2x input/cached and
     1.5x output).
   - Registered `openai/gpt-6.3-astra` in `reviewed_catalog.py`,
     `registry_pricing.py` (272K long-context tier), `quality_priors.py`,
     `openai_provider.py`, `azure_provider.py`, `azure_foundry_provider.py`,
     `config.py`, `api/app.py`, `web/app.py`, `research_planner.py`, and
     `research_reviewer.py`.
   - Promoted `gpt-6.3-astra` as the explicit flagship slot in advertised CLI
     choices, deploy allowlists, and dashboard selectors while keeping
     `gpt-6.2-sol` (`$2/$0.10/$10`) as the default research model and retaining
     `gpt-6.2-astra` as a priced, selectable row.
   - Confirmed direct OpenAI shutdown dates: `gpt-5`, `gpt-5-mini`, `gpt-5-nano`,
     and `o3` shut down 2026-12-11; `gpt-4.1`, `gpt-4.1-mini`, `gpt-4o`, and
     `gpt-4o-mini` shut down 2027-01-14.

2. **Azure AI Foundry retirement schedule (#388):**
   - Corrected `gpt-4o-2024-05-13` retirement on Azure Foundry from `2026-12-09`
     to `2027-01-14` in `routing/deprecation.py` and `providers/registry.py`.
     Previously `is_shutdown("gpt-4o-2024-05-13", provider="azure-foundry")`
     wrongly returned `True` starting 2026-12-09.
   - Other Azure Foundry schedules remain unchanged: `o3-deep-research` retired
     2026-11-19, `gpt-5` family retires 2027-02-09, and `gpt-4o`/`gpt-4o-mini`/
     `gpt-4.1` retire 2027-04-14.
   - Threaded `provider` through `get_cached_input_pricing`,
     `get_resolved_model_contract_identity`, `UsageStats.calculate_cost*`,
     `provider_completion`, `metered_call`, `research_bounds`, and CLI
     `model_note` so Azure Foundry contracts never resolve to direct OpenAI rows
     or OpenAI dates.

3. **Anthropic, Google Gemini, xAI Grok, and OpenRouter:**
   - Anthropic active lineup unchanged (`claude-fable-5-2`, `claude-opus-5-5`,
     `claude-sonnet-5-5`, `claude-haiku-5-5`; `claude-sonnet-4-5` retired
     2026-11-30; `claude-opus-4-5` retires 2027-01-22). Fixed
     `AnthropicProvider._cache_rates_for_model` prefix overbilling and
     multi-turn Pydantic content-block serialization.
   - Google Gemini active lineup unchanged (`gemini-4-carbon`, `gemini-4-neon`,
     `gemini-4-hydrogen`, `gemini-3.8-flash` keeping Jan 2027 conservative caps,
     `gemini-3.5-flash-lite`; `gemini-4-argon` deprecates 2026-12-15 and routes
     to `gemini-4-carbon`). `gemini-4-live` and `gemini-4-live-translate` are
     real-time audio streaming models outside Deepr's text/research registry.
   - xAI active flagship remains `grok-4.7` (`$2/$0.50/$6`, 500K context, 2x at
     200K+); `grok-build-0.1` retired 2026-11-19.
   - OpenRouter attended completion requests now pin `provider.only`,
     `provider.data_collection: "deny"`, and `provider.max_price.request: 0.0`,
     and omit `temperature` for models rejecting custom sampling parameters.

4. **Benchmark and discovery scripts (#388):**
   - `scripts/benchmark_models.py` drops retiring/shut-down `gpt-4.1`,
     `gpt-4.1-mini`, `gpt-5-mini`, `o3`, and `gemini-4-argon` from default and
     validation lists, moves judge preference to `openai/gpt-6-luna` /
     `anthropic/claude-haiku-5-5`, adds Gemini 4 thinking headroom and
     `grok-4-7 -> grok-4.7` API mapping, and persists `judge_model` in saved
     benchmark JSON and JSON reports.
   - `scripts/discover_models.py` replaces retired/retiring defaults with
     `grok-4.3`, `gpt-6-luna`, and `claude-haiku-5-5`, and applies
     `compatible_chat_kwargs` so GPT-6 payloads use `max_completion_tokens`.

5. **Dependency majors (#335 status as of 2026-12-14):**
   - Locked SDKs: `openai 3.26.0`, `anthropic 1.11.0`, `google-genai 3.6.1`,
     `azure-ai-projects 2.8.0`, `azure-ai-agents 1.2.0b6`, `httpx2 2.13.1`.
   - Remaining upstream blockers stay documented in #335: `anthropic 2.20.0`
     introduces `opentelemetry-api`, `typescript 7.0.2` falls outside
     `@typescript-eslint/eslint-plugin 8.75.0` peer range (`<6.1.0`), and
     `@tanstack/react-table 9.3.1` introduces `@tanstack/react-store`.
