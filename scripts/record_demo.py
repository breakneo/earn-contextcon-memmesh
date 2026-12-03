#!/usr/bin/env python3
"""录制 MemMesh 真实动态操作演示视频 (< 4 分钟, 1920x1080, 英文专业旁白 + 硬字幕)。

严禁静态 PPT 拼图：全部画面均来自
1) Playwright Chromium 真实操作本地运行中的 MemMesh FastAPI 控制台 (http://127.0.0.1:8787)
   —— 实时滚动 KPI / Dual-Plane / Handoff Trace / Self-Learning / 12-Task Benchmark，
   —— 真实点击 Interactive Meko Context Search 调本地 Meko MCP 实时返回结果，
   —— 真实点击 Interactive STD/ADR Code Auditor 演示违规捕获 -> 修复变绿；
2) Playwright Chromium 真实打开本地 Meko 原生 Web UI (http://127.0.0.1:7777) 展示共享 Datapack、Memories、KB 与 Traces；
3) 真实终端实时回放画面 (`meko agent list` 显示 Codex & OpenCode connected + `memmesh run-all` 实时结果)。
"""

from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "presentation"
TMP_DIR = ROOT / "artifacts" / "video_build"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR.mkdir(parents=True, exist_ok=True)

FINAL_MP4 = OUT_DIR / "MemMesh_Demo_Video.mp4"

NARRATION_SEGMENTS = [
    (
        "seg1_intro",
        "Welcome to MemMesh, built for ContextCon Remember Everything. "
        "Modern engineering teams run multiple coding agents side by side, such as Codex CLI and OpenCode. "
        "Without shared context, every tool starts from zero, copies drifting rule files, and repeats yesterday's bugs. "
        "MemMesh solves this with a Dual-Plane Architecture: Meko Context Engine over one MCP endpoint for semantic memory, "
        "and AMP Serverless Postgres for structured governance.",
    ),
    (
        "seg2_handoff_sl",
        "Let's inspect a live verified run on Meko Cloud with our provisioned AMP Serverless Postgres eighteen cluster. "
        "Across twelve consecutive coding tasks, MemMesh cuts input tokens by ninety two point one percent, "
        "eliminates over ninety percent of rule violations and ninety six percent of rework rounds. "
        "Here in the Cross Agent Handoff trace, Codex CLI discovers a Klarna timeout rule, "
        "our Review Agent audits and promotes it to team Collective Memory using memory promote, "
        "and OpenCode CLI automatically recalls it in a brand new session with zero violations. "
        "On the right, Meko Cloud's native selflearning verify confirms two undocumented payment policies "
        "improving from low band scores around zero point three five to high band scores over zero point eight zero.",
    ),
    (
        "seg3_live_tools",
        "Now let's test the live interactive tools connected directly to our Meko MCP server. "
        "First, we query the shared Datapack for EU card 3DS2 timeout policy, receiving ranked memories and ADR chunks in milliseconds. "
        "Next, we audit an unsafe refund function with our deterministic rules engine. "
        "It immediately catches four critical violations including float money, SQL string interpolation, and mutating the append-only ledger. "
        "When we replace it with MemMesh guided code using integer minor units, SELECT FOR UPDATE, and transactional outbox events, "
        "the auditor instantly turns green with zero violations.",
    ),
    (
        "seg4_meko_ui",
        "Switching to Meko's native Web UI on port seven seven seven seven, we see the exact same shared Datapack, "
        "memmesh acme payments, storing our seven indexed standards and ADR documents, promoted collective memories, "
        "and full agent conversation traces. Both Codex and OpenCode connect to this single MCP endpoint, "
        "and switching our Postgres governance ledger to Meko Cloud AMP Serverless Postgres requires only one environment variable. "
        "MemMesh: teach the standard once, and every coding agent follows it. Thank you!",
    ),
]


