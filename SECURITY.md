# Security

Lapline is an unofficial race-analytics product. Please do not file security issues for Formula 1 trademark / data-source policy — report those to the upstream data providers.

## Reporting a vulnerability

If you find a security issue in this codebase (auth, injection, dependency compromise, etc.), open a private GitHub security advisory on the repository, or email the maintainer listed on the GitHub profile.

Do not commit API keys. Use `LAPLINE_OPENF1_API_KEY` and other env vars from `.env.example` only.

## Production hardening checklist

- Set `LAPLINE_CORS_ORIGINS` to your exact frontend origin (not `*`)
- Keep caches on a private volume; do not expose `/data`
- Prefer an OpenF1 API key for live traffic to avoid shared rate limits
- Review `/api/health` before putting the service behind a public load balancer
