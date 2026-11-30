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

The workflow `.github/workflows/validate-strategies.yml` is available under **Actions → Validate strategies → Run workflow**. It checks Python syntax, offline P/L calculation tests, the shared symbols/risk configuration, and all report CSV headers. It is manual-only, uses no Alpaca secrets, and does not connect to a broker or submit orders.

## Running ORB

The workflow is `.github/workflows/orb.yml`.

- It has one weekday scheduled run at 14:00 UTC (9:00 a.m. New York time in winter; 10:00 a.m. during daylight-saving time).
- You can also start it manually from **Actions → ORB bot and GitHub Pages → Run workflow**.

A manual run executes the paper-trading bot; it is not merely a dashboard refresh. Only run it when you intend to run the strategy.

The bot records ORB strategy events in `docs/data/orb_events.csv`. After the strategy finishes, a separate read-only reconciliation step fetches actual filled bracket orders and current paper-account positions from Alpaca, writes the trade and position CSVs, commits all updated reports, and deploys `docs/` to GitHub Pages.

### CSV directory and format

Reports live under **`docs/data/`**, not `shared/`. The `shared/` directory is reserved for configuration used by multiple strategies (such as the symbol universe and risk settings).

Each strategy has three CSV reports under `docs/data/`:

- `orb_events.csv` / `vwap_events.csv`: strategy signals and order-submission events. An `order_placed` row is not evidence of a fill.
- `orb_trades.csv` / `vwap_trades.csv`: one row per strategy-tagged bracket order with an entry fill, including actual entry fill, exit fill totals, open quantity, status, and gross realized P/L. Partial exits are included as partial closures.
- `orb_positions.csv` / `vwap_positions.csv`: remaining quantities for open strategy-tagged trades, marked to the latest IEX trade price.

New bracket orders are tagged with an ORB or VWAP client-order ID so fills remain attributable even if both API keys access the same paper account. Trade and position reports are refreshed by a read-only Alpaca reconciliation step after each strategy run. Realized P/L is calculated from actual reported fills and is gross before fees. Unrealized P/L is marked per remaining strategy-tagged trade quantity using the latest IEX trade price; it is an estimate, not an account-statement value. Historical bracket orders created before this tagging change are not attributed to either strategy and will not appear in the new ledger. Unfilled orders are not counted as trades.

## GitHub Pages setup (one-time)

The workflow and dashboard files are committed, but the Pages deployment source must be enabled once in repository settings:

1. Open [CronDayTrader → Settings → Pages](https://github.com/barakbd/CronDayTrader/settings/pages).
2. Under **Build and deployment**, set **Source** to **GitHub Actions**.
3. Save the setting if GitHub presents a Save button.
4. To publish only the dashboard without running either trading strategy, open **Actions → Deploy dashboard only → Run workflow**. The ORB and VWAP workflows also deploy Pages after their strategy and reporting steps.

After the first successful deployment, the dashboard should be available at:

**https://barakbd.github.io/CronDayTrader/**

If the Pages URL does not load, check the latest **ORB bot and GitHub Pages** run in the Actions tab for a failure message.

## Dashboard and report data

The dashboard reports gross realized P/L from actual Alpaca entry/exit fills, unrealized P/L from current open positions, open-position counts, and trade status. Strategy event counts are shown separately and may include synthetic demo rows used for the dashboard preview. Do not interpret an `order_placed` event as a filled trade. P/L is gross before fees and should be treated as paper-account reporting, not audited accounting.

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
.github/workflows/deploy-dashboard.yml       Manual dashboard-only deployment
strategies/ORB/bot.py        ORB paper-trading strategy
strategies/VWAP/bot.py       VWAP mean-reversion paper strategy
shared/symbols.yml           Shared symbols and risk configuration
docs/index.html               Dashboard
shared/reconcile_trades.py    Read-only broker fill/position reconciliation
shared/test_reconcile_trades.py Reconciliation unit tests
docs/data/orb_events.csv      ORB strategy events
docs/data/vwap_events.csv     VWAP strategy events
docs/data/orb_trades.csv      ORB filled-trade ledger
docs/data/vwap_trades.csv     VWAP filled-trade ledger
docs/data/orb_positions.csv   ORB open positions
docs/data/vwap_positions.csv  VWAP open positions
```