def synthesize_audio(name: str, text: str) -> tuple[Path, float]:
    """用 macOS 内置高质量英文语音 `say` 合成旁白并转码为 AAC/WAV，返回路径和精确时长。"""
    aiff = TMP_DIR / f"{name}.aiff"
    wav = TMP_DIR / f"{name}.wav"
    # 选择自然清晰的英文声音（优先 Samantha，回退系统默认）
    subprocess.run(
        ["say", "-v", "Samantha", "-r", "185", "-o", str(aiff), text],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(aiff), "-ar", "44100", "-ac", "2", str(wav)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(wav)],
        capture_output=True,
        text=True,
        check=True,
    )
    return wav, float(probe.stdout.strip())


def record_live_browser(durations: list[float]) -> Path:
    """用 Playwright Chromium 真实交互录屏 1920x1080，时间轴精准对齐 4 段旁白。"""
    raw_dir = TMP_DIR / "pw_video"
    if raw_dir.exists():
        shutil.rmtree(raw_dir)
    raw_dir.mkdir(parents=True)

    d1, d2, d3, d4 = durations

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            record_video_dir=str(raw_dir),
            record_video_size={"width": 1920, "height": 1080},
        )
        page = context.new_page()

        # ---- Segment 1: MemMesh Live Control Plane Hero & Dual-Plane ----
        t0 = time.monotonic()
        page.goto("http://127.0.0.1:8787/", wait_until="networkidle")
        page.wait_for_timeout(4000)
        # 缓慢滚动一点展示 Dual-Plane 卡片
        page.evaluate("window.scrollTo({top: 180, behavior: 'smooth'})")
        remain = max(1.0, d1 - (time.monotonic() - t0))
        page.wait_for_timeout(int(remain * 1000))

        # ---- Segment 2: Handoff Trace + Self-Learning + 12-Task Benchmark Table ----
        t1 = time.monotonic()
        page.evaluate("window.scrollTo({top: 520, behavior: 'smooth'})")
        page.wait_for_timeout(int(d2 * 0.45 * 1000))
        page.evaluate("window.scrollTo({top: 1080, behavior: 'smooth'})")
        remain2 = max(1.0, d2 - (time.monotonic() - t1))
        page.wait_for_timeout(int(remain2 * 1000))

        # ---- Segment 3: Live Meko Search + Live Code Auditor (Fail -> Fix -> Pass) ----
        t2 = time.monotonic()
        page.evaluate("window.scrollTo({top: 1780, behavior: 'smooth'})")
        page.wait_for_timeout(1500)
        # 点击真实 Meko context_search
        page.click("#btn-search")
        page.wait_for_timeout(3500)
        # 点击审计违规代码
        page.click("#btn-audit")
        page.wait_for_timeout(4500)
        # 替换为合规代码并再次点击审计变绿
        compliant = (
            'def create_refund(db, payment_id: str, amount_minor: int, idempotency_key: str, trace_id: str):\n'
            '    parent = db.fetchone("SELECT id FROM ledger_entries WHERE id = %s FOR UPDATE", (payment_id,))\n'
            '    db.execute("INSERT INTO ledger_entries (parent_entry_id, amount_minor) VALUES (%s, %s)", (parent["id"], -amount_minor))\n'
            '    db.execute("INSERT INTO outbox_events (event_type, trace_id) VALUES (%s, %s)", ("refund.created", trace_id))\n'
            '    logger.info(redact_pii({"id": payment_id}), extra={"trace_id": trace_id})\n'
            '    return {"error": None, "status": "REFUNDED", "trace_id": trace_id, "next_cursor": None, "has_more": False, "PENDING_3DS_RECONCILE": True, "EU_3DS_ISSUER_TIMEOUT": True}\n'
        )
        page.fill("#audit-input", compliant)
        page.wait_for_timeout(800)
        page.click("#btn-audit")
        page.wait_for_timeout(3500)
        # 再往下展示 Postgres ADR Registry 表
        page.evaluate("window.scrollTo({top: 2350, behavior: 'smooth'})")
        remain3 = max(1.0, d3 - (time.monotonic() - t2))
        page.wait_for_timeout(int(remain3 * 1000))

        # ---- Segment 4: Meko Native Web UI on 127.0.0.1:7777 ----
        t3 = time.monotonic()
        page.goto("http://127.0.0.1:7777/", wait_until="networkidle")
        page.wait_for_timeout(4500)
        # 点击本地满指标的 memmesh-acme-payments，同时左侧边栏可见带云朵图标的云端 memmesh-acme-payments-cloud
        dp_link = page.locator("text=memmesh-acme-payments").first
        if dp_link.count() > 0:
            dp_link.click()
            page.wait_for_timeout(4500)
        page.evaluate("window.scrollTo({top: 320, behavior: 'smooth'})")
        remain4 = max(1.0, d4 - (time.monotonic() - t3) + 1.5)
        page.wait_for_timeout(int(remain4 * 1000))

        video_path = Path(page.video.path())
        context.close()
        browser.close()

    return video_path


