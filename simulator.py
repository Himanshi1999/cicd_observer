import httpx
import asyncio
import random
from datetime import datetime

# Where our FastAPI service will be running
SERVICE_URL = "http://localhost:8000"

# Realistic fake pipeline failures
FAILURE_SCENARIOS = [
    {
        "repo_name":    "himanshi/github/device",
        "branch":       "main",
        "stage":        "test",
        "triggered_by": "himanshi",
        "logs": """
Running test suite...
FAILED: test_sensor_calibration
AssertionError: expected 98.6, got 97.1
File tests/test_device.py line 47 in test_sensor_calibration
FAILED: test_threshold_check
AssertionError: threshold 0.95 not met, got 0.87
File tests/test_device.py line 89 in test_threshold_check
2 failed, 498 passed in 43.2s
"""
    },
    {
        "repo_name":    "himanshi/github/cloud-platform",
        "branch":       "feature/new-api",
        "stage":        "build",
        "triggered_by": "john",
        "logs": """
Step 3/8 : RUN pip install -r requirements.txt
Error: ENOSPC: no space left on device
error: failed to solve: failed to read dockerfile
error opening /var/lib/docker/tmp: no space left on device
Build failed with exit code 1
"""
    },
    {
        "repo_name":    "himanshi/github/device-firmware",
        "branch":       "feature/sensor-fix",
        "stage":        "deploy",
        "triggered_by": "sarah",
        "logs": """
Deploying to staging environment...
Waiting for health check...
Health check timed out after 300s
Service did not respond on port 8080
Deployment deadline exceeded
Rolling back to previous version
"""
    },
    {
        "repo_name":    "himanshi/github/test-framework",
        "branch":       "main",
        "stage":        "test",
        "triggered_by": "himanshi",
        "logs": """
Running integration tests...
FAILED: test_device_connection
ConnectionRefusedError: [Errno 111] Connection refused
FAILED: test_data_sync
ConnectionRefusedError: [Errno 111] Connection refused
Missing environment variable: DEVICE_HOST
Check your .env configuration
48 failed, 12 passed
"""
    },
    {
        "repo_name":    "himanshi/github/cloud-platform",
        "branch":       "main",
        "stage":        "install",
        "triggered_by": "mike",
        "logs": """
Collecting dependencies...
ERROR: Could not find a version that satisfies the requirement
fastapi==99.0.0 (from versions: 0.68.0, 0.95.0, 0.100.0)
ModuleNotFoundError: No module named 'sensor_utils'
ERROR: pip's dependency resolver does not support this constraint
"""
    },
    {
        "repo_name":    "himanshi/github/device-firmware",
        "branch":       "hotfix/critical-patch",
        "stage":        "integration",
        "triggered_by": "himanshi",
        "logs": """
Running integration suite...
FAILED: test_end_to_end_device_flow
This test is known to be intermittent in CI environments
Random seed: 42 - sometimes passes, sometimes fails
Flaky behavior observed across 3 runs
1 failed, 99 passed
"""
    },
]

async def send_event(client: httpx.AsyncClient, scenario: dict) -> dict:
    """Send one pipeline failure event to our service"""

    pipeline_id = f"run-{random.randint(1000, 9999)}"

    payload = {
        "pipeline_id":  pipeline_id,
        "repo_name":    scenario["repo_name"],
        "branch":       scenario["branch"],
        "stage":        scenario["stage"],
        "status":       "failed",
        "logs":         scenario["logs"].strip(),
        "triggered_by": scenario["triggered_by"],
        "timestamp":    datetime.now().isoformat()
    }

    response = await client.post(
        f"{SERVICE_URL}/pipeline/event",
        json    = payload,
        timeout = 30.0
    )

    return response.json()

async def run_simulation(count: int = 6, delay: float = 2.0):
    """
    Fire `count` fake pipeline failure events at the service.
    `delay` seconds between each — so we can watch them come in.
    """
    print(f"Starting simulation — sending {count} failure events")
    print(f"Delay between events: {delay}s")
    print("-" * 50)

    async with httpx.AsyncClient() as client:
        for i in range(count):
            # Pick a scenario — cycle through all of them
            scenario = FAILURE_SCENARIOS[i % len(FAILURE_SCENARIOS)]

            print(f"\n[{i+1}/{count}] Sending: {scenario['repo_name']} "
                  f"— {scenario['stage']} failure")

            try:
                result = await send_event(client, scenario)
                print(f"  pipeline_id:  {result.get('pipeline_id')}")
                print(f"  category:     {result.get('category')}")
                print(f"  severity:     {result.get('severity')}")
                print(f"  root_cause:   {result.get('root_cause')}")
                print(f"  triage_ms:    {result.get('triage_time_ms')}ms")

            except httpx.ConnectError:
                print("  ERROR: Could not connect to service.")
                print("  Make sure 'uvicorn main:app --reload' is running.")
                break
            except Exception as e:
                print(f"  ERROR: {e}")

            if i < count - 1:
                print(f"  waiting {delay}s...")
                await asyncio.sleep(delay)

    print("\n" + "-" * 50)
    print("Simulation complete.")
    print(f"Check dashboard: {SERVICE_URL}/dashboard")
    print(f"Check stats:     {SERVICE_URL}/stats")

if __name__ == "__main__":
    asyncio.run(run_simulation())