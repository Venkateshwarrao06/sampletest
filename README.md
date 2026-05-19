# Smart Watcher

Smart Watcher monitors an inbox folder for sensor JSON files, analyzes values, detects outliers, and stores summary results in SQLite.

## What It Does

- Watches `inbox/` for new `.json` files
- Waits for file size stability before processing
- Computes average and outlier count
- Deduplicates files using content hash
- Moves processed files to:
  - `processed/` for valid files
  - `error/` for invalid files
  - `duplicates/` for duplicate content
- Writes summary rows to SQLite in `db_data/`

## Project Structure

- `app/main.py` - app entry point
- `app/service.py` - file scanning and worker pipeline
- `app/analysis.py` - analytics logic
- `app/models.py` - input parsing/validation
- `app/storage.py` - SQLite repository
- `tests/` - unit and integration tests
- `docker-compose.yml` - container run config

## Requirements

- Python 3.11+
- pip
- Optional: Docker + Docker Compose

## Local Setup

1. Create and activate a virtual environment
2. Install dependencies

```bash
pip install -r requirements.txt
```

3. Run the app

```bash
python -m app.main
```

## Run Tests

```bash
python -m pytest -q
```

## Docker Run

Build and run with compose:

```bash
docker compose up --build
```

Stop:

```bash
docker compose down
```

## Environment Variables

Common runtime variables:

- `LOG_LEVEL` (default: `INFO`)
- `INBOX_DIR` (default: `/app/inbox`)
- `PROCESSED_DIR` (default: `/app/processed`)
- `ERROR_DIR` (default: `/app/error`)
- `DUPLICATES_DIR` (default: `/app/duplicates`)
- `DB_PATH` (default: `/app/db_data/telemetry.db`)
- `MAX_WORKERS` (default: `10`)
- `POLL_INTERVAL` (default: `0.5`)
- `MOVING_AVERAGE_WINDOW` (default: `3`)

The `docker-compose.yml` supports env var overrides for host/container paths.

## Input File Format

Each file should contain a JSON array of readings, for example:

```json
[
  {"id": 1, "value": 25.4, "timestamp": "2026-03-17T10:00:00Z"},
  {"id": 2, "value": 26.1, "timestamp": "2026-03-17T10:01:00Z"}
]
```

## Notes

- Dedup is based on file content hash, not filename.
- Storage layer accepts both legacy and hash-enabled summary writes.
- Current tests are passing (`12 passed`).
