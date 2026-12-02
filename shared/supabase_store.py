"""Dependency-free Supabase REST writer for strategy and dashboard jobs."""
import json, os, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone

def _settings():
    url=os.environ.get("SUPABASE_URL","").rstrip("/")
    key=os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")
    if not url or not key: raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required")
    return url,key

def _request(table,method,payload=None,query=""):
    url,key=_settings()
    endpoint=f"{url}/rest/v1/{table}"+(f"?{query}" if query else "")
    body=None if payload is None else json.dumps(payload,separators=(",",":"),default=str).encode()
    req=urllib.request.Request(endpoint,data=body,method=method,headers={
        "apikey":key,"Content-Type":"application/json",
        "Prefer":"resolution=merge-duplicates,return=minimal"})
    try:
        with urllib.request.urlopen(req,timeout=15) as response: return response.status
    except urllib.error.HTTPError as exc:
        detail=exc.read().decode("utf-8",errors="replace")[:1000]
        raise RuntimeError(f"Supabase {table} write failed ({exc.code}): {detail}") from exc

def insert_strategy_event(row):
    import uuid
    record=dict(row); record["event_id"]=str(uuid.uuid4())
    record.setdefault("created_at",datetime.now(timezone.utc).isoformat(timespec="seconds"))
    _request("strategy_events","POST",record)
    return record["event_id"]

def upsert_dashboard_records(record_type,strategy,rows,key_field):
    records=[]
    for row in rows:
        key=str(row.get(key_field,"") or "")
        if not key: raise ValueError(f"Missing {key_field} for {record_type} record")
        records.append({"record_type":record_type,"strategy":strategy,"record_key":key,
            "payload":row,"updated_at":datetime.now(timezone.utc).isoformat(timespec="seconds")})
    if records:
        query=urllib.parse.urlencode({"on_conflict":"record_type,strategy,record_key"})
        _request("dashboard_records","POST",records,query=query)
    return len(records)

def replace_dashboard_records(record_type,strategy,rows,key_field):
    query=urllib.parse.urlencode({"record_type":f"eq.{record_type}","strategy":f"eq.{strategy}"})
    _request("dashboard_records","DELETE",None,query=query)
    return upsert_dashboard_records(record_type,strategy,rows,key_field)
