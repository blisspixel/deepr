# Provider review, 2026-12-17

## Gemini Interactions

The [Deep Research example](https://ai.google.dev/gemini-api/docs/deep-research)
reads the final model step. The [Interactions API](https://ai.google.dev/gemini-api/docs/interactions)
can return the user input, tool calls, and intermediate messages alongside it.
Reading only the old `outputs` array loses the report. Reading every text
block risks presenting a prompt or a draft as the answer.

Read the final model output and its URL annotations together. Fall back to
the SDK's output text when steps are absent, then support older output
records. Count disclosed search queries separately from citations. Reject a
completed response without a report. End polling on cancellation, failure,
budget exhaustion, or a request for further action. Perform cleanup once.
Do not grant continuation, additional attempts, or metered dispatch.
Test with SDK objects constructed offline, including a non-answer step.

The [Gemini changelog](https://ai.google.dev/gemini-api/docs/changelog)
confirms existing projects' Argon requests route to Carbon at Carbon rates.
New projects cannot use Argon. Keep its historical pricing and block selection.
The new Live models require a streaming transport outside this text adapter.

Google still documents both `deep-research-preview-04-2026` and
`deep-research-max-preview-04-2026`. Deepr's two existing aliases select Max.
Both agents run an autonomous loop with variable cost. Keep the standard
agent outside the selectable set until a request ceiling can be enforced.
Do not substitute Max for an unregistered agent ID.

## Catalog and execution

The [OpenAI model guide](https://developers.openai.com/api/docs/guides/latest-model)
lists GPT-6.3 Astra. Keep the existing explicit flagship and GPT-6.2 Sol
research default. Persistent reasoning, audio, video inspection and organization
webhook management carry separate permissions and budgets. None are enabled.
The [Claude model overview](https://platform.claude.com/docs/en/about-claude/models/overview)
and [Grok model list](https://docs.grok.com/developers/models) continue to
support the registered text choices. A [Grok ramp limit](https://docs.grok.com/developers/release-notes)
does not authorize retries or switching providers.

## Compatibility tracking

A second check against the [published SDK metadata](https://pypi.org/pypi/anthropic/2.22.0/json)
and the [supported TypeScript range](https://typescript-eslint.io/users/dependency-versions/)
confirmed the two constraints below. The latest SDK still requires
`opentelemetry-api` and the parser range still excludes TypeScript 7.
No extra dependency or change in dispatch authority was introduced.

[Issue #335](https://github.com/blisspixel/deepr/issues/335) requires no
new dependencies. The lock advances to the last compatible Anthropic 1.13.0.
Subsequent releases through 2.22 add a required OpenTelemetry API dependency
(see the [SDK manifest](https://github.com/anthropics/anthropic-sdk-python/blob/main/pyproject.toml)
and [tracing changes](https://github.com/anthropics/anthropic-sdk-python/pull/2056)).
Keep the existing major boundary while that dependency is mandatory.
This holds the development lock only. The existing published wheel range
also permits 1.17.0, which a clean Windows install resolved with the API
package. No exporter, collector or tracing configuration is added here.
Recheck this hold by 2027-01-15 against new SDK releases and the issue's scope.

The dashboard has no imports of Framer Motion or React Table. Removing both
clears the unused major-version requirements. The installed TypeScript ESLint
peer range ends below 6.1. Keep TypeScript 6 pending
[upstream support for 7](https://github.com/typescript-eslint/typescript-eslint/issues/13294).
Recheck by 2027-01-15 with the peer requirements, test transpilation, strict
type checks, production build and browser checks. Monthly grouped updates
are already configured.

## Compatibility recheck, 2026-12-22 (#335)

Rechecked PyPI and npm registries on 2026-12-22:

- **Anthropic SDK:** `anthropic 2.25.0` (and every `1.14.0+` release checked)
  still declares `opentelemetry-api<2,>=1.1.0` as a mandatory dependency.
  Keep `anthropic` locked at `1.13.0` (`pyproject.toml` retains
  `>=1.11.0,<2.0.0`, no `opentelemetry-api` added to `uv.lock`).
- **TypeScript 7:** `@typescript-eslint/parser` and
  `@typescript-eslint/eslint-plugin` `8.77.0` (`latest` and `canary`
  `8.77.1-alpha.0`) still specify `typescript: >=4.8.4 <6.1.0`. Keep
  `typescript` at `^6.0.3` until TypeScript ESLint supports 7.x.
- **Compatible updates landed:** synced `uv.lock` (`openai 3.75.0`,
  `google-genai 3.12.0`, `pydantic 2.14.4`, `playwright 1.66.1`, `ddgs 9.16.1`,
  `boto3 1.45.7`, `pytest 9.2.0`, `mypy 2.5.0`, `ruff 0.17.8`, `pip 26.3.1`,
  and Azure/Flask patch/minor releases) and `src/deepr/web/frontend`
  (`axios 1.23.0` clearing `GHSA-6746-99mh-37fc`, `es-toolkit 1.54.0` clearing
  `GHSA-mc5p-3gj7-h877`, `postcss-selector-parser 7.2.1`
  clearing `GHSA-67xj-gfww-g738`, `react 19.3.1`, `vite 8.4.5`,
  `eslint 10.17.0`, `playwright 1.66.1`), with `pip-audit` and `npm audit`
  reporting zero vulnerabilities. Recheck both remaining upstream holds by
  2027-01-31.
