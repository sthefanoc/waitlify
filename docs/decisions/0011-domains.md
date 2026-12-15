# 0011 Campaign hostnames and expiring DNS proof

## Context

A hostname changes hands independently of a Waitlify account. A dangling CNAME can persist after cancellation. A customer might already have open forms or payment sessions at the moment of a transfer.

## Decision

Keep the configured frontend origin and publication path canonical. Serve a limited public build on aliases with no session traffic. Require exact [Django application hosts](https://docs.djangoproject.com/en/5.2/ref/settings/#allowed-hosts), host-only cookies and a separate registrable domain for managed pages. Only the dashboard receives authenticated traffic. Never add a wildcard to allowed hosts, trusted origins or CORS. The edge must reject SNI and Host mismatches, discard forwarded host headers and preserve the validated original host. Disable shared caching. Use a trusted public-view recursive resolver with bounded timeouts. See the [lifecycle](../api/domains.md).

Free gets two managed names to match two launches. Pro gets 25 and five custom slots to bound verification work. Count unpublished campaigns too. Downgrade retains managed URLs, blocks new allocations above quota and suspends custom traffic immediately. A worker observing Free clears verification. Upgrade and retry with new proof after that point. Existing grace rules apply.

## Proposed infrastructure

Use [Cloudflare DNS](https://developers.cloudflare.com/dns/manage-dns-records/reference/dns-record-types/) with DNS-only wildcard and edge A or AAAA records pointing to the ingress. A [free zone](https://www.cloudflare.com/plans/free/) keeps the experiment inexpensive. Budget separately for domain registration, compute, traffic, storage and monitoring. Use [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https) with persistent protected storage. Issue a wildcard using [DNS-01](https://letsencrypt.org/docs/challenge-types/) with the DNS provider module and a zone-scoped token confined to the ingress. For custom names reconcile an explicit list of published, entitled, verified names into Caddy and use HTTP-01 on port 80. Never request certificates for arbitrary incoming names. Caddy handles renewals. Monitor expiry, CAA, challenge reachability, renewal failures and storage. Test issuance against ACME staging first. On failure retain valid certificates, fix DNS, ports or permissions, honor backoff and direct creators to canonical links. Remove names from ingress on loss of access. Django independently refuses stale mappings. Certificate possession alone grants no application access.

This is an operating design. No edge provisioning or provider automation runs in this milestone. Use loopback HTTP and mocked DNS locally.

## Alternatives and consequences

A managed SaaS edge can offload certificate operations at the cost of provider integration and plan-dependent charges. A redirect-only alias loses the branded registration origin. Permanent managed retirement consumes names and needs abuse monitoring. Conditional uniqueness permits competing pending proofs without letting the first requester monopolize a custom name. The two-hour lease bounds stale access during worker outages, subject to DNS caching. Worker outages can also interrupt healthy routes. The frontend build must be available to Django and asset requests currently incur a database lookup.
