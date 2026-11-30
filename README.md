# CronDayTrader

Automated **Alpaca paper-trading** strategies, with shared symbol configuration and a public GitHub Pages activity dashboard.

> **Paper trading only.** The ORB workflow uses Alpaca's paper-trading mode. This project is experimental software, not investment advice. Review the strategy and test it carefully before relying on automated execution.

## Strategies

- **ORB (Opening Range Breakout):** `strategies/ORB/bot.py`
- **VWAP mean reversion:** `strategies/VWAP/bot.py`
- **Shared symbols and risk settings:** `shared/symbols.yml`

The ORB bot builds its opening range from 9:30–9:45 a.m. New York time, then scans for setups. The VWAP strategy looks for a close back across session VWAP after price has deviated from it by the configured threshold. Both use the shared symbol list and risk limits.

## Required GitHub Actions secrets

Add these repository secrets under **Settings → Secrets and variables → Actions**:

| Secret | Purpose |
| --- | --- |
| `ALPACA_KEY_ORB` | Alpaca paper-trading API key for ORB |
| `ALPACA_SECRET_ORB` | Alpaca paper-trading API secret for ORB |
| `ALPACA_KEY_VWAP` | Alpaca paper-trading API key for VWAP |
| `ALPACA_SECRET_VWAP` | Alpaca paper-trading API secret for VWAP |

The workflow maps these secrets to the environment variables expected by the bot.

**Google Drive is not used.** No Google Drive credentials or folder ID are required.

Never put API keys, secrets, account identifiers, or other private information in source files, commits, CSV reports, or the public dashboard.

## Manual strategy validation

The workflow `.github/workflows/validate-strategies.yml` is available under **Actions → Validate strategies → Run workflow**. It checks Python syntax, the shared symbols/risk configuration, and the report CSV headers. It is manual-only, uses no Alpaca secrets, and does not connect to a broker or submit orders.

## Running ORB

The workflow is `.github/workflows/orb.yml`.

- It has one weekday scheduled run at 14:00 UTC (9:00 a.m. New York time in winter; 10:00 a.m. during daylight-saving time).
- You can also start it manually from **Actions → ORB bot and GitHub Pages → Run workflow**.

A manual run executes the paper-trading bot; it is not merely a dashboard refresh. Only run it when you intend to run the strategy.

The bot records ORB strategy events in `docs/data/orb_events.csv`. The workflow commits new report rows and then deploys the `docs/` directory to GitHub Pages.

### CSV directory and format

Reports live under **`docs/data/`**, not `shared/`. The `shared/` directory is reserved for configuration used by multiple strategies (such as the symbol universe and risk settings).

Each strategy writes one event CSV: `docs/data/orb_events.csv` and `docs/data/vwap_events.csv`. It uses an **event-log (long) format**: each row is one strategy event, with fields such as timestamp, date, symbol, event type, side, quantity, entry, stop, and target. In other words, the date and symbol are columns describing each row; symbols are not spread across separate columns. This keeps the format flexible when a strategy generates several events for the same symbol on one day.

Each CSV uses the same columns and retains a strategy name, allowing the dashboard to combine files and compare strategies. Future strategies can add their own CSV using the same schema.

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

The dashboard combines the public strategy CSVs in `docs/data/` and currently summarizes:

- Recorded strategy events
- Submitted orders
- Skipped setups
- No-setup results
- Event counts by symbol and recent event history

**Important reporting limitation:** these are strategy events and order-submission records. They do not yet confirm that an order filled, that an exit executed, or what the realized profit or loss was. Do not interpret an `order_placed` event as a completed trade or use the current dashboard as a P&L statement. Fill, exit, and realized-P&L tracking must be added before the dashboard can report actual trading performance.

## Dashboard layout preview

The following is a **conceptual text mockup**, not a screenshot of the live site. It illustrates the intended information hierarchy; the live dashboard may differ as it evolves.

```text
+--------------------------------------------------------------+
| CronDayTrader                         Paper-trading activity |
+------------------+------------------+------------------------+
| Recorded events  | Orders submitted | Skipped / no setup     |
|       0          |        0         |          0             |
+--------------------------------------------------------------+
| Activity by symbol                                             |
| QQQ   .............                                           |
| SPY   .........                                               |
| IWM   ....                                                     |
| DIA   ...                                                      |
+--------------------------------------------------------------+
| Recent events                                                  |
| Time (NY)    Strategy  Symbol  Event            Side   Qty    |
| --           ORB       --      Waiting for first run           |
+--------------------------------------------------------------+
| View or download raw event CSV                                |
+--------------------------------------------------------------+
```

The zeroes and empty activity above are placeholders for illustration, not live trading results.

## Public repository and data warning

This repository is public, and a GitHub Pages site published from it is public too. Anyone may be able to view the dashboard and CSV report. Keep the report limited to non-sensitive strategy activity and performance information. Do not publish credentials, account numbers, account identifiers, or private broker responses.

## Project layout

```text
 .github/workflows/orb.yml    ORB strategy workflow
.github/workflows/vwap.yml   VWAP strategy workflow
.github/workflows/reusable-commit-reports.yml  Shared CSV commit workflow
.github/workflows/reusable-deploy-pages.yml   Shared Pages deployment workflow
.github/workflows/validate-strategies.yml     Manual safe validation workflow
strategies/ORB/bot.py        ORB paper-trading strategy
strategies/VWAP/bot.py       VWAP mean-reversion paper strategy
shared/symbols.yml           Shared symbols and risk configuration
docs/index.html               Dashboard
docs/data/orb_events.csv      Public ORB event history
docs/data/vwap_events.csv     Public VWAP event history
```
