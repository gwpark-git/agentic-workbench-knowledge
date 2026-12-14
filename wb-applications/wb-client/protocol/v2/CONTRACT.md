# Paired capacity and public activity

The envelope selects `wb.python.remote.v2` and retains the correlated ID, operation, arguments, result/error structure and 64 KiB input framing of v1. The endpoint remains the sole authority for the authenticated principal's permitted Profile and Thread. Validating v1 clients continue using v1 exclusively. Unsupported v2 discovery on a v1-only peer carries its original v1 correlated error. An authorization denial must never trigger downgrade.

| Operation | Request and result |
|---|---|
| session.capacity | Profile, thread_id and session_id. Returns the effective quota vector, role, policy revision, units of bytes/count/tokens and destination binding. Native remaining input may be unknown. |
| request.prepare | Destination tuple, policy revision, action UUID, explicit resume boolean, full byte length and SHA-256. Creates an expiring stage or returns the state of that exact action. Conflicting repeated definitions fail. |
| request.chunk | Same binding, zero-based 32768-byte-aligned offset, strict base64 bytes and chunk SHA-256. Repeated identical chunks are idempotent. Validate aggregate allocation before accepting data. |
| request.commit | Same binding and resume choice. For a small request, includes an inline request object. Otherwise requires all staged bytes and the aggregate digest. Canonical selected data is compact sorted UTF-8 JSON with fields schema=wb.python.v2, message and ordered context strings. Returns the ordinary native ACK and complete selected hash. |
| request.lookup / request.discard | Look up a committed ACK without another submission, or discard a stage that has not committed. A commit can be unresolved after interruption. Never infer absence or permission to replay. |
| request.result_page | Handle, byte offset and original digest (null only for initial read). Returns the exact total and chunk digest, content digest, base64 part and live Thread state. Validate the complete logical terminal result. |
| request.activity | Admitted request.events scope, owned handle and cursor/limit. Returns only eligible public events and coverage for that request. Its availability is independent of the expanded submit grant. |

The endpoint rechecks selection, authority, resource bounds, policy revision and the transaction binding. Separate receipts distinguish transfer from native acceptance. Staged data remains in the receiver's private staging storage until commit, discard or expiry cleanup. An already accepted Conversation may retain approved content under its operator and model policies. Neither the action UUID nor a hash grants retrieval rights. Output paging and staged transfer do not authorize any kernel/Host access, new transport command or extra Agent turn.

On paired Client 0.2.5 and endpoint 0.3.2 or later, `session.capacity` accepts
the optional literal `"model_settings": true`. The response contains the original
`capacity` quote and a `model_settings` object. It identifies the native model
and reasoning effort, configured model capabilities, requested/effective limits,
their sources and adjustments. Omitting the argument retains the original
v2 response shape. A correlated `invalid_contract` for this projection allows
the new Client to read ordinary capacity. Model changes invalidate pending
submissions. Recovery still checks the authorized principal and original
destination. [Client API](../../docs/API.org)
