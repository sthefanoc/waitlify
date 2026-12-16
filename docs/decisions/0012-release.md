# 0012 Ship the modular monolith on one VM per environment

## Context

A single maintainer needs a reproducible deployment, an affordable idle cost and a way to recover PostgreSQL independently of the VM. The portfolio has no measured production traffic. Four GB is a starting hypothesis with builds off-host.

## Decision

Use Docker Compose on a dedicated DigitalOcean Basic VM, with Caddy as the only exposed container. Use separate infrastructure and secrets for staging. Build React once into the same release as Django. Run workers and one scheduler from that digest. Use separate Redis instances so cache pressure cannot evict broker messages.

| Option | Monthly compute estimate per environment | Operations and growth | Portability |
| --- | ---: | --- | --- |
| [DigitalOcean Basic](https://www.digitalocean.com/pricing/droplets) 2 vCPU, 4 GiB | US$24 | Self-managed OS, Postgres and backups. Resize first, separate Postgres next. | Compose and SQL dumps are portable |
| [Lightsail Linux with IPv4](https://aws.amazon.com/lightsail/pricing/) 2 vCPU, 4 GB | US$24 | Similar patching. Snapshot and recreate for larger bundle. AWS integration if needed. | Low until relying on AWS networking and snapshots |

Two always-on instances cost about $48/month. Reserve another $10–25/month for encrypted off-site storage, monitoring, mail and domain amortization as a planning allowance, subject to usage, taxes and region. Destroy disposable staging between trials to cut idle compute after saving its configuration. Prefer DigitalOcean for straightforward resizing. Managed Postgres can reduce recovery work once the data warrants a second service. Kubernetes would add a control plane without removing database operations.

## Consequences

The VM is a single failure domain. No availability guarantee. A restore exercise and capacity measurements gate public traffic. On-demand [Caddy TLS](https://caddyserver.com/docs/caddyfile/options#on-demand-tls) replaces ADR 0011's proposed wildcard DNS credential and synchronized hostname list. Authorization uses the live database for each new certificate. Each managed label consumes issuance budget. Keep enrollment small, monitor CA limits and reconsider wildcard DNS-01 before scaling. Existing certificates can outlast authorization, so every request still checks the mapping.
