import time
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# ─── Config ───────────────────────────────────────────────────────────────────
BASE_URL      = "http://20.207.122.201/evaluation-service"
AUTH_BODY     = {
    "email":        "av.sc.u4aie23123@av.students.amrita.edu",
    "name":         "mamidala sathvika",
    "rollNo":       "av.sc.u4aie23123",
    "accessCode":   "PTBMmQ",
    "clientID":     "85ac983a-5485-4f92-afff-d35b3512a2fc",
    "clientSecret": "cdBxzARjMAFhQUMY",
}

app = FastAPI(title="Vehicle Maintenance Scheduler")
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


# ─── Knapsack DP ──────────────────────────────────────────────────────────────
def knapsack(capacity: int, tasks: list) -> dict:
    n = len(tasks)
    dp = [[0] * (capacity + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        w = tasks[i - 1]["Duration"]
        v = tasks[i - 1]["Impact"]
        for c in range(capacity + 1):
            if w > c:
                dp[i][c] = dp[i - 1][c]
            else:
                dp[i][c] = max(dp[i - 1][c], dp[i - 1][c - w] + v)
    selected, c = [], capacity
    for i in range(n, 0, -1):
        if dp[i][c] != dp[i - 1][c]:
            selected.append(tasks[i - 1])
            c -= tasks[i - 1]["Duration"]
    return {
        "selected_tasks":  selected,
        "total_impact":    dp[n][capacity],
        "total_duration":  sum(t["Duration"] for t in selected),
    }


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "service": "vehicle_maintenance_scheduler"}


@app.get("/vehicle-scheduling/depots")
async def list_depots():
    await Log("list_depots", "INFO", "vehicle_scheduling", "Fetching depots")
    try:
        data = await api_get("/depots")
        await Log("list_depots", "INFO", "vehicle_scheduling",
                  f"Fetched {len(data.get('depots', []))} depots")
        return data
    except Exception as e:
        await Log("list_depots", "ERROR", "vehicle_scheduling", str(e))
        raise HTTPException(status_code=502, detail=str(e))


@app.get("/vehicle-scheduling/vehicles")
async def list_vehicles():
    await Log("list_vehicles", "INFO", "vehicle_scheduling", "Fetching vehicles")
    try:
        data = await api_get("/vehicles")
        await Log("list_vehicles", "INFO", "vehicle_scheduling",
                  f"Fetched {len(data.get('vehicles', []))} vehicles")
        return data
    except Exception as e:
        await Log("list_vehicles", "ERROR", "vehicle_scheduling", str(e))
        raise HTTPException(status_code=502, detail=str(e))


@app.get("/vehicle-scheduling/schedule")
async def schedule_all():
    await Log("schedule_all", "INFO", "vehicle_scheduling",
              "Computing optimal schedule for all depots")
    try:
        depots   = (await api_get("/depots")).get("depots", [])
        vehicles = (await api_get("/vehicles")).get("vehicles", [])

        results = []
        for depot in depots:
            r = knapsack(depot["MechanicHours"], vehicles)
            results.append({
                "depot_id":              depot["ID"],
                "mechanic_hours_budget": depot["MechanicHours"],
                "total_duration_used":   r["total_duration"],
                "total_impact_score":    r["total_impact"],
                "selected_tasks":        r["selected_tasks"],
            })
            await Log("schedule_all", "INFO", "vehicle_scheduling",
                      f"Depot {depot['ID']}: impact={r['total_impact']}, "
                      f"hours={r['total_duration']}/{depot['MechanicHours']}")

        combined = sum(x["total_impact_score"] for x in results)
        await Log("schedule_all", "INFO", "vehicle_scheduling",
                  f"All depots done. Combined impact={combined}")

        return {
            "total_depots":             len(depots),
            "total_vehicles_available": len(vehicles),
            "combined_impact_score":    combined,
            "depot_schedules":          results,
        }
    except Exception as e:
        await Log("schedule_all", "ERROR", "vehicle_scheduling", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/vehicle-scheduling/schedule/{depot_id}")
async def schedule_depot(depot_id: int):
    await Log("schedule_depot", "INFO", "vehicle_scheduling",
              f"Computing schedule for depot {depot_id}")
    try:
        depots   = (await api_get("/depots")).get("depots", [])
        vehicles = (await api_get("/vehicles")).get("vehicles", [])

        depot = next((d for d in depots if d["ID"] == depot_id), None)
        if not depot:
            raise HTTPException(status_code=404, detail=f"Depot {depot_id} not found")

        r = knapsack(depot["MechanicHours"], vehicles)
        await Log("schedule_depot", "INFO", "vehicle_scheduling",
                  f"Depot {depot_id}: impact={r['total_impact']}, "
                  f"hours={r['total_duration']}/{depot['MechanicHours']}")

        return {
            "depot_id":              depot_id,
            "mechanic_hours_budget": depot["MechanicHours"],
            "total_duration_used":   r["total_duration"],
            "total_impact_score":    r["total_impact"],
            "selected_tasks":        r["selected_tasks"],
        }
    except HTTPException:
        raise
    except Exception as e:
        await Log("schedule_depot", "ERROR", "vehicle_scheduling", str(e))
        raise HTTPException(status_code=500, detail=str(e))