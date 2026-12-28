---
name: security
description: Check a design or a diff for servers and services on AWS against published security practice (NIST SP 800-52, 800-63B, 800-53, 800-122, SSDF and CSF 2.0, the AWS Well-Architected security pillar and S3 guidance, OWASP ASVS). Covers transport security (TLS versions, certificate and host-name checks), authentication and secrets, input validation and injection, SSRF and outbound calls, logging and monitoring, dependencies and supply chain, data protection, document handling (uploads, storage, presigned URLs, malware scans) and personal data (custom PII, masking in logs, retention). Each rule is one checkable sentence with its source. Use when a design adds a connection, credential, endpoint, parser, upload, dependency, PII field or data store; in the design stage's plan audit; in the review stage's security check; and when asked whether a change is secure, how to store documents, how to keep PII out of logs, or how to configure TLS or IAM auth.
metadata:
  version: "1.0.0"
---

# Security

The security rules for servers and services on AWS, as one checklist that the design stage applies to a
plan and the review stage applies to a diff. The rules are in [references/checklist.md](references/checklist.md):
nine sections of rows, each row one sentence with the published source it comes from.

| Section | IDs | Covers |
|---|---|---|
| 1. Transport security | T1 to T11 | TLS versions, certificate and host-name verification, trust stores, mutual TLS, ciphers |
| 2. Authentication and secrets | A1 to A12 | secrets in code, env vars and logs; IAM roles over keys; least privilege; tokens |
| 3. Input validation and injection | I1 to I6 | validation at entry, SQL and command injection, deserialization, log injection |
| 4. SSRF and outbound calls | O1 to O6 | destination allowlists, redirects, DNS rebinding, metadata ranges, IMDSv2, egress |
| 5. Logging and monitoring | L1 to L5 | security events, masking, log protection, metrics, debug modes |
| 6. Dependencies and supply chain | D1 to D5 | sources, pinning, signature checks, library bumps, CI permissions |
| 7. Data protection | P1 to P7 | encryption at rest and in transit, KMS scope, URLs, caches, algorithms |
| 8. Document handling | F1 to F12 | upload types and sizes, archives, storage keys, downloads, malware scans, S3 buckets, presigned URLs, metadata |
| 9. Personal data (PII) | PII1 to PII9 | the PII list with custom kinds, one redaction step, PII and document content out of logs, minimum fields, external processors, retention, test data |

## Pick the rows

Read every row that the plan or diff touches: a new client or connection string is section 1, a new credential or
config field is section 2, a new endpoint or parser is section 3, a call to a destination that input can influence
is section 4, an upload, download, parser or bucket is section 8, and a field, log line or external call that
can carry personal data is section 9.

Trace each new outbound connection from its config value to the socket. For each one, name the protocol, the TLS
library call that sets the minimum version, the trust store, whether the host name is checked, and the credential
it carries. When an answer is "the library default", confirm the default from the library's docs, because defaults
differ: libpq's default `sslmode` is `prefer`, which falls back to plaintext.

## In design

The `design` skill's plan audit lists this skill as a source. For each planned connection, credential, endpoint,
upload, dependency, PII field and data store:

1. Trace it as above and write the answers into the plan (for example "Postgres: TLS 1.2 minimum, RDS CA bundle,
   `sslmode=verify-full`, IAM token from the task role").
2. Check the plan against each row that applies, and name the rows with PASS, FAIL or "not applicable, because ...".
3. Take a row the plan cannot meet to the user as a decision, with the row and its source.

## In review

The `review` skill runs this skill as check 9 of its reviewer brief, on every change to code, config, CI,
containers or dependency files. Read the code path, not the config alone: a setting the code accepts but never
applies, or applies on one branch only, is a finding. A connection that sends a credential to a server whose
certificate it does not verify is a finding.

A finding quotes the row's ID, its sentence and its source, and points at the line:

```
T4: A TLS client checks that the host name or IP address it dialled matches a name in the server certificate,
and ends the connection when it does not. (SP 800-52r2 4.5.1)
src/db/connect.rs:42 builds the rustls config with a verifier that skips the name check.
```

## Standing answers in the rows

Two rows carry the user's standing answers: a service reads its secrets from environment variables (A2), and a
service exports metrics while alarms belong to the infrastructure (L4). Do not ask for a Secrets Manager read in
the service or for alarm definitions in the app.
