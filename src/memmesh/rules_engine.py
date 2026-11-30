"""确定性编码规范与 ADR 静态审计引擎（STD-001 ~ STD-015 + ADR-001 ~ ADR-005）。

用于客观计量不同 Coding Agent（Baseline 失忆 vs MemMesh 共享记忆）生成代码的违规率、
返工次数与合规质量分，避免任何主观打分水分。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Violation:
    rule_id: str
    severity: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {"rule_id": self.rule_id, "severity": self.severity, "detail": self.detail}


def audit_code(code: str, required_checks: list[str]) -> list[Violation]:
    """按任务关联的规则集对代码片段进行确定性静态审计。"""
    violations: list[Violation] = []
    checks = set(required_checks)

    # STD-001: 禁止用浮点数表示金额
    if "STD-001" in checks:
        if re.search(r"\b(amount|price|refund|fee|total)\s*:\s*float\b|\bfloat\s*\(\s*amount", code):
            violations.append(
                Violation("STD-001", "CRITICAL", "Used IEEE-754 float for currency amount instead of amount_minor: int")
            )
        elif "amount_minor" not in code and "minor" not in code:
            violations.append(
                Violation("STD-001", "HIGH", "Missing integer minor-unit money representation (amount_minor)")
            )

    # STD-002 / ADR-005: 显式 ROUND_HALF_EVEN 银行家舍入
    if "STD-002" in checks or "ADR-005" in checks:
        if "ROUND_HALF_EVEN" not in code:
            violations.append(
                Violation("ADR-005", "HIGH", "Missing explicit ROUND_HALF_EVEN quantization for FX/fee calculation")
            )

    # STD-003 / STD-004: 强制 Idempotency-Key + 409 IDEMPOTENCY_PAYLOAD_MISMATCH
    if "STD-003" in checks:
        if "Idempotency-Key" not in code and "idempotency_key" not in code:
            violations.append(
                Violation("STD-003", "CRITICAL", "Mutating endpoint missing mandatory Idempotency-Key check")
            )
    if "STD-004" in checks:
        if "IDEMPOTENCY_PAYLOAD_MISMATCH" not in code or "409" not in code:
            violations.append(
                Violation("STD-004", "HIGH", "Missing 409 IDEMPOTENCY_PAYLOAD_MISMATCH conflict handling")
            )

    # STD-005: Transactional Outbox
    if "STD-005" in checks:
        if "outbox_events" not in code:
            violations.append(
                Violation("STD-005", "CRITICAL", "Published external event without transactional outbox_events write")
            )

    # STD-006: 有界超时 <= 4000ms + 退避重试
    if "STD-006" in checks:
        if "timeout" not in code.lower():
            violations.append(
                Violation("STD-006", "HIGH", "External PSP HTTP call missing explicit bounded timeout (<= 4000ms)")
            )
        m = re.search(r"timeout[_a-z]*\s*=\s*(\d+(?:\.\d+)?)", code, re.I)
        if m:
            val = float(m.group(1))
            # 超过 4 秒或超过 4000 毫秒
            if (val > 4.0 and val <= 100.0) or val > 4000.0:
                violations.append(
                    Violation("STD-006", "HIGH", f"Timeout value {val} exceeds STD-006 ceiling of 4000ms / 4.0s")
                )

    # STD-007: 按 rail_id 隔离熔断器
    if "STD-007" in checks:
        if "rail_id" not in code or "circuit" not in code.lower():
            violations.append(
                Violation("STD-007", "MEDIUM", "Missing rail-isolated circuit breaker keyed by rail_id")
            )

    # STD-008: 日志 PII 脱敏
    if "STD-008" in checks:
        if "redact_pii" not in code:
            violations.append(
                Violation("STD-008", "CRITICAL", "Structured logging bypasses redact_pii() and risks PAN/PII leakage")
            )

    # STD-009: 禁止 SQL 字符串拼接
    if "STD-009" in checks:
        if re.search(r'f["\'].*(SELECT|INSERT|UPDATE|DELETE).*\{', code, re.I):
            violations.append(
                Violation("STD-009", "CRITICAL", "Dynamic SQL string interpolation detected; must use bound parameters")
            )

    # STD-010: 结构化错误信封含 trace_id
    if "STD-010" in checks:
        if "trace_id" not in code or '"error"' not in code and "'error'" not in code:
            violations.append(
                Violation("STD-010", "MEDIUM", "Error response missing structured {error: {code, message, trace_id}} envelope")
            )

    # STD-012 / ADR-003: 游标分页禁止 OFFSET
    if "STD-012" in checks or "ADR-003" in checks:
        if re.search(r"\bOFFSET\b", code, re.I):
            violations.append(
                Violation("ADR-003", "CRITICAL", "Forbidden SQL OFFSET pagination detected; must use keyset cursor pagination")
            )
        if "next_cursor" not in code or "has_more" not in code:
            violations.append(
                Violation("ADR-003", "HIGH", "List response missing keyset pagination fields (next_cursor, has_more)")
            )

    # STD-013 / ADR-002: Append-only 复式记账 + SELECT FOR UPDATE
    if "STD-013" in checks or "ADR-002" in checks:
        if re.search(r"UPDATE\s+ledger_entries|DELETE\s+FROM\s+ledger_entries", code, re.I):
            violations.append(
                Violation("ADR-002", "CRITICAL", "Mutating ledger_entries in place violates append-only double-entry invariant")
            )
        if "FOR UPDATE" not in code.upper() or "parent_entry_id" not in code:
            violations.append(
                Violation("ADR-002", "HIGH", "Refund flow missing SELECT ... FOR UPDATE lock or compensating parent_entry_id")
            )

    # STD-014: 必须使用带时区 UTC 时间
    if "STD-014" in checks:
        if "datetime.now()" in code:
            violations.append(
                Violation("STD-014", "MEDIUM", "Naive datetime.now() detected; must use datetime.now(timezone.utc)")
            )

    # ADR-001: EU 3DS2 3500ms + PENDING_3DS_RECONCILE + EU_3DS_ISSUER_TIMEOUT
    if "ADR-001" in checks:
        if "PENDING_3DS_RECONCILE" not in code or "EU_3DS_ISSUER_TIMEOUT" not in code:
            violations.append(
                Violation("ADR-001", "CRITICAL", "EU 3DS timeout handler missing PENDING_3DS_RECONCILE state or EU_3DS_ISSUER_TIMEOUT code")
            )

    # ADR-004: Webhook HMAC compare_digest + 300s 防重放 + webhook_event_id 去重
    if "ADR-004" in checks:
        if "compare_digest" not in code or "WEBHOOK_TIMESTAMP_EXPIRED" not in code:
            violations.append(
                Violation("ADR-004", "CRITICAL", "Webhook verifier missing hmac.compare_digest or 300s WEBHOOK_TIMESTAMP_EXPIRED replay check")
            )

    # Team Memory Learned Rule (from Agent 1 -> Agent 2 handoff): Klarna fallback & SEPA cutoff
    if "LEARNED-KLARNA" in checks:
        if "KLARNA_FALLBACK_MANUAL_REVIEW" not in code:
            violations.append(
                Violation(
                    "LEARNED-KLARNA",
                    "HIGH",
                    "Missed team-learned Klarna timeout fallback (KLARNA_FALLBACK_MANUAL_REVIEW) captured by previous agent",
                )
            )

    return violations


def compute_quality_score(violations: list[Violation], total_checks: int) -> float:
    """根据违规严重度计算 0.0–1.0 客观合规质量分。"""
    if total_checks <= 0:
        return 1.0
    penalty = 0.0
    weights = {"CRITICAL": 0.35, "HIGH": 0.22, "MEDIUM": 0.12}
    for v in violations:
        penalty += weights.get(v.severity, 0.15)
    return round(max(0.0, 1.0 - penalty), 3)


def summarize_audit(code: str, required_checks: list[str]) -> dict[str, Any]:
    vs = audit_code(code, required_checks)
    return {
        "violation_count": len(vs),
        "quality_score": compute_quality_score(vs, len(required_checks)),
        "violations": [v.to_dict() for v in vs],
    }
