# CronDayTrader

Automated **Alpaca paper-trading** strategies, with shared symbol configuration and a public GitHub Pages activity dashboard.

> **Paper trading only.** The ORB workflow uses Alpaca's paper-trading mode. This project is experimental software, not investment advice. Review the strategy and test it carefully before relying on automated execution.

## Strategies

- **ORB (Opening Range Breakout):** `strategies/ORB/bot.py`
- **Shared symbols and risk settings:** `shared/symbols.yml`

The ORB bot builds its opening range from 9:30–9:45 a.m. New York time, then scans for setups. It uses the shared symbol list and configured risk limits.

## Required GitHub Actions secrets

Add these repository secrets under **Settings → Secrets and variables → Actions**:

| Secret | Purpose |
| --- | --- |
| `ALPACA_KEY_ORB` | Alpaca paper-trading API key for ORB |
| `ALPACA_SECRET_ORB` | Alpaca paper-trading API secret for ORB |

The workflow maps these secrets to the environment variables expected by the bot.

**Google Drive is not used.** No Google Drive credentials or folder ID are required.

Never put API keys, secrets, account identifiers, or other private information in source files, commits, CSV reports, or the public dashboard.

## Running ORB

The workflow is `.github/workflows/orb.yml`.

- It has weekday scheduled runs at 13:00 and 14:00 UTC.
- You can also start it manually from **Actions → ORB bot and GitHub Pages → Run workflow**.

A manual run executes the paper-trading bot; it is not merely a dashboard refresh. Only run it when you intend to run the strategy.

The bot records strategy events in `docs/data/orb_events.csv`. The workflow commits new report rows and then deploys the `docs/` directory to GitHub Pages.

## GitHub Pages setup (one-time)

The workflow and dashboard files are committed, but the Pages deployment source must be enabled once in repository settings:

1. Open [CronDayTrader → Settings → Pages](https://github.com/barakbd/CronDayTrader/settings/pages).
2. Under **Build and deployment**, set **Source** to **GitHub Actions**.
3. Save the setting if GitHub presents a Save button.
4. Open the repository's **Actions** tab and run **ORB bot and GitHub Pages** manually when ready, or wait for its next scheduled run.

After the first successful deployment, the dashboard should be available at:

**https://barakbd.github.io/CronDayTrader/**

If the Pages URL does not load, check the latest **ORB bot and GitHub Pages** run in the Actions tab for a failure message.

## Dashboard and report data

The dashboard is built from the public CSV at `docs/data/orb_events.csv` and currently summarizes:

- Recorded strategy events
- Submitted orders
- Skipped setups
- No-setup results
- Event counts by symbol and recent event history

**Important reporting limitation:** these are strategy events and order-submission records. They do not yet confirm that an order filled, that an exit executed, or what the realized profit or loss was. Do not interpret an `order_placed` event as a completed trade or use the current dashboard as a P&L statement. Fill, exit, and realized-P&L tracking must be added before the dashboard can report actual trading performance.

## Public repository and data warning

This repository is public, and a GitHub Pages site published from it is public too. Anyone may be able to view the dashboard and CSV report. Keep the report limited to non-sensitive strategy activity and performance information. Do not publish credentials, account numbers, account identifiers, or private broker responses.

## Project layout

```text
.github/workflows/orb.yml    ORB schedule and Pages deployment
strategies/ORB/bot.py        ORB paper-trading strategy
shared/symbols.yml           Shared symbols and risk configuration
docs/index.html               Dashboard
docs/data/orb_events.csv      Public ORB event history
```
