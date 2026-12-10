# Deploy the desk on Render Free

The repository includes a Blueprint for a single Docker web service and one PostgreSQL database in Singapore. Both resources explicitly select the free plan. The database keeps session cookies' associated runs, evidence, forecast history and paper accounts across web-service restarts. The browser stores only the session identifier and selected run.

## Create the service

1. Make the tested revision available in a Git repository that your Render account can access. The root must contain `render.yaml` and `Dockerfile`. Keep `.env`, `.state` and private provider files out of Git.
2. In Render, choose **New → Blueprint**, select the repository and deployment branch, and review the two free resources. Enter `GROQ_API_KEY` in the secret prompt. The Blueprint supplies the Groq model, private database connection, secure cookies and worker limits.
3. Apply the Blueprint. The image build installs the pinned PostgreSQL and PDF dependencies. Startup applies the database migrations. The service binds to Render's assigned port and answers `/ready` after the forecast tables are accessible.
4. Open the assigned HTTPS address and run the fixture, open a source passage, submit a challenge and inspect the portfolio. Start a live refresh separately. Record the public URL, Git revision, actual coverage and resulting forecast status. Restart the web service and reopen a saved run using the same browser session.

The free web service sleeps after 15 idle minutes and can take about a minute to wake. Its filesystem is ephemeral. The free PostgreSQL database provides 1 GB for 30 days. One free database is available per workspace. Existing database usage can affect eligibility. The Blueprint disables automatic deploys so the owner controls the judged revision. [Render free-tier limits](https://render.com/docs/free) · [Blueprint reference](https://render.com/docs/blueprint-spec)

For an existing service, set `GROQ_API_KEY` in Render’s **Environment** and verify `PRAMAAN_MODEL_PROVIDER=groq` and `PRAMAAN_MODEL=openai/gpt-oss-120b`. Deploy the revision that includes the Groq adapter, then start a live refresh and check its model calls. [Render environment variables](https://render.com/docs/configure-environment-variables)

## Recover and preserve records

The `/health` endpoint checks the web process and `/ready` checks database access. A database outage returns HTTP 503 from the readiness check. Healthy database access alone does not establish model or source availability. Inspect a live run's source issues and model call records for those checks.

Both endpoints accept GET and HEAD. For a recurring process check, use `/health` at a five-minute interval. Use `/ready` when alerts should also cover database outages. If an older deployment returns 501 to HEAD, use an UptimeRobot Keyword monitor for `/health` with the keyword `"process": "up"`. Keyword monitors use GET on every plan. On a paid plan you can also select GET in the HTTP monitor's **Advanced Settings → HTTP Method**. [UptimeRobot monitor settings](https://uptimerobot.com/knowledge-hub/monitoring/what-is-http-monitoring/)

The web service opens short database transactions. Quota checks, order approvals, fills, and outcome imports serialize their reads and writes. On a deployment overlap a new coordinator allows the previous instance's active workers to finish. A recovery sweep fails interrupted PostgreSQL runs after their three-minute execution budget and grace period, then the database closes pending orders for those runs. SQLite preview startup recovers interrupted local runs immediately.

Free Render PostgreSQL lacks managed backups. Before expiration, use an owner-controlled private connection and `pg_dump -Fc` to create a private export; restore into an empty PostgreSQL database with `pg_restore`. The Blueprint disables public database ingress. If the owner chooses to export from a trusted external machine, temporarily allow only that machine's IP in Render, use TLS, then restore the private access rule. Backups contain session identifiers and submitted evidence. Keep them outside public repository and submission files. [Render PostgreSQL](https://render.com/docs/postgresql-creating-connecting)

Local development uses SQLite by default. To use an empty local PostgreSQL database install `requirements-postgres.txt`, set `DESK_DATABASE_URL`, and unset or empty `DESK_DB` (including in `.env`). An explicit SQLite path takes precedence so isolated tests cannot accidentally write to a shared deployment.
