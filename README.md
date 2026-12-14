# Reddit AI Agent

A Cloudflare Workers + D1 Reddit workspace with scheduled monitoring, transparent analysis, and an individually approved action center.

## Current capabilities

- Private dashboard with Reddit OAuth sign-in.
- Persistent multi-subreddit watchlist.
- Automatic scheduled collection every 30 minutes through Cloudflare Cron Triggers.
- Stores actual post titles, permalinks, authors, scores, comment counts, and timestamps returned by Reddit.
- Rule-based topic, engagement, and experimental title-language signals.
- Encrypted OAuth access and refresh tokens (AES-GCM, key derived from `APP_SESSION_SECRET`).
- Action center for drafting and individually approving posts, comments, votes, direct messages, and moderator actions (remove, approve, ban, unban).
- Audit events for drafted, approved, rejected, executed, and failed actions.

The analysis layer is intentionally transparent: keyword topic grouping, an engagement proxy (score + 2 × comments), and experimental positive/negative title-word counts. It is not an LLM or a validated sentiment model. No demo posts or fabricated metrics are displayed.

## Action approval policy

The agent may research and prepare drafts, but **every external Reddit action requires your explicit approval of that exact action**. Approving one item does not approve other items or future actions. Drafting does not contact Reddit. Approval executes the single queued action and records its outcome.

Supported actions:
- **Posts:** text/self posts to a subreddit.
- **Comments:** comments or replies to a specified Reddit fullname.
- **Votes:** only after you explicitly choose upvote, downvote, or clear vote. The agent must never decide or automate votes. Reddit says votes must be cast by humans; API clients may proxy a human's one-for-one action.
- **Direct messages:** only when the recipient has invited or consented to the message. No unsolicited outreach or bulk messaging.
- **Moderation:** remove/approve content and ban/unban users, only in communities where the connected account has the relevant moderator permissions.

No bulk action endpoint is provided. Do not use the app for spam, repetitive engagement, vote manipulation, unsolicited messages, evading enforcement, or bypassing Reddit limits. Reddit may require app approval and may restrict automated activity. Review Reddit's current Developer Terms, Responsible Builder Policy, and API documentation before enabling the integration.

## OAuth permissions

The connect flow requests: `identity read submit vote privatemessages modposts modcontributors`. Reddit only grants permissions approved for the app/account. The server checks the stored OAuth scope before executing each action. Moderation requests will still fail unless the connected account is a moderator with the required permissions in the target subreddit.

If you previously connected with read-only permissions, reconnect Reddit after deploying this version to grant the new scopes. Do not paste OAuth secrets into chat or commit them.

## Required setup before it can run

1. Create a Cloudflare D1 database named `reddit-agent` and put its database ID in `wrangler.toml`.
2. Install dependencies with `npm install`.
3. Apply all D1 migrations with `npx wrangler d1 migrations apply reddit-agent --remote`.
4. Configure Worker secrets:
   - `REDDIT_CLIENT_ID`
   - `REDDIT_CLIENT_SECRET`
   - `REDDIT_REDIRECT_URI`
   - `APP_SESSION_SECRET` (at least 32 characters; strong random secret)
   - `REDDIT_USER_AGENT` (descriptive app identifier and valid contact method)
5. Register the exact callback URL `https://YOUR-WORKER.workers.dev/api/auth/callback` in your Reddit app settings and obtain any required Reddit API approval.
6. Deploy with `npm run deploy`.
7. Connect Reddit and re-authorize if the OAuth scopes changed.

Never commit credentials or paste them into chat. Keep `APP_SESSION_SECRET` stable: changing it makes previously encrypted Reddit tokens unreadable.

## Deployment status

The repository configuration is not proof of a live deployment. The Worker needs a real D1 database ID, configured secrets, Reddit app approval/authorization, applied migrations, and a successful deployment before these features can run against Reddit.

## Schedule and data

The Cron Trigger is configured as `*/30 * * * *` (every 30 minutes). The collector checks up to 20 enabled subreddits, fetches up to 25 newest posts per subreddit, and spaces subreddit requests by at least 1.1 seconds. Check the activity log for actual successful runs and errors.

Cloudflare quotas, Reddit API limits, and Reddit developer requirements can change. This project does not promise unlimited or universally zero-cost operation.
