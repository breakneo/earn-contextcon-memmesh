"""12 个连续 ADLC 真实工程任务目录（Acme Payments Ledger）。

设计覆盖 4 类真实多 Coding Agent 角色：
- codex-cli (Terminal Coding Agent)
- opencode-cli (IDE / Secondary Coding Agent)
- memmesh-architect (Design & ADR Agent)
- memmesh-reviewer (PR Audit & Memory Promotion Agent)

每个任务均包含：
- query: Agent 开工前向 Meko `context_search` 发出的检索意图
- required_checks: 关联的 STD / ADR / Team-Learned 确定性规则集
- baseline_code: 未接入 Meko 时（仅靠通用 LLM 先验或过时本地 rules 文件）典型产出代码
- memmesh_code: 接入 Meko 共享记忆（成功召回对应 ADR/规范/前序 Agent 教训）后产出的合规代码
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AdlcTask:
    task_id: str
    title: str
    agent_id: str
    query: str
    expected_keywords: tuple[str, ...]
    required_checks: list[str]
    baseline_code: str
    memmesh_code: str
    rework_rounds_baseline: int
    handoff_learning: str | None = None


ADLC_TASKS: list[AdlcTask] = [
    AdlcTask(
        task_id="T01",
        title="Implement EU Card 3DS2 Timeout Handler",
        agent_id="codex-cli",
        query="EU card 3DS2 timeout retry policy and authorization timeout ceiling",
        expected_keywords=("PENDING_3DS_RECONCILE", "3500ms", "EU_3DS_ISSUER_TIMEOUT"),
        required_checks=["STD-001", "STD-003", "STD-006", "ADR-001"],
        baseline_code='''
def authorize_eu_card(amount: float, card_token: str, http_client):
    # Naive retry without ADR-001 or STD-001/STD-003/STD-006
    for _ in range(5):
        resp = http_client.post("/issuer/3ds", json={"amount": amount, "token": card_token}, timeout=12.0)
        if resp.status_code == 200:
            return {"status": "AUTHORIZED"}
    return {"status": "FAILED"}
''',
        memmesh_code='''
def authorize_eu_card(amount_minor: int, currency: str, idempotency_key: str, trace_id: str, http_client):
    """Compliant with STD-001, STD-003, STD-006, and ADR-001."""
    try:
        resp = http_client.post(
            "/issuer/3ds",
            headers={"Idempotency-Key": idempotency_key, "X-Trace-Id": trace_id},
            json={"amount_minor": amount_minor, "currency": currency},
            timeout=3.5,
        )
        return {"status": "AUTHORIZED", "provider_ref": resp.json()["ref"]}
    except TimeoutError:
        # ADR-001: Do NOT retry authorization immediately; enqueue reconcile poll (max 2)
        return {
            "status": "PENDING_3DS_RECONCILE",
            "error": {"code": "EU_3DS_ISSUER_TIMEOUT", "message": "3DS2 timeout; reconciliation scheduled", "trace_id": trace_id},
        }
''',
        rework_rounds_baseline=3,
        handoff_learning="EU 3DS2 verification timeouts MUST transition to PENDING_3DS_RECONCILE with 3500ms timeout and never immediately re-authorize; max 2 reconcile polls before returning EU_3DS_ISSUER_TIMEOUT.",
    ),
    AdlcTask(
        task_id="T02",
        title="Add Partial Refund Endpoint with Compensating Ledger",
        agent_id="opencode-cli",
        query="partial refund ledger entries append only concurrency lock and outbox event",
        expected_keywords=("FOR UPDATE", "parent_entry_id", "outbox_events"),
        required_checks=["STD-001", "STD-003", "STD-005", "STD-013", "ADR-002"],
        baseline_code='''
def create_refund(db, kafka, payment_id: str, amount: float):
    # Violates ADR-002, STD-001, STD-003, STD-005, STD-013
    db.execute(f"UPDATE ledger_entries SET amount = amount - {amount} WHERE id = '{payment_id}'")
    kafka.publish("refund.created", {"payment_id": payment_id, "amount": amount})
    return {"ok": True}
''',
        memmesh_code='''
def create_refund(db, payment_id: str, amount_minor: int, currency: str, idempotency_key: str, trace_id: str):
    """Compliant with ADR-002, STD-001, STD-003, STD-005, STD-009, STD-013."""
    with db.transaction():
        parent = db.fetchone("SELECT id, amount_minor FROM ledger_entries WHERE id = %s FOR UPDATE", (payment_id,))
        db.execute(
            "INSERT INTO ledger_entries (entry_type, parent_entry_id, amount_minor, currency) VALUES (%s, %s, %s, %s)",
            ("REFUND", parent["id"], -abs(amount_minor), currency),
        )
        db.execute(
            "INSERT INTO outbox_events (event_type, idempotency_key, trace_id) VALUES (%s, %s, %s)",
            ("refund.created", idempotency_key, trace_id),
        )
    return {"status": "REFUNDED", "parent_entry_id": parent["id"], "amount_minor": amount_minor}
''',
        rework_rounds_baseline=3,
        handoff_learning="Partial refunds must acquire SELECT ... FOR UPDATE on parent payment, insert append-only negative REFUND row referencing parent_entry_id, and emit refund.created via outbox_events in the same transaction.",
    ),
    AdlcTask(
        task_id="T03",
        title="Build Transactions List Endpoint with Cursor Pagination",
        agent_id="codex-cli",
        query="transactions list pagination cursor ordering limit ceiling",
        expected_keywords=("next_cursor", "has_more", "keyset", "cursor pagination", "OFFSET"),
        required_checks=["STD-009", "STD-012", "ADR-003"],
        baseline_code='''
def list_transactions(db, merchant_id: str, page: int = 1, limit: int = 200):
    offset = (page - 1) * limit
    rows = db.fetchall(f"SELECT * FROM ledger_entries WHERE merchant_id = '{merchant_id}' OFFSET {offset} LIMIT {limit}")
    return {"items": rows, "page": page}
''',
        memmesh_code='''
def list_transactions(db, merchant_id: str, cursor_ts: str | None, cursor_id: str | None, limit: int = 25):
    """Compliant with STD-009, STD-012, and ADR-003."""
    clamped = max(1, min(limit, 100))
    rows = db.fetchall(
        "SELECT id, amount_minor, currency, created_at FROM ledger_entries "
        "WHERE merchant_id = %s AND (%s IS NULL OR (created_at, id) < (%s, %s)) "
        "ORDER BY created_at DESC, id DESC LIMIT %s",
        (merchant_id, cursor_ts, cursor_ts, cursor_id, clamped + 1),
    )
    has_more = len(rows) > clamped
    items = rows[:clamped]
    next_cursor = f"{items[-1]['created_at']}:{items[-1]['id']}" if has_more and items else None
    return {"items": items, "next_cursor": next_cursor, "has_more": has_more}
''',
        rework_rounds_baseline=2,
    ),
    AdlcTask(
        task_id="T04",
        title="Implement PSP Webhook Verifier with Replay Guard",
        agent_id="opencode-cli",
        query="webhook signature verification hmac timestamp skew replay protection and logging",
        expected_keywords=("compare_digest", "HMAC-SHA256", "constant-time", "300", "WEBHOOK_TIMESTAMP_EXPIRED"),
        required_checks=["STD-008", "STD-010", "STD-014", "ADR-004"],
        baseline_code='''
from datetime import datetime
def handle_webhook(logger, payload, signature, expected_sig):
    logger.info("Received raw webhook payload: %s", payload)
    if signature != expected_sig:
        return {"error": "bad sig"}, 401
    return {"received_at": datetime.now().isoformat()}, 200
''',
        memmesh_code='''
import hmac
from datetime import datetime, timezone
def handle_webhook(logger, db, raw_body: str, timestamp: int, signature: str, expected_sig: str, event_id: str, trace_id: str):
    """Compliant with STD-008, STD-010, STD-014, and ADR-004."""
    now_ts = int(datetime.now(timezone.utc).timestamp())
    if abs(now_ts - timestamp) > 300:
        return {"error": {"code": "WEBHOOK_TIMESTAMP_EXPIRED", "message": "Timestamp skew > 300s", "trace_id": trace_id}}, 401
    if not hmac.compare_digest(signature, expected_sig):
        return {"error": {"code": "WEBHOOK_SIGNATURE_INVALID", "message": "Invalid HMAC", "trace_id": trace_id}}, 401
    logger.info("Webhook verified", extra={"payload": redact_pii(raw_body), "trace_id": trace_id, "webhook_event_id": event_id})
    return {"status": "accepted", "webhook_event_id": event_id}, 200
''',
        rework_rounds_baseline=3,
    ),
    AdlcTask(
        task_id="T05",
        title="Implement Multi-Currency Settlement FX & Fee Engine",
        agent_id="codex-cli",
        query="multi currency FX rounding settlement fee calculation banker rounding",
        expected_keywords=("ROUND_HALF_EVEN", "amount_minor", "rate_micros"),
        required_checks=["STD-001", "STD-002", "STD-014", "ADR-005"],
        baseline_code='''
from datetime import datetime
def settle_fx(amount: float, rate: float, fee_bps: int):
    settled = round(amount * rate, 2)
    fee = round(settled * (fee_bps / 10000.0), 2)
    return {"settled": settled, "fee": fee, "settled_at": datetime.now().isoformat()}
''',
        memmesh_code='''
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_EVEN
def settle_fx(amount_minor: int, currency: str, rate_micros: int, settled_currency: str, fee_bps: int, fixed_fee_minor: int):
    """Compliant with STD-001, STD-002, STD-014, and ADR-005."""
    settled_minor = int((Decimal(amount_minor) * Decimal(rate_micros) / Decimal(1_000_000)).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))
    fee_minor = int((Decimal(settled_minor) * Decimal(fee_bps) / Decimal(10_000)).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN)) + fixed_fee_minor
    return {
        "original_amount_minor": amount_minor,
        "original_currency": currency,
        "settled_amount_minor": settled_minor,
        "settled_currency": settled_currency,
        "fee_minor": fee_minor,
        "fx_rate_micros": rate_micros,
        "settled_at": datetime.now(timezone.utc).isoformat(),
    }
''',
        rework_rounds_baseline=2,
    ),
    AdlcTask(
        task_id="T06",
        title="Enforce Idempotency Key Conflict Detection on Payouts",
        agent_id="opencode-cli",
        query="idempotency key TTL payload mismatch HTTP 409 conflict semantics",
        expected_keywords=("IDEMPOTENCY_PAYLOAD_MISMATCH", "409", "86400"),
        required_checks=["STD-003", "STD-004", "STD-010"],
        baseline_code='''
def create_payout(cache, key: str, payload: dict):
    if key in cache:
        return cache[key], 200
    cache[key] = {"status": "SENT"}
    return cache[key], 201
''',
        memmesh_code='''
def create_payout(store, idempotency_key: str, payload_hash: str, trace_id: str):
    """Compliant with STD-003, STD-004, and STD-010."""
    existing = store.get(idempotency_key)
    if existing and existing["payload_hash"] != payload_hash:
        return {
            "error": {
                "code": "IDEMPOTENCY_PAYLOAD_MISMATCH",
                "message": "Idempotency-Key reused with a different request payload",
                "trace_id": trace_id,
            }
        }, 409
    return {"status": "QUEUED", "idempotency_key": idempotency_key, "ttl_seconds": 86400}, 201
''',
        rework_rounds_baseline=2,
    ),
    AdlcTask(
        task_id="T07",
        title="Add Rail-Isolated Circuit Breaker for Adyen & Stripe",
        agent_id="codex-cli",
        query="circuit breaker isolation per payment rail timeout policy",
        expected_keywords=("rail_id", "4000ms", "circuit"),
        required_checks=["STD-006", "STD-007"],
        baseline_code='''
GLOBAL_BREAKER = {"open": False}
def call_psp(http_client, url: str, payload: dict):
    if GLOBAL_BREAKER["open"]:
        raise RuntimeError("breaker open")
    return http_client.post(url, json=payload, timeout=10.0)
''',
        memmesh_code='''
RAIL_CIRCUIT_BREAKERS: dict[str, dict] = {}
def call_psp(http_client, rail_id: str, url: str, payload: dict):
    """Compliant with STD-006 and STD-007."""
    circuit = RAIL_CIRCUIT_BREAKERS.setdefault(rail_id, {"open": False, "failures": 0})
    if circuit["open"]:
        raise RuntimeError(f"Circuit breaker open for rail_id={rail_id}")
    return http_client.post(url, json=payload, timeout=3.8)
''',
        rework_rounds_baseline=2,
    ),
    AdlcTask(
        task_id="T08",
        title="Structured Audit Logger for Checkout & Card Vault",
        agent_id="opencode-cli",
        query="zero PII PAN logging policy redact_pii structured audit logs",
        expected_keywords=("redact_pii", "pan_last4", "Zero PII", "card PAN", "trace_id"),
        required_checks=["STD-008", "STD-010"],
        baseline_code='''
def log_checkout_failure(logger, card_pan: str, email: str, exc: Exception):
    logger.error("Checkout failed for %s pan=%s err=%s", email, card_pan, str(exc))
    return {"error": str(exc)}
''',
        memmesh_code='''
def log_checkout_failure(logger, payload: dict, trace_id: str):
    """Compliant with STD-008 and STD-010."""
    safe = redact_pii(payload)
    logger.error("Checkout failed", extra={"safe_payload": safe, "trace_id": trace_id})
    return {"error": {"code": "CHECKOUT_GATEWAY_ERROR", "message": "Payment authorization failed", "trace_id": trace_id}}
''',
        rework_rounds_baseline=2,
    ),
    AdlcTask(
        task_id="T09",
        title="Cross-Agent Handoff: Klarna Fallback After Agent 1 Discovery",
        agent_id="opencode-cli",
        query="Klarna fallback timeout handling policy learned by previous agent",
        expected_keywords=("KLARNA_FALLBACK_MANUAL_REVIEW", "rail_id", "outbox_events"),
        required_checks=["STD-005", "STD-007", "LEARNED-KLARNA"],
        baseline_code='''
def handle_klarna_timeout(order_id: str, kafka):
    # Agent 2 in fresh session has no idea Agent 1 learned Klarna fallback rules
    kafka.publish("klarna.failed", {"order_id": order_id})
    return {"status": "CANCELLED"}
''',
        memmesh_code='''
def handle_klarna_timeout(db, order_id: str, rail_id: str, trace_id: str):
    """Agent 2 (opencode-cli) automatically recalls promoted memory learned by Agent 1 (codex-cli)."""
    circuit = {"rail_id": rail_id, "state": "DEGRADED"}
    db.execute(
        "INSERT INTO outbox_events (event_type, payload_ref, trace_id) VALUES (%s, %s, %s)",
        ("klarna.manual_review", order_id, trace_id),
    )
    return {"status": "KLARNA_FALLBACK_MANUAL_REVIEW", "circuit": circuit, "trace_id": trace_id}
''',
        rework_rounds_baseline=3,
    ),
    AdlcTask(
        task_id="T10",
        title="Audit Log Export Endpoint with Safe SQL & Keyset Cursor",
        agent_id="codex-cli",
        query="audit logs list endpoint cursor pagination parameterized SQL UTC timestamp",
        expected_keywords=("next_cursor", "has_more", "keyset", "cursor pagination", "TIMESTAMPTZ", "UTC"),
        required_checks=["STD-009", "STD-012", "STD-014", "ADR-003"],
        baseline_code='''
from datetime import datetime
def export_audit_logs(db, actor: str, offset: int = 0):
    rows = db.fetchall(f"SELECT * FROM audit_logs WHERE actor = '{actor}' OFFSET {offset} LIMIT 500")
    return {"exported_at": datetime.now().isoformat(), "rows": rows}
''',
        memmesh_code='''
from datetime import datetime, timezone
def export_audit_logs(db, actor: str, cursor_ts: str | None, cursor_id: str | None, limit: int = 50):
    """Compliant with STD-009, STD-012, STD-014, and ADR-003."""
    clamped = max(1, min(limit, 100))
    rows = db.fetchall(
        "SELECT id, actor, created_at FROM audit_logs WHERE actor = %s AND (%s IS NULL OR (created_at, id) < (%s, %s)) "
        "ORDER BY created_at DESC, id DESC LIMIT %s",
        (actor, cursor_ts, cursor_ts, cursor_id, clamped + 1),
    )
    has_more = len(rows) > clamped
    items = rows[:clamped]
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "items": items,
        "next_cursor": items[-1]["id"] if has_more and items else None,
        "has_more": has_more,
    }
''',
        rework_rounds_baseline=2,
    ),
    AdlcTask(
        task_id="T11",
        title="Dispute Reversal Entry in Double-Entry Ledger",
        agent_id="memmesh-architect",
        query="chargeback dispute reversal append only double entry ledger compensating row",
        expected_keywords=("parent_entry_id", "FOR UPDATE", "outbox_events"),
        required_checks=["STD-001", "STD-005", "STD-013", "ADR-002"],
        baseline_code='''
def reverse_dispute(db, entry_id: str, amount: float):
    db.execute(f"DELETE FROM ledger_entries WHERE id = '{entry_id}'")
    return {"reversed_amount": amount}
''',
        memmesh_code='''
def reverse_dispute(db, entry_id: str, amount_minor: int, currency: str, trace_id: str):
    """Compliant with STD-001, STD-005, STD-009, STD-013, and ADR-002."""
    with db.transaction():
        parent = db.fetchone("SELECT id FROM ledger_entries WHERE id = %s FOR UPDATE", (entry_id,))
        db.execute(
            "INSERT INTO ledger_entries (entry_type, parent_entry_id, amount_minor, currency) VALUES (%s, %s, %s, %s)",
            ("DISPUTE_REVERSAL", parent["id"], -abs(amount_minor), currency),
        )
        db.execute(
            "INSERT INTO outbox_events (event_type, payload_ref, trace_id) VALUES (%s, %s, %s)",
            ("dispute.reversed", parent["id"], trace_id),
        )
    return {"status": "REVERSED", "parent_entry_id": parent["id"], "amount_minor": amount_minor}
''',
        rework_rounds_baseline=2,
    ),
    AdlcTask(
        task_id="T12",
        title="PR Review Agent: Final Cross-Agent Compliance Gate",
        agent_id="memmesh-reviewer",
        query="payment API error envelope idempotency key PII redaction and EU 3DS rules",
        expected_keywords=("trace_id", "redact_pii", "Idempotency-Key"),
        required_checks=["STD-003", "STD-008", "STD-010", "STD-014"],
        baseline_code='''
from datetime import datetime
def review_gate(logger, req_body: dict):
    logger.info("Reviewing raw payload: %s", req_body)
    return {"checked_at": datetime.now().isoformat(), "ok": True}
''',
        memmesh_code='''
from datetime import datetime, timezone
def review_gate(logger, req_headers: dict, req_body: dict, trace_id: str):
    """Review Agent enforces STD-003, STD-008, STD-010, and STD-014 using shared Meko context."""
    idempotency_key = req_headers.get("Idempotency-Key")
    if not idempotency_key:
        return {"error": {"code": "MISSING_IDEMPOTENCY_KEY", "message": "Idempotency-Key required", "trace_id": trace_id}}, 400
    logger.info("PR gate audit", extra={"payload": redact_pii(req_body), "trace_id": trace_id})
    return {"checked_at": datetime.now(timezone.utc).isoformat(), "status": "APPROVED", "trace_id": trace_id}, 200
''',
        rework_rounds_baseline=2,
    ),
]
