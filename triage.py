from google import genai
import os
import json
import time
import random
from models import TriageResult, FailureCategory, Severity

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = "gemini-2.0-flash-lite"

# Toggle this when quota resets
MOCK_MODE = True

TRIAGE_PROMPT = """You are a senior DevOps engineer analyzing a CI/CD pipeline failure.
Analyze the failure logs below and return a JSON diagnosis.

Pipeline details:
- Repository: {repo_name}
- Branch: {branch}
- Stage that failed: {stage}
- Triggered by: {triggered_by}

Failure logs:
{logs}

Return ONLY valid JSON with exactly these fields, nothing else:
{{
    "category": one of: test_failure | infra_failure | flaky_test | config_error | dependency | timeout | unknown,
    "severity": one of: low | medium | high | critical,
    "root_cause": "one sentence describing the exact root cause",
    "suggested_fix": "one sentence describing what the developer should do",
    "confidence": a float between 0.0 and 1.0 indicating how confident you are
}}

Rules:
- test_failure: actual code logic is broken, tests are correct
- infra_failure: server, network, disk, memory issues
- flaky_test: test passes sometimes, fails sometimes, not a code issue
- config_error: wrong environment variable, missing config, wrong path
- dependency: external package, library, or service is broken
- timeout: step took too long
- critical severity: production is broken or will be broken
- high severity: blocks the team from merging or deploying
- medium severity: needs attention today but not blocking
- low severity: minor, can wait
"""


class TriageService:

    def triage(self, pipeline_id: str, repo_name: str,
               branch: str, stage: str,
               triggered_by: str, logs: str) -> TriageResult:

        if MOCK_MODE:
            print("[MOCK MODE] Skipping Gemini API call")
            return self._mock_triage(pipeline_id, logs)
        else:
            print("[LIVE MODE] Calling Gemini API")
            return self._llm_triage(pipeline_id, repo_name, branch,
                                    stage, triggered_by, logs)

    def _llm_triage(self, pipeline_id: str, repo_name: str,
                    branch: str, stage: str,
                    triggered_by: str, logs: str) -> TriageResult:
        """Real path — calls Gemini API"""

        prompt = TRIAGE_PROMPT.format(
            repo_name    = repo_name,
            branch       = branch,
            stage        = stage,
            triggered_by = triggered_by,
            logs         = logs[:3000]
        )

        start = time.time()

        try:
            response = client.models.generate_content(
                model    = MODEL,
                contents = prompt
            )
            raw = response.text.strip()

            # Strip markdown code fences if Gemini adds them
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            raw = raw.strip()

            data = json.loads(raw)

        except json.JSONDecodeError:
            data = {
                "category":      "unknown",
                "severity":      "medium",
                "root_cause":    "Could not parse AI response",
                "suggested_fix": "Review logs manually",
                "confidence":    0.0
            }
        except Exception as e:
            data = {
                "category":      "unknown",
                "severity":      "medium",
                "root_cause":    f"Triage service error: {str(e)}",
                "suggested_fix": "Review logs manually",
                "confidence":    0.0
            }

        triage_time_ms = (time.time() - start) * 1000

        return TriageResult(
            pipeline_id    = pipeline_id,
            category       = FailureCategory(data["category"]),
            severity       = Severity(data["severity"]),
            root_cause     = data["root_cause"],
            suggested_fix  = data["suggested_fix"],
            confidence     = float(data["confidence"]),
            triage_time_ms = round(triage_time_ms, 2)
        )

    def _mock_triage(self, pipeline_id: str, logs: str) -> TriageResult:
        """Mock path — keyword matching, no API call"""

        start = time.time()
        logs_lower = logs.lower()

        if any(k in logs_lower for k in ["assertionerror", "failed:", "not equal", "expected"]):
            category      = FailureCategory.TEST_FAILURE
            severity      = Severity.HIGH
            root_cause    = "Unit test assertions failing — logic error in recent commit"
            suggested_fix = "Review the failing test and trace back to the changed function"
            confidence    = 0.88

        elif any(k in logs_lower for k in ["no space", "enospc", "disk", "memory", "oom"]):
            category      = FailureCategory.INFRA_FAILURE
            severity      = Severity.CRITICAL
            root_cause    = "Build server ran out of disk space or memory"
            suggested_fix = "Clear Docker cache with 'docker system prune' and retry"
            confidence    = 0.95

        elif any(k in logs_lower for k in ["timeout", "timed out", "deadline exceeded"]):
            category      = FailureCategory.TIMEOUT
            severity      = Severity.MEDIUM
            root_cause    = "Pipeline step exceeded maximum allowed execution time"
            suggested_fix = "Increase timeout threshold or optimize the slow step"
            confidence    = 0.91

        elif any(k in logs_lower for k in ["modulenotfounderror", "importerror", "package", "dependency"]):
            category      = FailureCategory.DEPENDENCY
            severity      = Severity.HIGH
            root_cause    = "Missing or incompatible dependency in the environment"
            suggested_fix = "Run pip install -r requirements.txt and verify package versions"
            confidence    = 0.87

        elif any(k in logs_lower for k in ["env", "config", "variable", "not found", "missing"]):
            category      = FailureCategory.CONFIG_ERROR
            severity      = Severity.HIGH
            root_cause    = "Required environment variable or config value is missing"
            suggested_fix = "Check .env file and ensure all required variables are set"
            confidence    = 0.83

        elif any(k in logs_lower for k in ["intermittent", "flaky", "sometimes", "random"]):
            category      = FailureCategory.FLAKY_TEST
            severity      = Severity.LOW
            root_cause    = "Test is non-deterministic and fails intermittently"
            suggested_fix = "Add retry logic or fix the test's async timing issue"
            confidence    = 0.79

        else:
            category      = FailureCategory.UNKNOWN
            severity      = Severity.MEDIUM
            root_cause    = "Could not determine root cause from available logs"
            suggested_fix = "Review full logs manually and check recent commits"
            confidence    = 0.40

        # Simulate realistic AI response time
        time.sleep(random.uniform(0.15, 0.30))
        triage_time_ms = (time.time() - start) * 1000

        return TriageResult(
            pipeline_id    = pipeline_id,
            category       = category,
            severity       = severity,
            root_cause     = root_cause,
            suggested_fix  = suggested_fix,
            confidence     = confidence,
            triage_time_ms = round(triage_time_ms, 2)
        )


# Singleton
triage_service = TriageService()