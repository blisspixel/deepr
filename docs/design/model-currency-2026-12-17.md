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

## Catalog and execution

The [OpenAI model guide](https://developers.openai.com/api/docs/guides/latest-model)
lists GPT-6.3 Astra. Keep the existing explicit flagship and GPT-6.2 Sol
research default. Persistent reasoning, audio, video inspection and organization
webhook management carry separate permissions and budgets. None are enabled.
The [Claude model overview](https://platform.claude.com/docs/en/about-claude/models/overview)
and [Grok model list](https://docs.grok.com/developers/models) continue to
support the registered text choices. A [Grok ramp limit](https://docs.grok.com/developers/release-notes)
does not authorize retries or switching providers.
