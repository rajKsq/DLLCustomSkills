# Data protection: when to mask, and how

## Which data needs masking

The approach says: always mask personal data when it's captured, before it reaches the repo or any AI model.

| Source | Mask? | Where it may go |
|---|---|---|
| **Production** (tracking export, recording proxy, logs, live copies) | **Yes, inside the client network, before it leaves** | Raw data stays on the runner; masked copies go out. |
| Test-environment traffic | **The client decides** (record it in `decisions.md`). Always `scan` it: test environments are often loaded with copies of production data. | Repo, CI, AI assistants, once the decision is recorded. |
| Client samples, synthetic inputs | No, if they hold no real personal data. Scan them anyway. | Repo, CI, AI assistants |

## How masking works (`bt2node mask`)

- **Deterministic.** The same value always gets the same pseudonym, so joins, lookups and correlation still line up. The key (`BT2NODE_MASK_KEY`) is held by the client and never written to files.
- **Keeps the format.** Letters stay letters and digits stay digits. Length and punctuation are kept.
  - Masked card numbers (`luhn`) still pass the Luhn check. They start with 0, which no card issuer uses, so the scan doesn't mistake them for real cards.
  - Masked emails keep their shape.
- **What to mask:**
  - Prefer `"default": "token"` with an explicit **keep-list** of codes, enumerations, IDs the flow needs and non-personal amounts. Masking a code that drives routing or validation changes the flow.
  - Keys that are looked up in reference data must be masked the same way in that reference data. If that's impractical, produce the expected results on raw data inside the network and mask afterwards.
- **What gets walked:** bodies, context properties, file names, SOAP headers, CDATA, and XML embedded inside other XML.

## The scan is a backstop, not proof

- `scan` (and the scan after `mask`) finds emails, card numbers, IBANs and phone numbers, plus any terms you list with `--terms`, such as known customer names. It stops an export (exit code 3) if anything is left.
- It **cannot** find names, addresses or free-text personal data on its own. That's why `default: token` and a reviewed keep-list matter more than the scan.
- **Validate masked XML** against its schema before export. Masking must not make messages invalid.

## Rules people must agree up front

- **Pseudonymised data is still personal data** under GDPR. The client confirms the legal basis before masked production data is used with Copilot or Claude.
- **GitHub Copilot's content exclusion is not a security boundary.** Don't rely on it.
- **Raw production logs stay inside the network:** WCF message logs, adapter traces and recording-proxy captures.
