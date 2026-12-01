# Deployment

## Option A – systemd (Linux server)
```bash
sudo mkdir -p /opt/weather_pipeline && sudo cp -r . /opt/weather_pipeline
cd /opt/weather_pipeline && python3 -m venv venv && venv/bin/pip install -r requirements.txt
cp .env.example .env && nano .env
sudo cp scripts/weather-pipeline.service /etc/systemd/system/    # adjust ExecStart to venv/bin/python if used
sudo systemctl enable --now weather-pipeline && journalctl -u weather-pipeline -f
```

## Option B – cron
`scripts/install_cron.sh` installs hourly collection, daily report, nightly backup, 15-min dashboard refresh.

## Option C – Docker
```bash
docker compose up -d --build        # reads .env; data persisted in ./database ./logs ./reports
docker compose exec weather-pipeline python -m src.main health
```
The image has a `HEALTHCHECK` using the pipeline's own health command.

## Monitoring hooks
* `scripts/health_check.sh` – exit codes 0/1/2 for Nagios/Uptime/Healthchecks.io.
* `reports/dashboard.html` – serve with `python -m http.server -d reports 8080`.
* `alerts` table – tail with a cron + mail script, or extend `alerts.py` to post to Slack/email.

## Backups
Nightly `backup` (scheduler or cron) → `database/backups/` (7 newest kept). Copy off-box (rclone/S3) for real durability.

## Scaling to the "Enterprise" option
* Cloud: run the container on ECS/Cloud Run/Azure Container Apps with a mounted volume, or move the DB (below).
* PostgreSQL: all SQL lives in `database.py` and `analytics.py`. Replace `sqlite3` with `psycopg`, `?` placeholders with `%s`, `INSERT … ON CONFLICT DO NOTHING` works unchanged, `strftime/printf` in analytics → `to_char/EXTRACT`, and use `schema.sql` with `SERIAL`/`BIGSERIAL` keys.
* Secrets: inject `OWM_API_KEY` via the platform's secret store, never bake it into the image.
