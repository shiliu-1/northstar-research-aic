# Production Boundaries and Prototype Scope

The FinalProject asks for a **working prototype**, not a production SaaS
platform.

## Implemented for the prototype

- explicit Human Owner approval artifact and release gate;
- one project/run namespace per output and state directory;
- no credentials, personal paths, or private client data in Git or the ZIP;
- immutable source files, hashed artifacts, and checkpoint recovery;
- recorded replay and deterministic offline operation.

## Not implemented because they are outside prototype scope

- enterprise SSO, MFA, password reset, session revocation, and role-based
  permission administration;
- multi-tenant database isolation, tenant billing, and organization management;
- legal e-signatures or regulated records-retention infrastructure;
- public internet hosting and production monitoring.

Adding these would require an identity provider, durable production database,
tenant-aware authorization checks, secrets manager, TLS termination, backups,
and security operations. A fake login screen would not satisfy those
requirements and would make the prototype less honest.

The course evaluates the long-running Agent workflow, Agent team, deterministic
harness, recovery, Git logic, and product outputs. Those controls are implemented
and demonstrated; production infrastructure is therefore a documented future
extension rather than an undisclosed omission.
