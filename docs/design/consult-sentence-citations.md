# Design: Sentence-level consult citations and measured local checker (#456)

Status: design + measured First Check (2026-12-22).

## Scope

Extend `deepr`'s existing packet manifest (`delivery_manifest`) through the
generated consult answer without changing verification authority or gating
meaning behind lexical rules:

1. **Short per-prompt aliases (`[P1]`, `[F1]`, `[S1]`).** When citation aliases
   are active (`--cite-sentences` / `citation_aliases_scope(True)`), each
   delivered packet block in `build_synthesis_packet` receives a globally unique
   short alias across the contributors in that prompt (`P*` for `position:*`,
   `F*` for `finding:*`, `S*` for `window:*` and `reference:*`). The packet
   manifest records `block_aliases` mapping each alias to `{key, expert, label}`.
2. **Deterministic form check (`answer_citations`).**
   `src/deepr/experts/consult_citations.py::audit_answer_citations` parses
   bracketed keys in the answer, resolves them against `block_aliases`, records
   `unknown_aliases`, `unknown_alias_rate`, `cited_sentence_count`, and
   `uncited_claim_sentences`, and marks `label = "form_check_only_not_entailment"`.
   Resolving an alias checks form only and never sets `verified`, blocks an
   answer, or alters confidence.
3. **Word-cap accounting (`admit_response_form`).** When `block_aliases` are
   supplied, valid delivered bracketed aliases (`[P1]`, `[F1]`, `[S1]`) are
   excluded from the visible word count before checking `Answer in at most N words.`
   (`counting_rule = "visible-whitespace-tokens-excluding-aliases-v1"`), while
   raw whitespace counting remains unchanged when aliases are inactive.
4. **Human vs JSON rendering (`render_consult`).** Terminal rendering defaults
   to numbered footnotes (`citation_style="footnotes"`), mapping cited aliases in
   order of appearance to `[1]`, `[2]` with a `Sources:` footer while keeping
   raw tags and `answer_citations` untouched in JSON/MCP payloads. Callers may
   also choose `hidden` or `inline`.
5. **Advisory purpose-trained checker (`granite3-guardian:8b`, Apache 2.0).**
   `maker_checker.py` adds a `checker_template` parameter (`"auto"`,
   `"disconfirm"`, `"granite-guardian"`). Models matching `granite*guardian`
   use Granite Guardian's native `[system="groundedness", user=evidence,
   assistant=claim]` chat format, mapping `No` (no groundedness harm risk) to
   `supported=True` and `Yes` (risk detected) to `supported=False`. On local
   $0 evals (2026-12-22), `granite3-guardian:8b` beat the always-reject
   baseline across all three benchmarks (`100.0%` vs `70.0%` curated 50,
   `100.0%` Deepr-labeled 16, `68.0%` / `68.43%` balanced vs `51.0%` / `50.0%`
   always-reject on 100 HaluBench rows). Because its HaluBench false-support
   rate is `52.94%`, optional sentence-pair checks (`--check-citations`) remain
   advisory and are labeled `"supported by the delivered passage according to
   <checker>"`, never `"verified"`.
