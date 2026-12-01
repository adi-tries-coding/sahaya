# API

Base URL: `http://127.0.0.1:8000`

Auth uses httpOnly cookie `sahaya_token` after signup/login. Swagger can also send `Authorization: Bearer <token>`.

## Ops

- `GET /api/health`
- `GET /api/version`

## Auth

- `POST /api/auth/signup` `{email, password, language?}`
- `POST /api/auth/login` `{email, password}`
- `POST /api/auth/logout`
- `GET /api/auth/me`

## Chat and NLP

- `POST /api/chat` `{message, conversation_id?, language_override?}`
- `POST /api/language/detect` `{text}`
- `POST /api/translate` `{text, source, target}`
- `POST /api/transliterate` `{text, source_script, lang}`
- `POST /api/safety/check` `{text}`

## Knowledge

- `GET /api/resources`
- `GET /api/resources/{id}`
- `GET /api/sources`

## Wellness

- `POST /api/journal` `{title, body, mood?}`
- `GET /api/journal`
- `DELETE /api/journal/{id}`
- `POST /api/mood` `{mood, stress, sleep_hours, energy, notes?}`
- `GET /api/mood`
- `GET /api/tools`

## Feedback

- `POST /api/feedback` `{message_id, helpful, reason?}`

Chat responses include `response`, `language`, `risk_level`, `confidence`, `sources`, `suggested_tools`, and a disclaimer. Chain-of-thought is never returned.
