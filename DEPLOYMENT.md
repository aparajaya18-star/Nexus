# Deploying Nexus

[Back to the README](README.md)

## Free preview with Render and Neon

1. Create a [Neon Free](https://neon.com/pricing) PostgreSQL project near Singapore.
   Open **Connect** and copy the direct connection string, including its TLS options.
   Keep it private. Use the direct endpoint because Nexus configures PostgreSQL session
   options. The local SQLite database stays local.
2. In Render choose **New → Blueprint** and select this repository and branch. Confirm
   [render.yaml](render.yaml) shows just one **Free** web service and no Render database.
3. Provide DATABASE_URL (the Neon connection string) and GEMINI_API_KEY (from a
   Gemini Free Tier project) when prompted. Render generates SECRET_KEY. Never put
   credentials in Git. The default shared timezone is Asia/Kolkata.
4. The service runs `bash start.sh`, which initializes missing tables on each start
   before launching Gunicorn. Auto-deploy is off. Deploy new commits manually.
5. Verify /health, sign-up, guest mode and persistence across restarts. Check the
   trusted proxy hop setting from two networks. Make periodic database exports.

[Render Free](https://render.com/docs/free) sleeps after 15 minutes of inactivity.
The first request after idle time can be slow. Its local disk is temporary. Render's
own free PostgreSQL expires after 30 days, so this Blueprint uses external PostgreSQL.
Check free allowances for Render, Neon and Gemini. Use free-only projects without
billing enabled if you want to avoid overage charges. Registration is open by default.

## Gemini usage controls

| Setting | Default | Counted requests |
| --- | ---: | --- |
| GEMINI_RPM | 10 | Whole deployment per minute |
| GEMINI_DAILY | 500 | Whole deployment per UTC day |
| GEMINI_USER_DAILY | 50 | Each signed-in account per UTC day |
| GEMINI_NETWORK_DAILY | 150 | All accounts and guests per network per UTC day |
| GEMINI_GUEST_DAILY | 10 | Guest calls per network per UTC day |

These are application defaults. Compare them with your Gemini project's actual limits and
adjust the Blueprint before launch. A classification and a conversational response can cost
two calls. Failed attempts count toward AI limits. A failed chat consumes no guest reply.
Direct task commands that skip Gemini consume no AI quota. Rejections return HTTP 429
and a Retry-After header for the request limits. Windows use UTC boundaries. Quotas
measure calls, not tokens or spend. Configure provider usage alerts separately.

Workers share atomic database counters. The network key is a keyed hash of the client IPv4
address or IPv6 /64. TRUSTED_PROXY_HOPS defaults to 0 for direct connections. The Blueprint
assumes one trusted forwarding hop. Only use a positive value behind the corresponding
trusted proxy. Keep the origin private.

## Manual deployment

Serve behind HTTPS. Registration is open to anyone who can reach the site.
Account recovery is not available in this release.

1. Install requirements and provision PostgreSQL. Configure automated backups.
   Existing local SQLite data is not copied to PostgreSQL.
2. Set NEXUS_ENV=production, GEMINI_API_KEY, DATABASE_URL and SECRET_KEY in the host's
   secret manager. Use a PostgreSQL URI with verified TLS. Generate a random SECRET_KEY
   once with `python -c "import secrets; print(secrets.token_hex(32))"`. Share it
   across workers. Set APP_TIMEZONE to one IANA zone (default UTC).
3. When migrating from HTTP Basic authentication, keep the original NEXUS_USERS mapping
   for the first init-db run to import existing account hashes and ownership. Remove
   it after import. New registrations use independent, random owner IDs.
4. Run `flask --app app init-db` once before launching workers. It creates missing tables
   and can be rerun. It does not migrate arbitrary existing PostgreSQL schemas.
5. Use the Procfile or run `gunicorn app:app --workers 2 --timeout 90 --bind "0.0.0.0:${PORT:-8000}"`.
   Configure GET /health as the readiness probe. Expect 200 when the tasks table is
   accessible and 503 otherwise. Verify that anonymous GET /task returns 401.
6. Test two accounts, a real Gemini request, and persistence across a restart before launch.

## Regression tests

Run `node --test tests/*.test.js` for the timer and fallback checks.

Run `python -m unittest discover -s tests -v` for temporary SQLite tests with mocked Gemini.
To test PostgreSQL set NEXUS_TEST_DATABASE_URL to an **empty disposable** database.
The tests write fixtures. GitHub Actions runs both backends and a Gunicorn smoke test.

## Upgrading a local SQLite workspace

Back up existing SQLite files before upgrading. Legacy records stay under the reserved
local account. To give those records a password, run `flask --app app protect-local`
once with the same DATABASE_PATH as the server and sign in as `local`. For the preview
database use `DATABASE_PATH=data/preview.db .venv/bin/flask --app app protect-local`.
The command prompts privately and cannot replace an existing password.
Never expose development mode to the network.
