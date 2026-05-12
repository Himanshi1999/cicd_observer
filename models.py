from pydantic import BaseModel
from enum import Enum
from datetime import datetime

# What stage of the pipeline failed
class PipelineStage(str, Enum):
    INSTALL      = "install"
    TEST         = "test"
    BUILD        = "build"
    DEPLOY       = "deploy"
    INTEGRATION  = "integration"

# What happened to the pipeline
class PipelineStatus(str, Enum):
    STARTED  = "started"
    PASSED   = "passed"
    FAILED   = "failed"
    CANCELLED = "cancelled"

# What category of failure it is
class FailureCategory(str, Enum):
    TEST_FAILURE    = "test_failure"      # actual code is broken
    INFRA_FAILURE   = "infra_failure"     # server/network issue
    FLAKY_TEST      = "flaky_test"        # test is unreliable, not the code
    CONFIG_ERROR    = "config_error"      # misconfiguration
    DEPENDENCY      = "dependency"        # external package broke
    TIMEOUT         = "timeout"           # took too long
    UNKNOWN         = "unknown"           # couldn't classify

class Severity(str, Enum):
    LOW      = "low"       # non-blocking, can wait
    MEDIUM   = "medium"    # needs attention today
    HIGH     = "high"      # blocks the team
    CRITICAL = "critical"  # production is affected

# The event that CI/CD system sends to us
class PipelineEvent(BaseModel):
    pipeline_id:  str                    # unique ID for this pipeline run
    repo_name:    str                    # e.g. "stryker/device-firmware"
    branch:       str                    # e.g. "main", "feature/sensor-fix"
    stage:        PipelineStage          # which step failed
    status:       PipelineStatus         # what happened
    logs:         str                    # the raw failure logs
    triggered_by: str                    # which developer pushed
    timestamp:    datetime = None        # when it happened

    def __init__(self, **data):
        if 'timestamp' not in data or data['timestamp'] is None:
            data['timestamp'] = datetime.now()
        super().__init__(**data)

class TriageResult(BaseModel):
    pipeline_id:      str
    category:         FailureCategory
    severity:         Severity
    root_cause:       str              # one sentence summary
    suggested_fix:    str              # what to do about it
    confidence:       float            # 0.0 to 1.0, how sure is the AI
    triage_time_ms:   float            # how long did triage take