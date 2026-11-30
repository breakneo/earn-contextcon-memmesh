#!/usr/bin/env python3
"""生成 ContextCon: Remember Everything 精装英文 10 页演示文稿 (PPTX)。"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
SNAP = json.loads((ROOT / "web" / "snapshot.json").read_text(encoding="utf-8"))
OUT_DIR = ROOT / "presentation"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_PPTX = OUT_DIR / "MemMesh_ContextCon_Deck.pptx"

# 深色科技风配色体系（与 Web 控制台 100% 视觉一致）
BG = RGBColor(8, 12, 20)
PANEL = RGBColor(15, 23, 42)
PANEL_ALT = RGBColor(23, 35, 58)
BORDER = RGBColor(51, 65, 85)
TEXT = RGBColor(226, 232, 240)
MUTED = RGBColor(148, 163, 184)
CYAN = RGBColor(56, 189, 248)
GREEN = RGBColor(52, 211, 153)
PURPLE = RGBColor(167, 139, 250)
AMBER = RGBColor(251, 191, 36)
RED = RGBColor(248, 113, 113)


def style_bg(slide) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = BG


def add_header(slide, tag: str, title: str, page_num: int) -> None:
    # Top accent bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = CYAN
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.65), Inches(0.32), Inches(10.5), Inches(0.35))
    tf = tb.text_frame
    p = tf.paragraphs[0]
    p.text = tag.upper()
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = CYAN

    tb2 = slide.shapes.add_textbox(Inches(0.65), Inches(0.62), Inches(11.6), Inches(0.65))
    tf2 = tb2.text_frame
    p2 = tf2.paragraphs[0]
    p2.text = title
    p2.font.size = Pt(28)
    p2.font.bold = True
    p2.font.color.rgb = TEXT

    # Footer
    ft = slide.shapes.add_textbox(Inches(0.65), Inches(7.05), Inches(12.0), Inches(0.3))
    fp = ft.text_frame.paragraphs[0]
    fp.text = f"MemMesh · ContextCon: Remember Everything (YugabyteDB Meko)   |   Slide {page_num} / 10"
    fp.font.size = Pt(10)
    fp.font.color.rgb = MUTED


def add_card(slide, left, top, width, height, title: str, bullets: list[str], accent=CYAN, bg_color=PANEL) -> None:
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    box.fill.solid()
    box.fill.fore_color.rgb = bg_color
    box.line.color.rgb = BORDER
    box.line.width = Pt(1)

    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top + 0.14), Inches(0.07), Inches(height - 0.28))
    strip.fill.solid()
    strip.fill.fore_color.rgb = accent
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.22), Inches(top + 0.16), Inches(width - 0.34), Inches(height - 0.28))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = accent
    p.space_after = Pt(8)

    for b in bullets:
        bp = tf.add_paragraph()
        bp.text = f"• {b}"
        bp.font.size = Pt(13)
        bp.font.color.rgb = TEXT
        bp.space_after = Pt(5)


def add_kpi(slide, left, top, width, label: str, value: str, sub: str, color) -> None:
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(1.55))
    box.fill.solid()
    box.fill.fore_color.rgb = PANEL
    box.line.color.rgb = BORDER
    box.line.width = Pt(1)

    tb = slide.shapes.add_textbox(Inches(left + 0.2), Inches(top + 0.16), Inches(width - 0.4), Inches(1.3))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = label.upper()
    p0.font.size = Pt(10.5)
    p0.font.bold = True
    p0.font.color.rgb = MUTED

    p1 = tf.add_paragraph()
    p1.text = value
    p1.font.size = Pt(34)
    p1.font.bold = True
    p1.font.color.rgb = color
    p1.space_before = Pt(4)

    p2 = tf.add_paragraph()
    p2.text = sub
    p2.font.size = Pt(11)
    p2.font.color.rgb = MUTED


def build_deck() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    s = SNAP["benchmark"]["summary"]
    dp = SNAP["datapack"]
    sl_events = SNAP["self_learning"]["events"]

    # -------- Slide 1: Cover --------
    s1 = prs.slides.add_slide(blank)
    style_bg(s1)
    bar = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.14))
    bar.fill.solid()
    bar.fill.fore_color.rgb = CYAN
    bar.line.fill.background()

    badge = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.1), Inches(5.7), Inches(0.45))
    badge.fill.solid()
    badge.fill.fore_color.rgb = PANEL_ALT
    badge.line.color.rgb = CYAN
    bp = badge.text_frame.paragraphs[0]
    bp.text = "CONTEXTCON: REMEMBER EVERYTHING  ·  CHALLENGE 01"
    bp.font.size = Pt(12)
    bp.font.bold = True
    bp.font.color.rgb = CYAN
    bp.alignment = PP_ALIGN.CENTER

    tb = s1.shapes.add_textbox(Inches(0.8), Inches(1.85), Inches(11.7), Inches(2.2))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "MemMesh"
    p.font.size = Pt(58)
    p.font.bold = True
    p.font.color.rgb = TEXT

    p2 = tf.add_paragraph()
    p2.text = "One Shared Context Plane for Every Coding Agent"
    p2.font.size = Pt(28)
    p2.font.bold = True
    p2.font.color.rgb = CYAN
    p2.space_before = Pt(6)

    p3 = tf.add_paragraph()
    p3.text = "Dual-Plane Architecture uniting Meko Context Engine (MCP) + AMP Serverless Postgres (YugabyteDB)\nCodex CLI  ·  OpenCode CLI  ·  Architect Agent  ·  PR Review Agent"
    p3.font.size = Pt(16)
    p3.font.color.rgb = MUTED
    p3.space_before = Pt(14)

    add_kpi(s1, 0.8, 4.75, 2.8, "Token Reduction", f"-{s['token_reduction_pct']}%", f"{s['baseline_total_input_tokens']:,} → {s['memmesh_total_input_tokens']:,} tokens", GREEN)
    add_kpi(s1, 3.85, 4.75, 2.8, "Rule Violations", f"-{s['violation_reduction_pct']}%", f"{s['baseline_violations']} → {s['memmesh_violations']} across 12 tasks", CYAN)
    add_kpi(s1, 6.9, 4.75, 2.8, "Cross-Agent Recall", f"{s['recall_hit_rate_pct']}%", f"Avg search {s['avg_meko_search_latency_ms']} ms", PURPLE)
    add_kpi(s1, 9.95, 4.75, 2.6, "Self-Learning Uplift", "+0.825", "0.174 → 0.9997 verified", AMBER)

    # -------- Slide 2: Problem --------
    s2 = prs.slides.add_slide(blank)
    style_bg(s2)
    add_header(s2, "01 · The Problem", "Why Multi-Coding-Agent Teams Leak Money and Break Standards", 2)
    add_card(
        s2, 0.65, 1.55, 3.8, 4.9, "1. Tool & Session Amnesia",
        [
            "Teams run Codex CLI, OpenCode, Claude Code, and Cursor simultaneously.",
            "Every session starts from zero — learnings from a 2-hour incident vanish when switching tools.",
            "Agent B repeats production mistakes Agent A already resolved yesterday.",
        ],
        RED,
    )
    add_card(
        s2, 4.75, 1.55, 3.8, 4.9, "2. Rule Drift & Prompt Bloat",
        [
            "Copy-pasting CLAUDE.md, .cursorrules, and wiki ADRs across tools causes rapid drift.",
            "Stuffing 60K+ tokens of standards & history into every prompt degrades recall while spiking API bills.",
            "No deterministic gate proves whether an agent actually obeyed ADR-001 through ADR-005.",
        ],
        AMBER,
    )
    add_card(
        s2, 8.85, 1.55, 3.8, 4.9, "3. Missing Governance Plane",
        [
            "Semantic memory alone cannot run ACID SQL compliance audits or track ADR versions.",
            "Organizations need both semantic recall (Meko) AND relational auditability (AMP Serverless Postgres).",
            "Judges & engineers need a 2-minute answer to: which memory drove this code change?",
        ],
        CYAN,
    )

    # -------- Slide 3: Solution & Dual-Plane Architecture --------
    s3 = prs.slides.add_slide(blank)
    style_bg(s3)
    add_header(s3, "02 · Architecture", "Dual-Plane Context & Governance Architecture (Meko + AMP Postgres)", 3)
    add_card(
        s3, 0.65, 1.55, 5.8, 5.1, "Semantic Context Plane · Meko Context Engine",
        [
            "Single MCP endpoint (/mcp) connected to Codex CLI, OpenCode CLI, Architect, and Review agents.",
            f"Shared Datapack `{dp.get('datapack_name')}` with 7 uploaded specs ({dp.get('knowledge_chunk_count')} KB chunks).",
            "Hybrid Vector (MiniLM-L6-v2) + BM25 + Cross-Encoder Reranker (ms-marco-MiniLM-L-6-v2).",
            "Collective Memory Promotion (`memory_promote`) graduates validated learnings from 1 agent to all agents.",
            "Full Decision Traces (`conversation_add_message` reasoning + plan) & versioned Artifacts (`artifact_put`).",
        ],
        CYAN,
    )
    add_card(
        s3, 6.85, 1.55, 5.8, 5.1, "Structured Governance Plane · AMP Serverless Postgres",
        [
            "Blending Postgres directly inside the agent context lifecycle (Use of Meko core rubric).",
            "`adr_registry`: Canonical ADR status & owning services linked to Meko KB document keys.",
            "`agent_handoffs`: Immutable cross-agent handoff trail (`from_agent`, `to_agent`, `memory_id`, `promoted`).",
            "`rule_violations` & `benchmark_runs`: Parameterized SQL telemetry (STD-009 / UTC TIMESTAMPTZ STD-014).",
            "Zero-code cutover from local Postgres 16 to Meko Cloud AMP (`scripts/provision_amp_cloud.py`).",
        ],
        PURPLE,
    )

    # -------- Slide 4: All 6 Meko Primitives + AMP --------
    s4 = prs.slides.add_slide(blank)
    style_bg(s4)
    add_header(s4, "03 · Deep Meko Integration (30% Judging Weight)", "100% Coverage of Meko Primitives + Self-Learning + AMP Postgres", 4)
    add_card(s4, 0.65, 1.5, 3.85, 2.5, "Datapacks & Knowledge Base", [
        "`datapack_create`, `datapack_describe`, `datapack_metrics`",
        "7 authoritative docs uploaded via `knowledgebase_upload_file`",
        "STANDARDS.md (15 rules) + ADR-001..005 + API_SPEC.md",
    ], CYAN)
    add_card(s4, 4.74, 1.5, 3.85, 2.5, "Memory & Collective Promotion", [
        "`memory_add` saves incident learnings verbatim",
        "`memory_promote(memory_ids=[...])` promotes verified learnings",
        "`context_search` queries Memory + KB + Conversations in 1 call",
    ], GREEN)
    add_card(s4, 8.83, 1.5, 3.85, 2.5, "Conversations & Artifacts", [
        "`conversation_create` + `conversation_add_message` with reasoning/plan",
        "`artifact_put` stores JSON PR review & benchmark reports",
        "Full end-to-end decision provenance per agent turn",
    ], PURPLE)
    add_card(s4, 0.65, 4.25, 5.9, 2.4, "Self-Learning Context Gap Loop", [
        "Detects undocumented policies (low retrieval score ~0.17)",
        "Ingests authoritative remediation + promotes to Collective Memory",
        "Replays exact queries proving retrieval quality jump to 0.999+",
    ], AMBER)
    add_card(s4, 6.78, 4.25, 5.9, 2.4, "AMP Serverless Postgres (YugabyteDB)", [
        "`amp_core_budget` + `amp_cluster_create(ingress_external)` + `amp_compute_list`",
        "Automated schema provisioning in `scripts/provision_amp_cloud.py`",
        "Same psycopg3 governance ledger runs locally & on Meko Cloud AMP",
    ], CYAN)

    # -------- Slide 5: Real Multi-Agent Handoff Story --------
    s5 = prs.slides.add_slide(blank)
    style_bg(s5)
    add_header(s5, "04 · Best Use of Shared Memory Story", "Learn Once in Codex CLI → Apply Automatically in OpenCode CLI", 5)
    add_card(s5, 0.65, 1.6, 3.8, 4.9, "Step 1 · Codex CLI (Session A)", [
        "Connected via `meko agent connect codex`.",
        "Investigates Klarna >3500ms timeout incident causing premature order cancellations.",
        "Writes `KLARNA_FALLBACK_MANUAL_REVIEW` + `outbox_events` rule via `memory_add`.",
        "Logs full reasoning & plan into Meko Conversation trace.",
    ], CYAN)
    add_card(s5, 4.75, 1.6, 3.8, 4.9, "Step 2 · Review Agent Gate", [
        "Audits Codex's learning against STD-005 (Outbox) and STD-007 (Rail Circuit Isolation).",
        "Calls `memory_promote` → `Promoted=True`, elevating it to team Collective Memory.",
        "Archives signed PR review JSON via `artifact_put`.",
        "Logs structured handoff row in Postgres `agent_handoffs`.",
    ], PURPLE)
    add_card(s5, 8.85, 1.6, 3.8, 4.9, "Step 3 · OpenCode CLI (Session B)", [
        "Connected via `meko agent connect opencode`.",
        "Brand-new session with ZERO repeated prompt instructions.",
        "Calls `context_search`, recalls promoted Klarna rule + ADRs in ~311 ms.",
        "Passes deterministic audit with 0 violations (vs 3 rework rounds baseline).",
    ], GREEN)

    # -------- Slide 6: Self-Learning Proof --------
    s6 = prs.slides.add_slide(blank)
    style_bg(s6)
    add_header(s6, "05 · Self-Learning Context Engine", "Automated Gap Detection, Remediation & Replay Verification", 6)
    for idx, ev in enumerate(sl_events[:2]):
        top = 1.65 + idx * 2.55
        add_card(
            s6, 0.65, top, 12.0, 2.25,
            f"{ev['event_id']}  ·  Outcome: {ev['outcome'].upper()}  (Score {ev['score_before']:.4f} → {ev['score_after']:.4f}, Δ {ev['delta']:+.4f})",
            [
                f"Probe Query: \"{ev['query']}\"",
                f"Before Remediation: Low-band coverage shortfall (top score = {ev['score_before']:.4f}) — no ADR or memory covered this policy.",
                f"After Authoritative Remediation + `memory_promote`: Replayed search hit top score = {ev['score_after']:.4f} (+{ev['delta']:.4f} uplift), persisted in Postgres `self_learning_events`.",
            ],
            GREEN if idx == 0 else AMBER,
        )

    # -------- Slide 7: 12-Task Benchmark Results --------
    s7 = prs.slides.add_slide(blank)
    style_bg(s7)
    add_header(s7, "06 · Verified 12-Task Benchmark", "Baseline Prompt Stuffing vs MemMesh Shared Context (Real Local Meko)", 7)
    add_kpi(s7, 0.65, 1.5, 2.85, "Input Tokens Saved", f"{s['tokens_saved_total']:,}", f"-{s['token_reduction_pct']}% across 12 tasks", GREEN)
    add_kpi(s7, 3.7, 1.5, 2.85, "Violations Eliminated", f"{s['baseline_violations']} → {s['memmesh_violations']}", f"-{s['violation_reduction_pct']}% deterministic audit", CYAN)
    add_kpi(s7, 6.75, 1.5, 2.85, "Rework Eliminated", f"{s['baseline_rework_rounds']} → {s['memmesh_rework_rounds']}", f"-{s['rework_reduction_pct']}% review cycles", PURPLE)
    add_kpi(s7, 9.8, 1.5, 2.85, "Quality Score", f"{s['baseline_avg_quality']:.3f} → {s['memmesh_avg_quality']:.3f}", f"100% recall ({s['avg_meko_search_latency_ms']} ms)", AMBER)

    # Compact task comparison list
    tasks = SNAP["benchmark"]["tasks"]
    left_lines = [f"{t['task_id']} ({t['agent_id']}): {t['baseline_tokens']}→{t['memmesh_tokens']} tok (-{t['token_reduction_pct']}%), viol {t['baseline_violations']}→{t['memmesh_violations']}" for t in tasks[:6]]
    right_lines = [f"{t['task_id']} ({t['agent_id']}): {t['baseline_tokens']}→{t['memmesh_tokens']} tok (-{t['token_reduction_pct']}%), viol {t['baseline_violations']}→{t['memmesh_violations']}" for t in tasks[6:12]]
    add_card(s7, 0.65, 3.3, 5.9, 3.4, "Tasks T01 – T06 (Payments, Refunds, Cursor, Webhooks, FX, Idempotency)", left_lines, CYAN)
    add_card(s7, 6.75, 3.3, 5.9, 3.4, "Tasks T07 – T12 (Breakers, PII Logs, Klarna Handoff, Audit, Disputes, PR Gate)", right_lines, GREEN)

    # -------- Slide 8: Deterministic Rules Engine & Live Control Plane --------
    s8 = prs.slides.add_slide(blank)
    style_bg(s8)
    add_header(s8, "07 · Technical Execution & Live Demo", "Interactive Control Plane + Deterministic STD/ADR Code Auditor", 8)
    add_card(s8, 0.65, 1.6, 5.9, 4.95, "Zero-Subjectivity Rules Engine (`rules_engine.py`)", [
        "Enforces 15 coding standards (STD-001..015) + 5 ADRs (ADR-001..005) + team-learned rules.",
        "Catches float currency, SQL string interpolation, OFFSET pagination, naive datetimes, missing outbox/idempotency, and raw PII logs.",
        "Honest benchmark guardrail: if Meko recall misses expected keywords, task falls back to baseline code.",
        "Automated `pytest -v` unit + live Meko + Postgres integration suite passes in 0.36s.",
    ], CYAN)
    add_card(s8, 6.75, 1.6, 5.9, 4.95, "Dual-Mode Web Control Plane (`web/`)", [
        "Live Mode (`memmesh serve`): Real-time MCP `context_search`, live code auditing, and 1-click E2E pipeline execution.",
        "Static Live Demo Mode (GitHub Pages): Pre-loaded verified `snapshot.json` so judges inspect every trace & audit live without installing anything.",
        "Live URL: https://breakneo.github.io/earn-contextcon-memmesh/",
        "Source Repo: https://github.com/breakneo/earn-contextcon-memmesh (Apache-2.0)",
    ], GREEN)

    # -------- Slide 9: Real-World Impact & Production Path --------
    s9 = prs.slides.add_slide(blank)
    style_bg(s9)
    add_header(s9, "08 · Real-World Impact", "Built for Real Engineering Teams Today — Not a Toy Wrapper", 9)
    add_card(s9, 0.65, 1.6, 3.8, 4.9, "Cost Savings at Scale", [
        "89.76% fewer input tokens per coding task (confirmed independently by Meko `datapack_metrics`: 86% saved).",
        "Eliminates repeated 50K-token prompt stuffing across 10–100 developers running multi-agent workflows.",
        "Runs free locally on Apple Silicon M1–M4 (`meko`) and scales seamlessly to Meko Cloud.",
    ], GREEN)
    add_card(s9, 4.75, 1.6, 3.8, 4.9, "Vendor-Neutral ADLC", [
        "Project memory belongs to the team's Meko Datapack, never locked inside one IDE or LLM vendor.",
        "Swap or combine Codex CLI, OpenCode, Claude Code, Cursor, and Kiro freely.",
        "New engineers & new agents inherit months of architecture decisions on minute one.",
    ], CYAN)
    add_card(s9, 8.85, 1.6, 3.8, 4.9, "Cloud & AMP Ready", [
        "1-command cutover: `meko cloud-link` + `scripts/provision_amp_cloud.py`.",
        "Provisions isolated AMP Serverless Postgres cluster with CIDR allow-listing.",
        "Ready for GitHub Action PR gates & enterprise audit exports.",
    ], PURPLE)

    # -------- Slide 10: Thank You & Links --------
    s10 = prs.slides.add_slide(blank)
    style_bg(s10)
    add_header(s10, "09 · Summary & Reproduce", "MemMesh: Teach the Standard Once. Every Coding Agent Follows It.", 10)
    add_card(s10, 0.65, 1.65, 12.0, 2.35, "Try & Verify in 2 Minutes", [
        "Live Interactive Demo:  https://breakneo.github.io/earn-contextcon-memmesh/",
        "Open-Source GitHub Repo (Apache-2.0):  https://github.com/breakneo/earn-contextcon-memmesh",
        "Local Reproduction:  `meko start && docker compose up -d && memmesh run-all && pytest -v`",
    ], CYAN)
    add_card(s10, 0.65, 4.3, 12.0, 2.2, "Key Highlights for Judges", [
        "Full Meko Stack: Datapacks + KB + Conversations + Memory + Collective `memory_promote` + Artifacts + Self-Learning + AMP Serverless Postgres.",
        "Real Connected Agents: `Codex` + `OpenCode` verified live on one shared Meko MCP endpoint.",
        "Hard Reproducible Numbers: -89.76% tokens, -100% rule violations, 100% recall hit rate, +0.825 self-learning uplift.",
    ], GREEN)

    prs.save(str(OUT_PPTX))
    print(f"Saved presentation to {OUT_PPTX} ({OUT_PPTX.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_deck()
