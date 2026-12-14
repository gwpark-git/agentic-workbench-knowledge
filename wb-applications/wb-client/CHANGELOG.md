# Changelog

## 0.2.5

Read effective model and capacity settings for the selected Thread with
`Session.configuration()`. Earlier paired endpoints return their existing capacity quote.

## 0.2.4 — negotiated capacity and public activity

Paired v2 peers support destination-bound capacity, staged text, exact-action ACK recovery, complete terminal result pages and request-based public activity. Historical v1 methods keep their wire semantics.

## 0.2.3 — transport recovery candidate

- Recover native identity from the validated Events snapshot when transport fails after a complete reply.
- Preserve the known request hash and identity while adding validated recovery evidence.
- Keep a mismatched Submit acknowledgement uncertain and retain the original request hash for reconciliation.

## 0.2.2 — independent release candidate

- Document the public Python and wire v1 contracts and frozen-release test procedure.
- Validate queue acknowledgement and mutation uncertainty by operation and match known request hashes.
- Reject malformed recovery records, nonfinite JSON and duplicate or changed terminal messages.
- Accept explicit literal sbx executable, effective HostName and HostKeyAlias settings.
- Make examples safe to import and document the staged Host verification and release boundaries.

## 0.2.1

Pin terminal Artifact descriptors and reconcile Session resume and lost ACKs
without replay. Add the separately selected Sandbox SSH route and Host probe stages.
