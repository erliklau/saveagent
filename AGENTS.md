# SaveAgent engineering principles

Highest standards, minimum necessary complexity.

- User-requested operations only. No unsolicited replies, impersonation, or website scraping; use official APIs.
- No media redistribution or download functionality without confirmed platform permissions and content rights.
- No production side effects until explicitly approved; tests must use synthetic data by default.
- Keep credentials out of source, logs, screenshots, and artifacts. Never use personal-account credentials to launch a public bot.
- Bound API calls, avoid implicit retries, and validate actual costs before scheduling or operating at scale.
- Use durable, private, atomic storage for rotating refresh tokens before long-running operation.
- Keep changes small, with a reproducible test and documented limitations.
