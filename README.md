# SaveAgent

Mention it. Save it.

SaveAgent is an independent, user-initiated content-saving assistant. Initial target: X, using the official API. It is not affiliated with X.

## v0.1.0 — read-only validation

- Verify the authenticated account with `GET /2/users/me`.
- Optionally read one page of that account's mentions, without printing post text or IDs.
- No automated posts, downloads, content redistribution, or background jobs in this version.

## Validation

Run `python -m unittest discover -s tests -v` locally. To validate a real credential, add `X_ACCESS_TOKEN` as a repository Actions secret and manually run the **X API smoke test** workflow on `main`. The `check_mentions` input is off by default. API calls may consume credits; this workflow never retries or refreshes tokens.

The access token must be an OAuth 2.0 user-context token. Never commit secrets. If the token expires, generate a fresh one for this initial smoke test. Persistent token rotation and a private runtime store are a later milestone.

## Roadmap

1. Identity and mention access validation.
2. Explicit request detection and reply preview with synthetic fixtures.
3. Dedicated automated account, opt-out and duplicate suppression, policy-compliant public reply, budget guard.
4. Authorized saving options only after platform and rights requirements are confirmed.

References: [X API documentation](https://docs.x.com/), [X automation rules](https://help.x.com/en/rules-and-policies/x-automation), [X developer policy](https://docs.x.com/developer-terms/policy).
