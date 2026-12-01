# Privacy

- Minimize PII: email + password hash, language preference, opt-in long-term memory flag.
- Do not log message bodies by default. Request IDs, latency, language, risk level, model name are enough.
- Conversations can be deleted. Long-term storage is opt-in.
- Sensitive fields may be encrypted at rest with `ENCRYPTION_KEY`.
- Secrets live in `.env` only.
- Chats are not sent to paid external AI APIs.
- India: DPDP Act 2023 and Mental Healthcare Act 2017 inform this design. Sahaya is support software, not a clinical record system.