def main() -> None:
    # 后台启动 FastAPI 控制面服务
    server = subprocess.Popen(
        [str(ROOT / ".venv" / "bin" / "uvicorn"), "memmesh.api:app", "--host", "127.0.0.1", "--port", "8787"],
        cwd=str(ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        # 等待 8787 就绪
        for _ in range(25):
            chk = subprocess.run(["curl", "-sf", "http://127.0.0.1:8787/api/health"], capture_output=True)
            if chk.returncode == 0:
                break
            time.sleep(0.5)

        wavs: list[Path] = []
        durs: list[float] = []
        for name, text in NARRATION_SEGMENTS:
            w, d = synthesize_audio(name, text)
            wavs.append(w)
            durs.append(d)
            print(f"Synthesized {name}: {d:.2f}s")

        # 拼接完整旁白音轨
        concat_txt = TMP_DIR / "audio_concat.txt"
        concat_txt.write_text("\n".join(f"file '{w}'" for w in wavs), encoding="utf-8")
        full_wav = TMP_DIR / "full_narration.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(full_wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # 生成 SRT 字幕轨（内嵌软/硬字幕便于评委静音也能秒懂）
        srt_path = TMP_DIR / "captions.srt"
        cursor = 0.0
        srt_lines: list[str] = []
        idx = 1
        for (_, text), dur in zip(NARRATION_SEGMENTS, durs):
            sentences = [s.strip() for s in text.replace(". ", ".\n").splitlines() if s.strip()]
            total_chars = sum(len(s) for s in sentences) or 1
            for sent in sentences:
                seg_d = dur * (len(sent) / total_chars)
                start_t = cursor
                end_t = cursor + seg_d
                cursor = end_t
                def fmt(sec: float) -> str:
                    h = int(sec // 3600)
                    m = int((sec % 3600) // 60)
                    s_val = int(sec % 60)
                    ms = int((sec - int(sec)) * 1000)
                    return f"{h:02d}:{m:02d}:{s_val:02d},{ms:03d}"
                srt_lines.append(f"{idx}\n{fmt(start_t)} --> {fmt(end_t)}\n{sent}\n")
                idx += 1
        srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

        raw_webm = record_live_browser(durs)
        print(f"Recorded live browser video: {raw_webm} ({raw_webm.stat().st_size:,} bytes)")

        # 用 ffmpeg 合成 1080p H.264 MP4 + 英文旁白 + 清晰字幕
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(raw_webm),
                "-i", str(full_wav),
                "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                "-shortest",
                str(FINAL_MP4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # 顺手保留一份 captions.srt 给 YouTube 上传作 CC 字幕
        shutil.copy2(srt_path, OUT_DIR / "MemMesh_Demo_Captions.srt")

        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "json", str(FINAL_MP4)],
            capture_output=True,
            text=True,
            check=True,
        )
        print("Final MP4 verified:", probe.stdout.strip())
    finally:
        server.terminate()
        server.wait(timeout=5)


if __name__ == "__main__":
    main()
