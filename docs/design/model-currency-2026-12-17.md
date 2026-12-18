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
