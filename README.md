# CronDayTrader

Automated **Alpaca paper-trading** strategies, with shared symbol configuration and a public GitHub Pages activity dashboard.

> **Paper trading only.** The ORB workflow uses Alpaca's paper-trading mode. This project is experimental software, not investment advice. Review the strategy and test it carefully before relying on automated execution.

## Strategies

- **ORB (Opening Range Breakout):** `strategies/ORB/bot.py`
- **VWAP mean reversion:** `strategies/VWAP/bot.py`
- **Shared symbols and risk settings:** `shared/symbols.yml`

The ORB bot builds its opening range from 9:30–9:45 a.m. New York time, then scans for setups. The VWAP strategy looks for a close back across session VWAP after price has deviated from it by the configured threshold. Both use the shared symbol list and risk limits.

## Required GitHub Actions secrets

Add these secrets to the **`dev` GitHub Actions environment** under **Settings → Environments → dev**:

| Secret | Purpose |
| --- | --- |
| `ALPACA_KEY_ORB` | Alpaca paper-trading API key for ORB |
| `ALPACA_SECRET_ORB` | Alpaca paper-trading API secret for ORB |
| `ALPACA_KEY_VWAP` | Alpaca paper-trading API key for VWAP |
| `ALPACA_SECRET_VWAP` | Alpaca paper-trading API secret for VWAP |

The strategy and data-refresh jobs select the `dev` environment and map these secrets to the environment variables expected by the bots and read-only account refresh.

**Google Drive is not used.** No Google Drive credentials or folder ID are required.

Never put API keys, secrets, account identifiers, or raw broker responses in source files, commits, CSV reports, or the public dashboard. The dashboard intentionally publishes numeric paper-account snapshots (cash, equity, buying power, portfolio value, daily P/L) for both strategies; these exact financial figures are public.

## Shared Python container

The ORB, VWAP, and read-only dashboard-refresh workflow use the shared image:

`ghcr.io/barakbd/crondaytrader:latest`

The image contains **Python 3.12 and the packages in `requirements.txt` only**. It does not contain application source code or credentials. Each workflow checks out the repository commit it is running and mounts that checkout into the container, so the code stays versioned with the workflow run.

The `.github/workflows/build-container-image.yml` workflow builds and publishes the image to GitHub Container Registry when `Dockerfile`, `requirements.txt`, or the image workflow changes on `main`. It publishes both the `latest` tag and a commit-specific `sha-<commit>` tag. You can also start the image build manually from **Actions → build-container-image → Run workflow**.

Alpaca credentials remain in the `dev` GitHub Actions environment and are passed to containers at runtime; they are never included in the image.

## Manual strategy validation

The manual-only workflow `.github/workflows/manual-validate-strategies.yml` is available under **Actions → manual-validate-strategies → Run workflow**. It checks Python syntax, offline P/L calculation tests, the shared symbols/risk configuration, and all report CSV headers. It is manual-only, uses no Alpaca secrets, and does not connect to a broker or submit orders.

## Running ORB

The workflow is `.github/workflows/strategy-orb.yml`.

- It has one weekday scheduled run at 14:00 UTC (9:00 a.m. New York time in winter; 10:00 a.m. during daylight-saving time).
- You can also start it manually from **Actions → strategy-orb → Run workflow**.

A manual run executes the paper-trading bot; it is not merely a dashboard refresh. Only run it when you intend to run the strategy.

The bot records ORB strategy events in `docs/data/orb_events.csv`. After the strategy finishes, `.github/workflows/refresh-dashboard-data.yml` reconciles fills and open positions for **both** strategies, snapshots **both** Alpaca paper accounts, commits all dashboard CSVs, and deploys `docs/` through `.github/workflows/update-pages-dashboard.yml`. The refresh is called even if the strategy job fails, so the dashboard can still receive fresh broker data. VWAP follows the same pattern from `.github/workflows/strategy-vwap.yml`.

### CSV directory and format

Reports live under **`docs/data/`**, not `shared/`. The `shared/` directory is reserved for configuration used by multiple strategies (such as the symbol universe and risk settings).

Each strategy has four CSV reports under `docs/data/`:

- `orb_events.csv` / `vwap_events.csv`: strategy signals and order-submission events. An `order_placed` row is not evidence of a fill.
- `orb_trades.csv` / `vwap_trades.csv`: one row per strategy-tagged bracket order with an entry fill, including actual entry fill, exit fill totals, open quantity, status, and gross realized P/L. Partial exits are included as partial closures.
- `orb_positions.csv` / `vwap_positions.csv`: remaining quantities for open strategy-tagged trades, marked to the latest IEX trade price.
- `orb_account.csv` / `vwap_account.csv`: public numeric snapshots of cash, equity, buying power, portfolio value, prior equity, daily P/L, and snapshot time. No account ID or credentials are written.

