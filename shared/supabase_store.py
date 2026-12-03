"""Shared Supabase client and persistence helpers for strategy/dashboard jobs."""
import os
from datetime import datetime, timezone

from supabase import Client, create_client

_client: Client | None = None


def _settings() -> tuple[str, str]:
    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required")
    return url, key


def get_client() -> Client:
    """Create the privileged Supabase client once per process."""
    global _client
    if _client is None:
        url, key = _settings()
        _client = create_client(url, key)
    return _client


def insert_strategy_event(row: dict) -> str:
    import uuid

    record = dict(row)
    record["event_id"] = str(uuid.uuid4())
    record.setdefault(
        "created_at", datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    get_client().table("strategy_events").insert(record).execute()
    return record["event_id"]


def upsert_dashboard_records(
    record_type: str, strategy: str, rows: list[dict], key_field: str
) -> int:
    records = []
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for row in rows:
        key = str(row.get(key_field, "") or "")
        if not key:
            raise ValueError(f"Missing {key_field} for {record_type} record")
        records.append(
            {
                "record_type": record_type,
                "strategy": strategy,
                "record_key": key,
                "payload": row,
                "updated_at": now,
            }
        )
    if records:
        get_client().table("dashboard_records").upsert(
            records, on_conflict="record_type,strategy,record_key"
        ).execute()
    return len(records)


def replace_dashboard_records(
    record_type: str, strategy: str, rows: list[dict], key_field: str
) -> int:
    """Atomically replace positions through a privileged PostgreSQL RPC."""
    if record_type != "positions" or key_field != "trade_id":
        raise ValueError("Atomic replacement is currently supported for positions only")
    for row in rows:
        if not row.get(key_field):
            raise ValueError(f"Missing {key_field} for {record_type} record")
    result = get_client().rpc(
        "replace_strategy_positions",
        {"p_strategy": strategy, "p_rows": rows},
    ).execute()
    return int(result.data or 0)
