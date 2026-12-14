# Reddit AI Agent

Initial Cloudflare Workers + D1 foundation for official-API Reddit monitoring.

## Status

Includes a responsive dashboard, Reddit OAuth authorization-code flow, persistent multi-subreddit watchlist, on-demand collector, post storage, and activity log. This is not yet a complete AI agent: scheduled monitoring, AI analysis, reply drafting, moderation triage, and publishing are not implemented. No demo Reddit data or fabricated metrics are displayed.

## Safe operating model

Monitoring only. No posting, commenting, voting, DMs, bans, or removals. Any future consequential action must require explicit human approval. Use only Reddit-approved API access, comply with current terms and rate limits, and do not scrape or bypass limits. Do not send Reddit content to external AI services unless permitted by Reddit's current terms.

## Deploy

1. Create a Cloudflare D1 database and copy its ID into wrangler.toml.
2. Run npm install.
3. Apply schema: npx wrangler d1 migrations apply reddit-agent --remote
4. Set secrets: REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, REDDIT_REDIRECT_URI, APP_SESSION_SECRET.
5. Register the exact callback URL in your Reddit app settings and obtain any required Reddit API approval.
6. Deploy: npm run deploy.

The callback URL is https://YOUR-WORKER.workers.dev/api/auth/callback. Never commit credentials. Collection is manual/on-demand in this version; automation is deliberately off.

## API

GET /api/health
GET /api/auth/reddit
GET /api/auth/callback
GET /api/subreddits
POST /api/subreddits with {"name":"technology"}
DELETE /api/subreddits/:name
POST /api/monitor/run
GET /api/posts
GET /api/activity

Cloudflare quotas and Reddit API limits can change. This project does not promise unlimited or universally zero-cost operation.