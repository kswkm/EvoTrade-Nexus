# SEC EDGAR Collection Foundation (Stage 2-3B-2A)

This stage adds persistence and immutable raw-payload storage only. It does not
make HTTP requests, download SEC filings, parse XBRL, or write actual company
facts. Test fixtures are synthetic and belong only in temporary/test storage.

## Initial collection boundary

The planned first collector scope is domestic issuers and forms 10-K, 10-Q,
10-K/A, and 10-Q/A. 8-K, 20-F, 40-F, 6-K, ETFs, and funds are excluded. CIK
identifies an issuer entity; each listed security remains a separate Asset.
Ticker-only matches are never sufficient for an issuer/security mapping.

`available_at` records the actual receipt time. `published_at` remains null when
an exact public timestamp is unavailable. `pit_usable_at` stays null until an
approved versioned PIT policy exists. Company Facts standard non-dimensional
facts are the planned first input; custom taxonomies and dimensional facts need
separate parsing and identity review.

## Immutable raw objects and manifests

`LocalRawPayloadStore` stores caller-supplied bytes under a SHA-256 content
address. It uses a temporary file followed by a no-overwrite hard-link, checks
the final digest and length, and can list unreferenced object files for manual
review. It never deletes or repairs an object. The initial repository accepts
only a verifiable local `file:` URI; a future object-storage adapter must verify
the bytes before a manifest can be recorded.

`fundamental_payload_objects` deduplicates the byte object by SHA-256.
`fundamental_payload_manifests` stores each acquisition and its safe request
identifier. Request identifiers must omit credentials and query strings.
Manifests attach to runs and observations through append-only link tables.
Files are written before their DB manifest. If the transaction fails, the file
is an orphan and is discoverable, not automatically removed.

## Stage 2-3B-2B SEC HTTP client boundary

`SECEDGARClient` exposes typed GET methods for the SEC company ticker,
submissions, Company Facts, additional submissions files, and filing-document
endpoints. It has no arbitrary URL or non-GET request interface. URL validation
uses exact HTTPS hosts and endpoint paths, and redirects are rejected rather
than followed. The client
requests identity content encoding and rejects encoded responses so it can
return the received body bytes unchanged, their SHA-256, response metadata,
and validated JSON where applicable. It does not write payloads or database
records; a later collector passes `response.body` to
`LocalRawPayloadStore.put()` and persists the resulting reference separately.

Set `SEC_USER_AGENT` locally to a product/version and a monitored contact
address. It is required before client construction and is never logged by the
client. `SEC_REQUEST_TIMEOUT`, `SEC_MAX_RETRIES`, and
`SEC_MAX_RESPONSE_BYTES` bound request duration, retry count, and body size.
`SEC_RETRY_AFTER_MAX_SECONDS` defaults to 60 seconds. A larger numeric or
HTTP-date `Retry-After` raises a defer/failure error without sleeping or making
a shorter automatic retry. Invalid and negative values fall back to bounded
exponential backoff with jitter.
403, 404, redirects, validation failures, and permanent client errors are not
retried. 429 prefers `Retry-After`; 5xx and transport failures use bounded
exponential backoff with jitter.

All default clients share one process-wide, thread-safe 10-request/second
limiter across both SEC hosts. This is not a distributed guarantee. Until a
shared limiter exists, production must route SEC collection through exactly
one worker process across the deployment. Client tests use `httpx.MockTransport`;
tests and this implementation stage must not make live SEC requests.

## Attempts and atomic entity results

An attempt is keyed by `(provider, dataset, idempotency_key)` and has an
immutable canonical scope hash. State is derived from ordered append-only
events. The first event is `STARTED`; entity work is represented by
`ENTITY_STARTED`, one outcome, and optional monotonically numbered retries.
Terminal events cannot be followed by additional events. Reusing an event key
with different event content is rejected. A process restart resumes the same
attempt identity and appends a resume event; it does not imply that an external
request should be repeated without reconciliation.

`persist_entity_collection_result` writes a completed Collection Run, its item,
observations, payload links, lineage, and outcome event in one transaction for
one issuer. Identical immutable observations may be linked to later runs;
conflicting data under the same source identity is rejected. Run outcome and
observation association constraints are checked in PostgreSQL.

## Fact identities and amendments

`provider_record_id` identifies a source fact in one filing and includes the
accession number plus taxonomy, concept, unit/currency, period, and context
signature. `logical_fact_id` omits accession and can connect facts across
filings only when a reviewed canonical context signature is available. Logical
revision and supersedes are stored in a separate append-only lineage table.
The existing observation `revision/supersedes_id` remains a revision of the
same source-record identity and must not be used to infer cross-filing
amendments. Ambiguous identity means no logical supersedes link.

## Operational constraints

- The database migration is additive after 0005; old revisions are unchanged.
- The SEC client has one process-wide limiter shared across `www.sec.gov` and
  `data.sec.gov`. This is a thread-level guarantee within one Python process,
  not a global SEC-wide guarantee. Production collection must use a single SEC
  worker/process. If multiple workers or hosts are later needed, route requests
  through a shared distributed limiter before scaling out.
- SEC requests require an operator-configured `SEC_USER_AGENT` containing the
  product/version and a real monitored contact. No contact is checked into the
  repository, and this value is not logged by the client. `.invalid` contacts
  are test-only and are rejected when the application environment is
  production. Operators must provide the real contact locally.
