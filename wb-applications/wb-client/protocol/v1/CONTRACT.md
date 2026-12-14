# wb public interface v1

This contract governs the independent Host Client and the Sandbox Endpoint.
The Client project owns the public Python API. Both maintainers review changes
to the shared wire contract. The Sandbox Endpoint owns its implementation and
maps internal Workbench operations to the published fields. Operators own
deployment and admission. The installed agent provider, queue implementation,
plugins, templates, private policy and native RPC schemas are internal.

| Identifier | Purpose |
| --- | --- |
| `wb.python.remote.v1` | Closed request and response envelopes and operations |
| `wb.python.v1` | Explicit request text/context and canonical hash preimage |
| `wb.generated-result.v1` | Structured inert JSON inside a result message |
| `wb.client.capabilities.v1` | Local static inventory of the Python Client |

## Encoding and identifiers

One UTF-8 JSON document per bounded stdio exchange. A Request has exactly
`schema,id,operation,arguments`. The response echoes `schema,id` and has
exactly one of `result,error`. Before a valid ID is parsed, Endpoint errors can
carry a null ID. A Client never correlates a null or foreign ID with its call.
Avoid duplicate JSON members and nonfinite values, including exponent overflow.
Boolean and integer fields are distinct. Only documented keys are allowed.
The wire correlation ID is a bounded ASCII token (128 characters maximum).
A Python Client uses a fresh UUID for each wire call.

Profile names match `[A-Za-z][A-Za-z0-9_-]{0,79}`. Thread, Session tree,
client user message and Turn use canonical lowercase UUID strings. Queue and
item IDs are opaque ASCII tokens of 1–200 characters matching
`[A-Za-z0-9][A-Za-z0-9_.:-]*`. Application request handles and SHA-256
digests are 64 lowercase hexadecimal characters. A request handle addresses a
principal's saved acknowledgement. It differs from a native queue ID or wire
correlation ID. Treat all these identifiers as opaque. An alternate internal
provider must preserve the published shapes, identity scope, stable mappings and
existing handles. Compatibility requires evidence for any migration of retained
requests. This contract specifies no generic mapping service.

The native reference has exactly `profile,thread_id,session_id,queued_submission_id,
client_user_message_id,turn_id,correlation_item_id`. The first five identify the
selected scope and acknowledged native input. Turn and correlation item can be
null until known. A correlation item requires a Turn. Known values must not be
reassigned. Session tree IDs and Thread IDs are distinct concepts and may have
different scopes.

## Operation contract

Within a row, bracketed fields are optional. All other listed keys are required.

| Operation | Arguments | Successful result |
| --- | --- | --- |
| profile.list | Empty object | `profiles`: array of distinct `{profile}` rows |
| profile.inspect | `profile[,thread_id]` | `profile,registered:true`. With Thread selection also includes `thread_id,recovery_state:"READY",record_state,handoff_sha256`. No recovery record uses both null. A present record uses SAVED or PARKED and a digest. |
| session.list | Empty object | `sessions`: array of Session rows with distinct Thread IDs, `native_resume_requested:false` |
| session.attach | `profile,thread_id` | Session row, `native_resume_requested:false` |
| session.resume | `profile,thread_id` | Session row, `native_resume_requested:true` |
| request.submit | `profile,thread_id,request[,resume]` | `request_handle,acceptance:"native_acknowledged",native,request_sha256` |
| request.start | `request_handle` | `request_handle,native` with Turn |
| request.status | `request_handle` | Snapshot |
| request.events | `request_handle` | `request_handle,events,event_replay_supported:false` |
| request.result | `request_handle` | Terminal snapshot plus `messages,code_execution:"inert_text_only",artifacts,error` |
| request.artifact | `request_handle,artifact_id` | `request_handle,artifact,encoding:"base64",data` |

A Session row has `profile,thread_id,session_id,native_resume_requested`.
The flag records the operation requested. A Session object performing resume
expects the same tree and Thread. Read and write are separate policy decisions.

A submitted request is `{message[,context][,schema]}`. Omitted context defaults
to an empty array; the optional schema is exactly `wb.python.v1`. The digest
is SHA-256 of the UTF-8 encoding of compact JSON with sorted keys, no ASCII
escaping for Unicode, no trailing LF, and exactly `schema,message,context`.
Order of context fragments is preserved. Input consists solely of user-selected
nonblank strings with no NUL. The explicit resume Boolean defaults to false.
Only queue acceptance is reported by a successful submit. The native queue can
start work before subsequent reads. Start acts on the exact queued item or
reconciles its already-observed Turn. The Client never calls start automatically.

