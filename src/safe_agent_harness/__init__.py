"""safe-agent-harness: a safe, secure, observable harness for LLM agents.

Agent = Model + Harness. The model proposes; the harness decides.
"""

from .approvers import (ApprovalRequest, allow_all, cli_approver, deny_all,
                        policy_approver)
from .audit import AuditReport, Finding
from .core import (ENV_VAR, KILL_SWITCH_ENV, Budget, BudgetExceeded, CircuitBreaker, Correction,
                   CostBudget, FailureLog, Harness, Lessons, MemorySink, NotExecuted, Risk,
                   RateLimiter, RunResult, SessionMemory, Stalled, Tool, ToolRegistry,
                   ToolResult, Tracer, TransientError, Verdict, call_with_retry, current_env,
                   finished_calls, tool)
from .evals import (EvalCase, EvalReport, Judge, compare_evals, draft_cases_from_failures,
                    judge_agreement, process_report, run_evals, stratified_sample)
from .guards import (EgressDenied, OutputRejected, OutputValidator, check_url, redact,
                     scan_injection, wrap_tool_output)
from .memory import Conflict, MemoryStore, MemoryStoreError, PermissionDenied, TaskRecord
from .models import AnthropicClient, FakeModel, ModelRefused, OllamaClient, OpenAIClient
from .sandbox import run_in_sandbox
from .routing import RouteMemory, ladder
from .viz import (FileSink, LiveView, live, live_switch, save_settings, set_live, settings,
                  step_check, wire)

__version__ = "0.7.0"

__all__ = [
    "Harness", "Tool", "ToolRegistry", "tool", "Risk",
    "Budget", "CostBudget", "BudgetExceeded", "RateLimiter", "KILL_SWITCH_ENV",
    "SessionMemory", "Tracer", "MemorySink", "FailureLog",
    "TransientError", "NotExecuted", "Stalled", "call_with_retry",
    "ToolResult", "Verdict", "ApprovalRequest", "finished_calls",
    "run_in_sandbox",
    "deny_all", "allow_all", "cli_approver", "policy_approver",
    "OutputValidator", "OutputRejected", "redact", "scan_injection", "wrap_tool_output",
    "AnthropicClient", "FakeModel", "ModelRefused", "OllamaClient", "OpenAIClient",
    "RunResult",
    "MemoryStore", "TaskRecord", "Conflict", "PermissionDenied", "MemoryStoreError",
    "EvalCase", "EvalReport", "run_evals", "compare_evals", "judge_agreement", "stratified_sample", "draft_cases_from_failures",
    "LiveView", "FileSink", "live", "live_switch", "set_live", "step_check", "wire", "settings", "save_settings", "ladder", "RouteMemory",
    "ENV_VAR", "current_env", "CircuitBreaker", "Correction", "Lessons",
    "Judge", "process_report", "EgressDenied", "check_url",
    "AuditReport", "Finding",
    "__version__",
]