- `SEC_APPROVED_CIKS` is a comma-separated operator-maintained allowlist. It has
  no checked-in defaults. Every requested CIK is normalized and the complete
  request is rejected before repository or network work if the allowlist is
  empty or any CIK is unapproved.
- `SEC_RAW_PAYLOAD_ROOT` must be explicitly configured for production as an
  absolute persistent path outside temporary and pytest directories.
  `SEC_RAW_PAYLOAD_MAX_BYTES` defaults to 10 GiB and caps stored object bytes;
  individual response limits remain separately controlled by
  `SEC_MAX_RESPONSE_BYTES`. Exceeding the total quota rejects the new payload
  and does not delete existing objects. Quota writes are serialized across
  threads and processes sharing the same local filesystem.
- Retries are bounded. 403, 404, redirects, malformed responses, and other
  permanent 4xx errors are not retried; 429 honors `Retry-After`; 5xx and
  transport failures use capped exponential backoff with jitter.
- PostgreSQL rows contain hashes and URIs, not raw provider JSON bytes.
- Keep raw storage on a backed-up volume with access controls appropriate for
  retained SEC source files. Define the backup cadence, retention, off-site
  policy, and restore owner before production collection; no backup service is
  configured by this application.
- Do not run SEC collection in production until the client, response
  validation, rate limiting, recovery policies, and dedicated PostgreSQL 16
  integration tests have been reviewed and deployment configuration is approved.

## Raw payload backup, audit, and recovery

- Back up both the complete `SEC_RAW_PAYLOAD_ROOT` object tree and the database
  rows in `fundamental_payload_objects`, `fundamental_payload_manifests`, and
  their run/observation link tables. Keep the two backup sets associated by a
  recorded backup time or snapshot identifier; do not treat a database-only
  backup as a complete collection backup.
- Operators must set and document the backup interval, retention period,
  encryption/access controls, and recovery owner before collection. This
  repository does not connect to or configure an external backup system.
- Before and after a backup or restore, run the read-only payload audit. Compare
  every referenced object's SHA-256 and byte length with its file, and report
  both files without manifests (orphans) and manifests whose files are missing
  (dangling references). Never auto-delete audit findings.
- Restore only from a preserved backup into an isolated recovery location.
  Verify the original SHA-256 and byte length there before considering a
  no-overwrite restore to the content-addressed destination. Re-run the
  read-only audit afterward.
- If the exact original bytes cannot be found, record the reference as
  unrecoverable outside the append-only source records. Do not edit or delete
  its manifest or observations, and do not treat a later SEC response as the
  historical original payload.

### Previously observed seven dangling references

A prior PostgreSQL 16 read-only audit found seven payload objects whose files
were missing. This work does not reconnect to a database or attempt repair.
Handle those references only through a separately approved recovery exercise:

1. Preserve backups of the existing database and payload storage.
2. Read and record each manifest's SHA-256, byte length, and URI without
   changing append-only rows.
3. Search prior session artifacts and approved backup locations for exact
   original bytes.
4. Verify each candidate's hash and byte length in isolation.
5. Keep verified candidates in a quarantine/recovery path while they are
   reviewed.
6. Consider restoration only when the original content-addressed destination
   is absent; never overwrite a conflicting file.
7. If no exact source is found, record it as unrecoverable. Do not modify or
   delete the manifest or associated observations, and do not substitute a new
   SEC download for the old payload.

## Stage 2-3B-2C raw collector

`SECFundamentalCollector` resolves exact ticker candidates from the current SEC
ticker mapping, then collects issuer Submissions and Company Facts by normalized
10-digit CIK. Ticker candidates are not Assets and are not automatically
selected or merged. Exact company-name filtering is optional; no fuzzy matching
is used. The ticker file is a current candidate source, not a historical
symbol master.

The collector fetches the root Submissions document and each allowlisted
additional Submissions filename, validates the requested CIK through the typed
client, and combines recent and older filing metadata. It preserves the raw
filing columns, keeps each amendment as a distinct accession, deduplicates
repeated accessions, and accepts only 10-K, 10-Q, 10-K/A, and 10-Q/A. No filing
archive document is downloaded. Company Facts remains an unchanged JSON object;
taxonomies, concepts, units, and original fact rows are not normalized, and no
Observation or financial feature is created.

The original response bytes for ticker mapping, Submissions (including
additional files), and Company Facts are written to `LocalRawPayloadStore`
before their idempotent payload manifests are recorded. The Repository run
links manifests, records per-entity outcomes with zero observations, and closes
the Collection Attempt with the run identifier. On DB failure, the content
addressed file is retained and can be found as an orphan. Reusing the same
attempt idempotency key and scope reuses completed entity checkpoints and
avoids repeat requests or duplicate manifests; failed entities have at most
three collector attempts. Results are reported as `SUCCEEDED`, `PARTIAL`, or
`FAILED`, never as success when an entity has a collection error.

Filing `filed_at`, EDGAR `accepted_at`, and collector `available_at` remain
separate. `published_at` and `pit_usable_at` remain NULL; this collector does
not infer historical availability. All network behavior is tested with
`httpx.MockTransport` and synthetic fixture bytes. The process-wide limiter is
shared between SEC hosts only within one process, so deployment still requires
one SEC worker across all processes and hosts until a shared limiter is
implemented. PostgreSQL 16 integration tests require the dedicated
`EVOTRADE_TEST_DATABASE_URL`; PostgreSQL 17 or a production database must not
be substituted.
