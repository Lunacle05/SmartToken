# LY Security Policy

## 1. Authentication

Production requires a Bearer token:

```text
Authorization: Bearer <LY_API_KEY>
```

The token is compared using a constant-time comparison.

## 2. Transport

Do not expose the service directly to the public internet. Terminate TLS at a private gateway or reverse proxy.

## 3. Rate limiting

The service applies a per-IP sliding-window limiter.

## 4. Logging

Request logs contain metadata only. They do not contain user prompts or generated text.

## 5. Secrets

- Do not commit API keys.
- Do not put provider credentials in frontend code.
- Use environment variables or a secret manager.

## 6. Data boundaries

- `input_refs.content` is not supported in v1.7.
- Long material must not be silently concatenated into prompts.
- Sensitive user content must be handled by an approved material contract before enabling.
