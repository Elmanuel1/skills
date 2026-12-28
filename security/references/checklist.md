# Security checklist

The security rows for servers and services that run on AWS. Each row is one sentence a plan or a diff can be checked
against, with the published source it comes from. [SKILL.md](../SKILL.md) says how design and review apply them.

The sources, at the versions read:

| Short name | Document | Version |
|---|---|---|
| SP 800-52r2 | [NIST SP 800-52 Rev. 2, Guidelines for TLS Implementations](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-52r2.pdf) | final, August 2019 |
| SP 800-63B-4 | [NIST SP 800-63B-4, Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) | final, July 2025 |
| SP 800-53r5 | [NIST SP 800-53 Rev. 5, Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) | release 5.2.0 |
| SSDF | [NIST SP 800-218, Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final) | 1.1, February 2022 |
| CSF 2.0 | [NIST CSWP 29, Cybersecurity Framework 2.0](https://doi.org/10.6028/NIST.CSWP.29) | February 26, 2024 |
| WA SEC | [AWS Well-Architected Framework, Security pillar](https://docs.aws.amazon.com/wellarchitected/latest/framework/framework.html) | November 16, 2026 |
| ASVS | [OWASP ASVS](https://github.com/OWASP/ASVS/tree/master/5.0/en) | 5.0.0, May 30, 2025 |
| OWASP SSRF | [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) | current |
| libpq | [PostgreSQL libpq SSL support](https://www.postgresql.org/docs/current/libpq-ssl.html) | current |
| SP 800-122 | [NIST SP 800-122, Guide to Protecting the Confidentiality of PII](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-122.pdf) | final, April 2010 |
| OWASP Upload | [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) | current |
| OWASP Logging | [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) | current |
| S3 BP | [Amazon S3 security best practices](https://docs.aws.amazon.com/AmazonS3/latest/userguide/security-best-practices.html) | current |
| S3 presign | [Amazon S3 presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html) | current |
| GuardDuty S3 | [GuardDuty Malware Protection for S3](https://docs.aws.amazon.com/guardduty/latest/ug/gdu-malware-protection-s3.html) | current |
| Macie CDI | [Amazon Macie custom data identifiers](https://docs.aws.amazon.com/macie/latest/user/custom-data-identifiers.html) | current |
| CWL masking | [CloudWatch Logs data protection](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/mask-sensitive-log-data.html), with [custom data identifiers](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CWL-custom-data-identifiers.html) | current |

WA SEC best practices link to their pages under `https://docs.aws.amazon.com/wellarchitected/latest/framework/`, for
example [SEC09-BP02](https://docs.aws.amazon.com/wellarchitected/latest/framework/sec09-bp02.html). ASVS IDs are
from the 5.0.0 chapter files: [V1](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x10-V1-Encoding-and-Sanitization.md),
[V2](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x11-V2-Validation-and-Business-Logic.md),
[V5](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x14-V5-File-Handling.md),
[V9](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x18-V9-Self-contained-Tokens.md),
[V11](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x20-V11-Cryptography.md),
[V12](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x21-V12-Secure-Communication.md),
[V13](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x22-V13-Configuration.md),
[V14](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x23-V14-Data-Protection.md),
[V15](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x24-V15-Secure-Coding-and-Architecture.md),
[V16](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x25-V16-Security-Logging-and-Error-Handling.md).

## 1. Transport security

| ID | Check | Source |
|---|---|---|
| T1 | Every client and server sets TLS 1.2 as the minimum and supports TLS 1.3; SSL 2.0, SSL 3.0 and TLS 1.0 are never enabled. | SP 800-52r2 3.1, 4.1; ASVS V12.1.1 |
| T2 | Every connection to a database, broker, cache, workflow server, collector or external API is encrypted, with no fallback to plaintext when the TLS handshake fails. | ASVS V12.3.1; WA SEC09-BP02; SP 800-53r5 SC-8(1) |
| T3 | A TLS client validates the server's certificate path to a configured trust anchor and ends the connection when validation fails. | SP 800-52r2 4.5.1; ASVS V12.3.2; SP 800-53r5 IA-5(2) |
| T4 | A TLS client checks that the host name or IP address it dialled matches a name in the server certificate, and ends the connection when it does not. | SP 800-52r2 4.5.1 |
| T5 | No option that turns off certificate or host-name verification (`InsecureSkipVerify`, `danger_accept_invalid_certs`, `danger_accept_invalid_hostnames`, a no-op `TrustManager`, `sslmode` below `verify-full`) reaches a production code path. | SP 800-52r2 4.5.1; ASVS V12.3.2 |
| T6 | A Postgres connection that needs a verified server uses `sslmode=verify-full`: `require` does not verify the certificate, and `verify-ca` does not check the host name. | libpq, SSL mode descriptions |
| T7 | Where the code parses connection options itself instead of passing them to libpq, it reproduces libpq's rule that `sslrootcert=system` forces `verify-full` and rejects any weaker `sslmode`. | [libpq sslrootcert](https://www.postgresql.org/docs/current/libpq-connect.html#LIBPQ-CONNECT-SSLROOTCERT) |
| T8 | The trust store holds only the CAs the connection needs: for an internal or private CA, the client trusts that CA alone, not the system store plus that CA. | SP 800-52r2 4.5.2; ASVS V12.3.4; SP 800-53r5 SC-17 |
| T9 | A service that authenticates callers by client certificate (mutual TLS) validates the client certificate's path before it uses the certificate's identity. | SP 800-52r2 3.5.1; ASVS V12.1.3 |
| T10 | Cipher configuration, when the code sets it, allows only AEAD suites with ephemeral key exchange (ECDHE or DHE, with GCM or CCM). | SP 800-52r2 3.3.1; WA SEC09-BP02 |
| T11 | Certificates and private keys come from managed issuance (ACM, a private CA, a mounted secret), and the code never ships a self-signed certificate or a private key in the repository. | WA SEC09-BP01; WA SEC09-BP02 |

## 2. Authentication and secrets

| ID | Check | Source |
|---|---|---|
| A1 | No secret (password, token, private key, signing key, connection string with a password) appears in source code, test fixtures that ship, build artifacts, container images or committed config. | SP 800-53r5 IA-5(7); ASVS V13.3.1; WA SEC02-BP03 |
| A2 | The service reads each secret from an environment variable; how the deployment fills that variable (Secrets Manager, a task definition, a vault) is outside the service. | House rule |
| A3 | A secret never reaches a log line, a metric label, a trace attribute, an error message returned to a caller, or a `Debug`, `Display` or `toString()` output; a type that holds a secret redacts it in those impls. | ASVS V16.2.5; ASVS V16.5.1; SP 800-53r5 SI-11 |
| A4 | A service authenticates to AWS services through its role (task role, IRSA, EKS Pod Identity, instance profile) and short-lived credentials, never long-lived IAM access keys. | WA SEC02-BP02; ASVS V13.2.1 |
| A5 | A short-lived credential is sent only over a channel whose server identity is verified (T3, T4): an IAM auth token for RDS, MSK or ElastiCache sent over TLS without verification gives it to whoever answers. | SP 800-63B-4 5.1; [RDS IAM database authentication](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.Connecting.AWSCLI.PostgreSQL.html) |
| A6 | A short-lived credential is refreshed before it expires: an RDS IAM token lasts 15 minutes, so a connection a pool opens after that uses a new token. | [RDS IAM database authentication](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.html) |
| A7 | Each service runs under its own identity, and any IAM policy the change adds grants only the actions and resources that function uses, with no `*` action or resource that a narrower ARN can replace. | SP 800-53r5 AC-6; WA SEC03-BP01; ASVS V13.2.2; CSF 2.0 PR.AA-05 |
| A8 | Service-to-service calls authenticate with service accounts, short-lived tokens or certificates, not shared static passwords or API keys. | ASVS V13.2.1; WA SEC09-BP03 |
| A9 | A service that accepts a signed token verifies the signature with an allowlisted algorithm (never `none`), checks `exp` and `nbf`, and accepts only its own audience. | ASVS V9.1.1, V9.1.2, V9.2.1, V9.2.3 |
| A10 | A stored password or shared secret the service verifies is salted and hashed with a password hashing scheme, the salt at least 32 bits, and compared in full. | SP 800-63B-4 3.1.1.2 |
| A11 | Session secrets, API keys and other values an attacker must not guess come from a CSPRNG with at least 128 bits of entropy, not from a UUID or a timestamp. | ASVS V11.5.1 |
| A12 | An authentication endpoint limits consecutive failed attempts per account. | SP 800-63B-4 3.2.2 |

## 3. Input validation and injection

| ID | Check | Source |
|---|---|---|
| I1 | Input is validated once, where it enters the service (an API request, a consumed message, a file), against an allowlist of values, patterns, ranges or a schema. | ASVS V2.2.1, V2.2.2; SP 800-53r5 SI-10; rules.md (validate at entry only) |
| I2 | Every SQL statement binds untrusted values as parameters; a table or column name taken from input is matched against a fixed list, because it cannot be escaped. | ASVS V1.2.4; SSDF PW.5.1 |
| I3 | A process is started with an argument list, never a shell string built from input. | ASVS V1.2.5 |
| I4 | Untrusted data is deserialized only into known types, with no format that can instantiate arbitrary classes (Java serialization, YAML tags, `pickle`). | ASVS V1.5.2 |
| I5 | Values written to logs are encoded or structured fields, so input cannot forge a log line. | ASVS V16.4.1 |
| I6 | An error returned to a caller is a generic message and code, with no stack trace, SQL, file path, key or token. | ASVS V16.5.1; SP 800-53r5 SI-11 |

## 4. SSRF and outbound calls

| ID | Check | Source |
|---|---|---|
| O1 | A destination host, URL, port or protocol that comes from input or stored user data is checked against an allowlist before the call; the code builds the URL from the allowed parts instead of passing the input through. | ASVS V1.3.6, V13.2.4; OWASP SSRF Case 1 |
| O2 | An HTTP client that calls a destination influenced by input does not follow redirects. | ASVS V15.3.2; OWASP SSRF |
| O3 | Where a host name is allowed, the code resolves it, checks every resolved address, and connects to a checked address, so DNS rebinding cannot swap the target. | OWASP SSRF, Domain name |
| O4 | Address checks reject loopback, private, link-local and metadata ranges (`127.0.0.0/8`, RFC 1918, `169.254.0.0/16` which holds `169.254.169.254` and the ECS and EKS credential endpoints, `fd00:ec2::254`, `fc00::/7`, `fe80::/10`) and unwrap IPv4-mapped IPv6 first. | OWASP SSRF, Deny-list |
| O5 | Instance metadata is reached only through IMDSv2 (a session token from a `PUT`), with IMDSv1 disabled in the infrastructure the change configures. | OWASP SSRF, IMDSv2 in AWS; [EC2 IMDS](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html) |
| O6 | Egress the change opens (a security group, a NetworkPolicy, a NAT rule) is denied by default and allowed only to the destinations the service calls. | SP 800-53r5 SC-7(5); WA SEC05-BP02 |

## 5. Logging and monitoring

| ID | Check | Source |
|---|---|---|
| L1 | Security events are logged with what happened, when, where, the source, the outcome and the identity: failed authentication, failed authorization, and security-control failures such as a backend TLS handshake that fails verification. | SP 800-53r5 AU-2, AU-3; ASVS V16.3.2, V16.3.4; WA SEC04-BP01 |
| L2 | Sensitive data is masked or removed before it reaches log storage; credentials are never logged, and session tokens only hashed or masked. | ASVS V16.2.5; WA SEC04-BP01 |
| L3 | Log destinations the change configures are protected from unauthorized reading and modification. | SP 800-53r5 AU-9; ASVS V16.4.2 |
| L4 | The service exports metrics for security-relevant failures (authentication failures, verification failures, credential refresh failures) over OTLP; alarm definitions belong to the infrastructure, not the service. | CSF 2.0 PR.PS-04, DE.CM-09; house rule |
| L5 | Debug modes, debug endpoints and verbose error pages are off in production configuration. | ASVS V13.4.2; SP 800-53r5 CM-7 |

## 6. Dependencies and supply chain

| ID | Check | Source |
|---|---|---|
| D1 | A new dependency is maintained, comes from the project's package registry or a trusted mirror, and has no known vulnerability past the remediation timeframe. | SSDF PW.4.1, PW.4.4; ASVS V15.2.1; WA SEC11-BP06 |
| D2 | Dependency versions are pinned through the lockfile or version catalog the repo uses, and the lockfile is committed with the change. | SSDF PS.3.2; ASVS V15.1.2; SP 800-53r5 SR-4 |
| D3 | A build step that downloads a tool or artifact verifies its signature or checksum before use. | WA SEC06-BP04; SP 800-53r5 SR-11 |
| D4 | A bump of a TLS, crypto or auth library is checked against that library's changelog for a changed default or a removed option the code relies on. | SSDF PW.4.4; SP 800-53r5 SI-2 |
| D5 | CI and build config the change adds grant the job only the permissions it uses, and never print secrets. | SSDF PO.5.1, PS.1.1; WA SEC11-BP08 |

## 7. Data protection

| ID | Check | Source |
|---|---|---|
| P1 | Data at rest the change creates (a table, a bucket, a queue, a volume, a cache) is encrypted, with KMS keys scoped to the data's classification rather than one key for everything. | SP 800-53r5 SC-28(1); WA SEC08-BP02; CSF 2.0 PR.DS-01 |
| P2 | Access to a KMS key or a decryption grant is limited to the roles that decrypt, and no human role reads key material. | WA SEC08-BP01; SP 800-53r5 SC-12 |
| P3 | Data in transit between components is encrypted and authenticated (section 1), including traffic inside the VPC. | SP 800-53r5 SC-8(1); WA SEC09-BP02, SEC09-BP03; CSF 2.0 PR.DS-02 |
| P4 | Sensitive data travels in a request body or header, never in a URL or query string. | ASVS V14.2.1 |
| P5 | Sensitive data is not kept in a server-side cache, or is purged after use, and responses that carry it set `Cache-Control: no-store`. | ASVS V14.2.2, V14.3.2 |
| P6 | Encryption uses approved algorithms and modes (AES-GCM, not ECB; no MD5 for any cryptographic use) from a maintained library, never custom cryptography. | ASVS V11.3.1, V11.3.2, V11.4.1; SP 800-53r5 SC-13; WA SEC08-BP01 |
| P7 | Data the change stores or emits is handled by its classification: personal data and secrets get the controls in P1 to P5. | WA SEC07-BP02 |

## 8. Document handling

| ID | Check | Source |
|---|---|---|
| F1 | An upload accepts only the file types the feature lists: it checks the extension against that allowlist and the content (magic bytes) against the extension, and rejects the rest. | ASVS V5.2.2; OWASP Upload, Extension Validation and File Signature Validation |
| F2 | An upload has a maximum size, and an archive or container format (zip, docx, xlsx) is checked against a maximum unpacked size and file count before it is unpacked. | ASVS V5.2.1, V5.2.3; OWASP Upload, Upload and Download Limits |
| F3 | The service generates the storage key (for example a random id under the company's prefix); a user-supplied file name is kept only as validated metadata and never builds a path or key. | ASVS V5.3.2; OWASP Upload, Filename Safety |
| F4 | Unpacking ignores the paths stored inside an archive, so an entry such as `../../x` cannot write outside the target (zip slip), and it rejects symlinks. | ASVS V5.3.3, V5.2.5 |
| F5 | A download checks the caller's access to that document on every request, answers `404` for a document the caller has no relation to, and sets `Content-Disposition` with a sanitized file name. | SP 800-53r5 AC-3; ASVS V5.4.1, V5.4.2; planning-questions standing answer (`404` for an unrelated resource) |
| F6 | A file from an untrusted source is scanned for malware (GuardDuty Malware Protection for S3 or an equivalent) before the service serves it to another user or passes it on. | ASVS V5.4.3; SP 800-53r5 SI-3; GuardDuty S3 |
| F7 | A document bucket keeps S3 Block Public Access on and ACLs disabled, and its policy denies any request without `aws:SecureTransport`. | S3 BP; WA SEC08-BP04 |
| F8 | Documents at rest use SSE-KMS under a key for their data class, and SSE-C stays disabled. | S3 BP; WA SEC08-BP02 |
| F9 | A presigned URL is a bearer token: the service issues it only after the access check, for one object and one method, with the shortest expiry the flow allows, signed with role credentials, and never logs it. | S3 presign, Limiting presigned URL capabilities; ASVS V14.2.1 |
| F10 | Versioning is on for a document bucket, so an overwrite or a delete can be recovered. | S3 BP, Enable S3 Versioning |
| F11 | Metadata that carries personal data (author, GPS position, comments, revision history) is stripped from a user-submitted file before the service shares it with another party, unless keeping it is the purpose. | ASVS V14.2.8; OWASP Upload, File Content Validation |
| F12 | An untrusted document (PDF, Office file, image) is parsed by a maintained library, with size, page and time limits on the parse. | OWASP Upload, File Content Validation; ASVS V5.2.1 |

## 9. Personal data (PII)

| ID | Check | Source |
|---|---|---|
| PII1 | The service has a list of the PII kinds it handles, including its own domain kinds (for example contact names, emails, phone numbers, addresses, tax and business numbers, bank details, signatures), each with a protection level. | SP 800-122 2.1, 3.2; ASVS V14.1.1, V14.1.2; WA SEC07-BP01 |
| PII2 | Each custom PII kind has a detection pattern or a field mapping that one redaction step applies to every log line, trace attribute, metric label and error message, so a new log statement cannot skip it. | Macie CDI; CWL masking, custom data identifiers; WA SEC07-BP04 |
| PII3 | The service masks or removes PII before it emits a log line, trace or error; a log backend's masking (CloudWatch Logs data protection) is a second layer, because it masks only what reaches it after the policy is set. | OWASP Logging, Data to exclude; ASVS V16.2.5; CWL masking |
| PII4 | Document content (extracted text, OCR output, a model prompt or response built from a document) is never logged in full: a log line names the document by id, size and type. | OWASP Logging, Data to exclude; ASVS V16.2.5 |
| PII5 | The service collects, stores and returns only the PII fields its purpose needs, and an API response returns the minimum. | SP 800-122 4.2.1; SP 800-53r5 SI-12(1), PT-3; ASVS V14.2.6 |
| PII6 | A document or PII sent to an external processor (a model API, OCR, email or analytics provider) carries only what that purpose needs, to a provider the data agreements cover, and nothing goes to trackers. | ASVS V14.2.3; SP 800-53r5 SA-9, PT-3 |
| PII7 | Every store that holds documents or PII has a retention period, and deletion at its end covers the copies too: caches, search indexes, derived rows and object versions. | SP 800-53r5 SI-12, SI-12(3); ASVS V14.2.7; WA SEC07-BP04; SP 800-122 4.2.1 |
| PII8 | Test fixtures, seed data and non-production environments use synthetic or de-identified data, never copies of production documents. | SP 800-53r5 SI-12(2), SI-19; SP 800-122 4.2.3 |
| PII9 | Reads of stored documents and PII are logged with who read which record and when, without the content. | SP 800-53r5 AU-3; WA SEC04-BP01 |

Rows citing ASVS are adapted from [OWASP ASVS 5.0.0](https://github.com/OWASP/ASVS), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Changed from the original; these rows are under the same licence.