New bracket orders are tagged with an ORB or VWAP client-order ID so fills remain attributable even if both API keys access the same paper account. Trade and position reports for both strategies are refreshed by the read-only `refresh-dashboard-data.yml` workflow after every strategy run. Realized P/L is calculated from actual reported fills and is gross before fees. Unrealized P/L is marked per remaining strategy-tagged trade quantity using the latest IEX trade price; it is an estimate, not an account-statement value. Historical bracket orders created before this tagging change are not attributed to either strategy and will not appear in the new ledger. Unfilled orders are not counted as trades.

## GitHub Pages setup (one-time)

The workflow and dashboard files are committed, but the Pages deployment source must be enabled once in repository settings:

1. Open [CronDayTrader → Settings → Pages](https://github.com/barakbd/CronDayTrader/settings/pages).
2. Under **Build and deployment**, set **Source** to **GitHub Actions**.
3. Save the setting if GitHub presents a Save button.
4. To refresh all dashboard data without running either trading strategy, open **Actions → refresh-dashboard-data → Run workflow**. This workflow reconciles both strategy ledgers, snapshots both accounts, commits the reports, and deploys Pages; it never submits orders. The ORB and VWAP workflows call the same workflow automatically after their strategy jobs. Static dashboard files under `docs/` (excluding `docs/data/`) deploy automatically through `update-pages-dashboard.yml`.

After the first successful deployment, the dashboard should be available at:

**https://barakbd.github.io/CronDayTrader/**

If the Pages URL does not load, check the latest **strategy-orb** run in the Actions tab for a failure message.

## Dashboard and report data

The dashboard displays the exact cash balance, equity, buying power, portfolio value, and daily P/L from each strategy's Alpaca paper account. These figures are public because the dashboard and repository are public. Both account snapshots refresh after every strategy workflow run, or on demand through the manual **refresh-dashboard-data** workflow; no strategy bot or order submission runs in that refresh workflow. The dashboard also reports gross realized P/L from actual Alpaca entry/exit fills, unrealized P/L from open strategy-tagged trades, open-trade counts, and trade status. The ORB-versus-VWAP chart compares cumulative realized gross P/L by exit date. Strategy event counts may include synthetic demo rows; an `order_placed` event is not evidence of a fill. P/L is before fees and is not audited accounting.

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

This repository is public, and a GitHub Pages site published from it is public too. Anyone may be able to view the dashboard and CSV reports. Exact numeric paper-account balances are intentionally published at the user's direction. Do not publish credentials, account numbers, account identifiers, or raw/private broker responses.

## Project layout

```text
.github/workflows/build-container-image.yml  Build and publish Python runtime image\nDockerfile                    Python 3.12 runtime image definition\nrequirements.txt              Container Python dependencies\n.github/workflows/strategy-orb.yml     ORB strategy workflow
.github/workflows/strategy-vwap.yml    VWAP strategy workflow
.github/workflows/reusable-refresh-all-dashboard-data.yml Shared all-reports/account refresh
.github/workflows/update-pages-dashboard.yml   Shared Pages deployment implementation
.github/workflows/manual-validate-strategies.yml     Manual safe validation workflow
.github/workflows/publish-dashboard.yml      Automatic/manual Pages deployment
.github/workflows/manual-refresh-all-dashboard-data.yml Manual read-only full dashboard refresh
strategies/ORB/bot.py        ORB paper-trading strategy
strategies/VWAP/bot.py       VWAP mean-reversion paper strategy
shared/symbols.yml           Shared symbols and risk configuration
docs/index.html               Dashboard
shared/reconcile_trades.py    Read-only broker fill/position reconciliation
shared/publish_account_snapshot.py Read-only public account balance snapshot
shared/test_reconcile_trades.py Reconciliation unit tests
docs/data/orb_events.csv      ORB strategy events
docs/data/vwap_events.csv     VWAP strategy events
docs/data/orb_trades.csv      ORB filled-trade ledger
docs/data/vwap_trades.csv     VWAP filled-trade ledger
docs/data/orb_positions.csv   ORB open positions
docs/data/vwap_positions.csv  VWAP open positions
docs/data/orb_account.csv     ORB public account snapshot
docs/data/vwap_account.csv    VWAP public account snapshot
```