A Snapshot has `request_handle,native,state,source:"native_snapshot",
thread_status,active_flags,progress:null,event_replay_supported:false`.
States are `queued,unresolved,inProgress,completed,failed,interrupted`. Queued
and unresolved have no Turn. All other states require one. Thread status is
`idle,active,notLoaded,systemError`. Flags are distinct values drawn from
`waitingOnApproval,waitingOnUserInput`. An Events result starts with the
Snapshot plus `kind:"snapshot"`. Remaining rows have
`kind:"native_notification",method,thread_id,turn_id`. Supported methods are
`thread/status/changed,thread/queue/changed,turn/started,turn/completed`. A
notification is scoped to the selected Thread and can omit a Turn by using
null. Events are current observations. No replay stream or numeric progress
is advertised.

Result messages have `item_id,text,phase` with unique item IDs, UTF-8 text and
null or a phase label of up to 64 UTF-8 bytes. Only `final_answer` selects a
message implicitly for generated code. Other labels carry no automatic behavior.
Terminal results exclude deferred output. A completed result has null `error`.
Failed or interrupted has an object with only `code`, equal to
`native_failed` or `native_interrupted`. On the same Request instance, later
results must preserve the observed terminal message membership, text digests
and phases. Ordering is whatever the response supplies. This check covers
observations on the object, with a fresh object establishing its own baseline.
There is no streaming message mutation contract in v1.

An Artifact descriptor has `id,thread_id,turn_id,native_item_id,media_type,bytes,
sha256`. IDs are unique within a Result. Media types are `text/plain`,
`text/x-python`, `application/json`, `image/png`, `application/pdf`.
Download is selected only by a registered ID, never a path. Client pins the
Result descriptor set and validates descriptor/handle equality before base64,
size and SHA-256 verification. The Endpoint enforces the owner, matching native
Turn/item and registered local file independently.

Generated content is one JSON object with
`schema,explanation,code,dependencies,validation`. Code rows are
`id,language,source`, with unique IDs, `language:"python"` and nonblank source.
Validation is `status,evidence` with status `not_run,reported_pass,reported_fail`.
All explanatory, source, dependency and evidence content is string data. The
Client adds observed provenance outside the payload and labels validation as
agent-reported. See the public API reference for the exact derived output.

## Fixed v1 ceilings

| Surface | Ceiling |
| --- | --- |
| Admitted Profiles and Threads per Endpoint policy | 32 each |
| Message / individual context fragment | 32 KiB / 16 KiB |
| Context fragment count | 8 |
| Complete wire request / response | 64 KiB / 2 MiB |
| Result messages / Artifact descriptors | 2,000 / 64 |
| Event rows including snapshot | 513 |
| Decoded Artifact | 1 MiB |
| Generated JSON / individual Code source | 256 KiB / 128 KiB |
| Generated Code items | 8 |
| Generated explanation | 16 KiB |
| Dependency strings / evidence strings | 32 each, 512 bytes / 4 KiB per entry |
| Remote error diagnostic | 4 KiB |

Lists represent the complete selected deployment scope, potentially empty.
They never promise global registry inventory. Over-capacity scopes or payloads
must fail, without truncation hidden from the Client. Larger installations can
use explicitly selected deployment scopes. Pagination belongs in a negotiated
future contract if real use shows a need.

## Error and ACK semantics

Error has `code,message,acceptance_unknown` and optionally
`native_acknowledged,known_native_reference,request_handle`. Codes are opaque
bounded tokens. Absent native acknowledgement is false. An error reference
can include `thread_id,client_message_id,queue_id,turn_id,request_sha256`.
A remote true native acknowledgement requires the Thread, client message,
queue ID and digest for an existing queue acknowledgement.

| Call and evidence | Unknown | Native ACK |
| --- | --- | --- |
| Definitive rejection before the mutation | false | false |
| Submit acknowledgement lost or invalid | true | false |
| Submit already accepted, e.g. later receipt/write failure | false | true |
| Start outcome unresolved, queue acceptance independently known | true | true |
| Error on read of a previously accepted request | false | either, depending on retained queue evidence |

An uncertain submit with resume can include uncertainty before the queue stage.
The double-true combination is reserved for start. A complete, correlated and
validated mutation success received before transport failure retains the
acknowledgement of that operation on the local ClientError, including for
Session resume. This local recovery signal differs from a remote error's saved
queue evidence. Missing, truncated or conflicting acknowledgements are never
replayed. Error references must agree with all known identifiers and any known
request digest. Preserve the user's original references on mismatch. Reconnect
with the application handle. If missing, the operator reconciles existing
native queue/history and receipts. Full ACK loss may remain unresolved. A
wire call ID is no idempotency key.

## Change control

Keep the published v1 fields, types, states, canonicalization, security scope
and meanings stable. A new optional key in a v1 response can break old clients.
Map internal additions to existing fields or negotiate a distinct future
version. Security retirement requires a documented affected release, reason,
replacement and migration path. Update Client and Endpoint independently with
the frozen-wheel regression procedure in the compatibility policy.
