# Reddit AI Agent

Cloudflare Workers + D1 foundation for unattended, read-only Reddit monitoring through the official Reddit OAuth/API.

## Current capabilities

- Private dashboard with Reddit OAuth sign-in.
- Persistent multi-subreddit watchlist.
- Automatic scheduled collection every 30 minutes (Cloudflare Cron Trigger).
- Stores actual post titles, permalinks, authors, scores, comment counts, and timestamps returned by Reddit.
- Activity log for scheduled runs and errors.\n- Rule-based topic, engagement, and experimental title-language signals, generated after successful collection and visible in the dashboard.
- OAuth access and refresh tokens encrypted at rest with AES-GCM using `APP_SESSION_SECRET`.
- Session cookies are HttpOnly, Secure, and SameSite=Lax.

The project includes a transparent, rule-based analysis layer. It groups post titles into a small keyword taxonomy, ranks highly engaged discussions using score + 2 × comments, and reports experimental positive/negative title-word counts. Every insight is derived from collected Reddit posts and its method is disclosed. This is not an LLM, does not understand full post bodies or comments, and its keyword sentiment pulse is not a validated sentiment model. No demo Reddit data or fabricated metrics are displayed.

## Autonomy and safety

The collector runs without a manual button. It reads public subreddit listing data through the authenticated official Reddit API and writes it to the project's D1 database.

It does **not** create posts/comments, vote, send DMs, ban users, remove content, or take moderation actions. These capabilities are not implemented. Do not bypass Reddit API access controls or rate limits. Use Reddit content with external AI providers only if the applicable Reddit terms and permissions allow it.

The current collector checks up to 20 enabled subreddits per run, fetches up to 25 newest posts per subreddit, and spaces subreddit requests by at least 1.1 seconds. Review current Reddit API rules and the permissions on your Reddit app before deployment.

## Required setup before it can run

1. Create a Cloudflare D1 database named `reddit-agent` and put its database ID in `wrangler.toml`.
2. Install dependencies with `npm install`.
3. Apply the D1 schema with `npx wrangler d1 migrations apply reddit-agent --remote`.
4. Configure these Worker secrets:
   - `REDDIT_CLIENT_ID`
   - `REDDIT_CLIENT_SECRET`
   - `REDDIT_REDIRECT_URI`
   - `APP_SESSION_SECRET` (at least 32 characters; use a strong random secret and keep it safe)
5. Configure `REDDIT_USER_AGENT` as a descriptive Reddit API user-agent identifying your app and a valid contact method, following Reddit's current API guidance.
6. Register the exact callback URL `https://YOUR-WORKER.workers.dev/api/auth/callback` in your Reddit app settings and obtain any required Reddit API approval.
7. Deploy with `npm run deploy`.

Never commit credentials or paste them into chat. Keep `APP_SESSION_SECRET` stable: changing it makes previously encrypted Reddit tokens unreadable. If it is lost or intentionally rotated, reconnect Reddit after safely handling the existing token row.

## Schedule

The Worker Cron Trigger is configured as `*/30 * * * *` (every 30 minutes). Cloudflare must be deployed with this configuration for scheduled execution to begin. The dashboard's automation indicator describes the configured schedule; it does not prove that a deployment or a successful collection has occurred. Check the activity log for actual runs and errors.

## API

- `GET /api/health`
- `GET /api/auth/reddit`
- `GET /api/auth/callback`
- `POST /api/auth/logout`
- `GET/POST /api/subreddits`
- `DELETE /api/subreddits/:name`
- `GET /api/posts`
- `GET /api/activity`

Cloudflare quotas, Reddit API limits, and Reddit developer requirements can change. This project does not promise unlimited or universally zero-cost operation.
