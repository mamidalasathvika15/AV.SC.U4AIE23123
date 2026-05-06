import asyncio
import heapq
import time
from datetime import datetime

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

# ─── Config ───────────────────────────────────────────────────────────────────
BASE_URL  = "http://20.207.122.201/evaluation-service"
AUTH_BODY = {
    "email":        "av.sc.u4aie23123@av.students.amrita.edu",
    "name":         "mamidala sathvika",
    "rollNo":       "av.sc.u4aie23123",
    "accessCode":   "PTBMmQ",
    "clientID":     "85ac983a-5485-4f92-afff-d35b3512a2fc",
    "clientSecret": "cdBxzARjMAFhQUMY",
}

TYPE_WEIGHT = {"Placement": 3, "Result": 2, "Event": 1}

app = FastAPI(title="Campus Notifications Microservice")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ─── Token cache ──────────────────────────────────────────────────────────────
_token = {"value": None, "exp": 0}


async def get_token() -> str:
    if _token["value"] and time.time() < _token["exp"]:
        return _token["value"]
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post(f"{BASE_URL}/auth", json=AUTH_BODY)
        r.raise_for_status()
        d = r.json()
    tok = d.get("access_token")
    _token["value"] = tok
    _token["exp"]   = time.time() + 3500
    return tok


async def api_get(path: str) -> dict:
    tok = await get_token()
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(
            f"{BASE_URL}{path}",
            headers={"Authorization": f"Bearer {tok}"},
        )
        r.raise_for_status()
        return r.json()


# ─── Logger ───────────────────────────────────────────────────────────────────
async def Log(stack: str, level: str, pkg: str, message: str):
    try:
        tok = await get_token()
        async with httpx.AsyncClient(timeout=15) as c:
            await c.post(
                f"{BASE_URL}/logs",
                json={"stack": stack, "level": level, "package": pkg, "message": message},
                headers={"Authorization": f"Bearer {tok}"},
            )
    except Exception as e:
        print(f"[LOG] {level} | {pkg} | {message} | err={e}")


# ─── Notification cache (30s TTL) ─────────────────────────────────────────────
_notif_cache: list = []
_cache_ts: float   = 0.0
CACHE_TTL           = 30


async def fetch_notifications() -> list:
    global _notif_cache, _cache_ts
    if _notif_cache and (time.time() - _cache_ts) < CACHE_TTL:
        return _notif_cache
    data = await api_get("/notifications")
    _notif_cache = data.get("notifications", [])
    _cache_ts    = time.time()
    await Log("fetch_notifications", "INFO", "campus_notifications",
              f"Fetched {len(_notif_cache)} notifications")
    return _notif_cache


# ─── Priority score ───────────────────────────────────────────────────────────
def priority_score(notif: dict) -> float:
    type_w = TYPE_WEIGHT.get(notif.get("Type", "Event"), 1)
    try:
        ts = datetime.fromisoformat(
            notif["Timestamp"].replace("Z", "+00:00")
        ).timestamp()
    except Exception:
        ts = 0.0
    return type_w * 1_000_000 + ts


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "service": "campus_notifications"}


@app.get("/notifications/priority")
async def priority_inbox(
    top: int = Query(default=10, ge=1, le=100)
):
    await Log("priority_inbox", "INFO", "campus_notifications",
              f"Priority inbox requested, top={top}")
    try:
        notifications = await fetch_notifications()
        heap = []
        for n in notifications:
            score = priority_score(n)
            heapq.heappush(heap, (-score, n.get("Timestamp", ""), n))
        top_n = []
        for _ in range(min(top, len(heap))):
            _, _, notif = heapq.heappop(heap)
            top_n.append(notif)
        await Log("priority_inbox", "INFO", "campus_notifications",
                  f"Returning {len(top_n)} priority notifications")
        return {
            "top":            top,
            "returned":       len(top_n),
            "priority_order": "Placement > Result > Event, then newest first",
            "notifications":  top_n,
        }
    except Exception as e:
        await Log("priority_inbox", "ERROR", "campus_notifications", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/notifications")
async def get_all_notifications(
    type: str = Query(default=None)
):
    await Log("get_notifications", "INFO", "campus_notifications",
              f"Fetching notifications, type={type}")
    try:
        notifications = await fetch_notifications()
        if type:
            notifications = [n for n in notifications
                             if n.get("Type", "").lower() == type.lower()]
        return {"count": len(notifications), "notifications": notifications}
    except Exception as e:
        await Log("get_notifications", "ERROR", "campus_notifications", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/notifications/stream/live")
async def notification_stream():
    import json

    async def event_generator():
        seen: set = set()
        await Log("sse_stream", "INFO", "campus_notifications", "SSE client connected")
        try:
            while True:
                try:
                    notifications = await fetch_notifications()
                    for n in notifications:
                        nid = n.get("ID")
                        if nid and nid not in seen:
                            seen.add(nid)
                            yield f"data: {json.dumps(n)}\n\n"
                except Exception as e:
                    yield f"data: {{\"error\": \"{e}\"}}\n\n"
                await asyncio.sleep(5)
        except asyncio.CancelledError:
            pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/notifications/{notification_id}")
async def get_notification(notification_id: str):
    await Log("get_notification", "INFO", "campus_notifications",
              f"Fetching notification {notification_id}")
    try:
        notifications = await fetch_notifications()
        notif = next((n for n in notifications if n.get("ID") == notification_id), None)
        if not notif:
            raise HTTPException(status_code=404,
                                detail=f"Notification {notification_id} not found")
        return notif
    except HTTPException:
        raise
    except Exception as e:
        await Log("get_notification", "ERROR", "campus_notifications", str(e))
        raise HTTPException(status_code=500, detail=str(e))