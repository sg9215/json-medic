# Defect Taxonomy and Consent Tiers

Every defect json-medic can diagnose carries a stable code, a tier, and a
precise contract. Codes are part of the report schema (`schema:
json-medic/report@v1`) and are pinned by tests; new codes are only added,
never renumbered.

## Tiers

| Tier | Meaning | Consent |
|---|---|---|
| SAFE | Syntax-level repair or a fully-recorded data change with an unambiguous fix | auto-applied, always recorded |
| RISKY | Interprets string boundaries, deletes bytes, or drops data | `--consent CODE` required (exit 4 without it) |
| CRITICAL | Damage that cannot be repaired honestly | refused (exit 3), nothing written |

## SAFE treatments (auto-applied)

| Code | Defect | Treatment contract |
|---|---|---|
| J00 | BOM / UTF-16 / UTF-32 encoding transcode | decode, strip the BOM, record the encoding. **Latin-1 fallback is RISKY** (see below) |
| J01 | unquoted object key (`{name: 1}`, `{1: "a"}`) | key quoted verbatim; numeric keys stringified |
| J02 | trailing comma before a close bracket | comma removed |
| J03 | non-standard string delimiter (`'x'`, smart quotes) | delimiter replaced; content preserved byte-for-byte |
| J04 | comments (`//`, `/* */`, `#`) | comment removed outside strings only |
| J05 | non-standard literal (`NaN`, `Infinity`, `-Infinity`) | normalized to `null`, flagged value-affecting |
| J06 | duplicate object key | keep-last (matches Python/JS parsers); every earlier value's scalars flip to `dropped` in the ledger |
| J07 | missing colon between key and value | colon inserted |
| J08 | missing comma between members/elements | comma inserted |
| J09 | raw control characters inside strings | escaped; value preserved exactly |
| J11 | unterminated string at end of input | closed at end of input; content preserved |
| J12 | truncated tail (EOF mid-structure) | containers closed; dangling partial tokens dropped and each recorded. Truncated numbers (e.g. `12.`) are dropped, never completed - completing them would fabricate digits. Containers that completed zero members do not survive as `{}`/`[]` |
| J14 | unquoted bareword value (`ok`, `2026-12-01`, `1.2.3`) | quoted verbatim as a string - never guessed into a number or boolean |
| J15 | non-standard number literal (`0x1F`, `007`, `+5`) | normalized; valid JSON numbers (`1e5`, `-0.5`) are never touched |
| J20 | JSONL line quarantined | line moved to the quarantine sidecar with its line number and defect codes |
| J21 | mismatched close bracket (`]` closes `{`, `}` closes `[`) | treated as the closer |
| J22 | markdown code fence wrapper (` ```json ... ``` `) | wrapper removed only when BOTH fences exist |

## RISKY treatments (require `--consent`)

| Code | Defect | Why consent is required |
|---|---|---|
| J00* | latin-1 fallback decode (bytes are not valid UTF-8) | latin-1 maps every byte but the interpretation of high bytes is ambiguous |
| J10 | unescaped inner quote in a string (`"He said "hi" and left"`) | the repair heuristic decides where the string really ends - a boundary decision that can re-bind data |
| J13 | trailing garbage beyond the first top-level value | cutting DELETES those bytes; a tail that parses as complete JSON documents is refused as J19 instead, because that is data, not garbage |
| J16 | key with no value mid-document (`{"a": , }`) | dropping the pair DELETES the key; no value is invented (never `null`) |

### The J10 boundary policies

J10 cases are parsed under two deterministic interpretations and the
engine picks carefully:

- **Structural (A)**: an inner quote only closes the string before
  `,` `}` `]` `:` `(` `[` `{` or EOF. Correct for prose with unescaped
  quotes (`"He said "6 feet" tall"` keeps its inner quotes as data).
- **Value-lookahead (B)**: a quote also closes before a value start
  (digit, `"`, `-`). Correct for `{"a" 1, "b" [2]}`-class damage where A
  would swallow the rest of the document into one giant key.

A is tried first. B replaces A **only** when B needs no interpretation
guesses (no J10 boundary decisions and no J01 value-to-key conversions),
so prose is never silently re-bound. If A parses with J10 candidates and
B does not strictly dominate, the J10 consent gate fires (exit 4) with
previews of the boundary decision.

Known limitation: `["a" 1]` (missing comma, string directly before a
number) is auto-fixed under B; equivalent ambiguity that B cannot bound
cleanly surfaces as a J10 gate instead of a silent guess. The worst case
is an explicit refusal - never a silent mangling.

## CRITICAL refusals (exit 3, nothing written)

| Code | Defect |
|---|---|
| J17 | empty or whitespace-only document - no data exists, and `{}` would be fabrication |
| J18 | binary or non-text content (NUL bytes, known binary signatures, garbage bytes, prose, nesting deeper than 200) |
| J19 | multiple top-level documents - data, not garbage; re-run with `--format jsonl` / `salvage` |
| (J16/J13 pending) | any RISKY gate that the user has not consented to exits 4 with a plan instead |

## Value-affecting vs syntax-only

Treatments flagged `value_affecting: true` in the report (J05, J06, J12
drops, J13 cuts, J16 drops) change or delete data. Everything else is
syntax-level: the surviving values decode to exactly the source bytes.
The report's accounting section quantifies all of them:

```
scalars discovered == kept + normalized + dropped   (must balance)
```
