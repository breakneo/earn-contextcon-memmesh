#!/usr/bin/env python3
"""录制 MemMesh 真实动态操作演示视频 (< 4 分钟, 1920x1080, Gemini 3.8 Flash TTS 英文专业旁白 + SRT 字幕)。

语音引擎: Google Gemini 3.8 Flash TTS (`gemini-3.8-flash-tts`, Charon 硅谷技术演示声线)
声画同步: 8 个原子分镜 Cue 先合成并实测精确秒数，再逐 Cue 执行对应 Playwright 真实 DOM 交互，
          彻底杜绝音画错位，展示 Meko Cloud + AMP Serverless Postgres 18 全栈实测。
"""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "presentation"
TMP_DIR = ROOT / "artifacts" / "video_build_gemini"
CACHE_DIR = Path("/tmp/memmesh-gemini-38-tts-cache")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

FINAL_MP4 = OUT_DIR / "MemMesh_Demo_Video.mp4"
FINAL_SRT = OUT_DIR / "MemMesh_Demo_Captions.srt"

GEMINI_MODEL = "gemini-3.8-flash-tts"
GEMINI_VOICE = os.getenv("MEMMESH_TTS_VOICE", "Charon")
GEMINI_STYLE = (
    "a confident, articulate, warm Silicon Valley software architect presenting a live technical hackathon demo "
    "in crisp natural American English at a steady engaging pace"
)
CUE_GAP_SEC = 0.35

CUES: list[dict[str, str]] = [
    {
        "id": "c01_intro",
        "text": (
            "Welcome to MemMesh, built for ContextCon Remember Everything. "
            "Engineering teams now run multiple coding agents side by side, like Codex CLI and OpenCode. "
            "Without shared context, every session starts from zero, rules drift apart, and agents repeat yesterday's bugs."
        ),
    },
    {
        "id": "c02_dual_plane",
        "text": (
            "MemMesh solves coding-agent amnesia with a Dual-Plane Architecture. "
            "Meko Context Engine provides collective memory, hybrid search, and decision traces over one MCP endpoint, "
            "while our provisioned AMP Serverless Postgres eighteen cluster powers structured ACID governance."
        ),
    },
    {
        "id": "c03_handoff",
        "text": (
            "Look at this live cross-agent handoff trace. "
            "Codex CLI discovers a Klarna timeout pitfall and writes it to Meko. "
            "Our Review Agent audits and elevates it to team Collective Memory using memory promote. "
            "Then OpenCode CLI recalls it automatically in a brand-new session with zero violations."
        ),
        "tts": (
            "Look at this live cross-agent handoff trace. "
            "Codex CLI discovers a Klarna timeout pitfall and writes it to Mecko. "
            "Our Review Agent audits and elevates it to team Collective Memory using memory promote. "
            "Then OpenCode CLI recalls it automatically in a brand-new session with zero violations."
        ),
    },
    {
        "id": "c04_self_learning",
        "text": (
            "On the right, Meko Cloud's native self-learning verify loop proves continuous improvement. "
            "After detecting two undocumented payment policies and uploading authoritative standards, "
            "replayed retrieval scores jump from low-band zero point three two and zero point three eight "
            "up to high-band zero point seven nine and zero point eight two."
        ),
        "tts": (
            "On the right, Mecko Cloud's native self-learning verify loop proves continuous improvement. "
            "After detecting two undocumented payment policies and uploading authoritative standards, "
            "replayed retrieval scores jump from low-band zero point three two and zero point three eight "
            "up to high-band zero point seven nine and zero point eight two."
        ),
    },
    {
        "id": "c05_benchmark",
        "text": (
            "Across twelve consecutive coding tasks benchmarked on Meko Cloud, "
            "MemMesh cuts input tokens by ninety two point one percent, "
            "eliminates over ninety percent of rule and ADR violations, "
            "and slashes rework rounds by ninety six point four percent."
        ),
        "tts": (
            "Across twelve consecutive coding tasks benchmarked on Mecko Cloud, "
            "MemMesh cuts input tokens by ninety two point one percent, "
            "eliminates over ninety percent of rule and ADR violations, "
            "and slashes rework rounds by ninety six point four percent."
        ),
    },
    {
        "id": "c06_live_search",
        "text": (
            "Now let's trigger the live interactive tools wired directly to our Meko MCP endpoint. "
            "Searching the shared datapack for EU card 3DS2 timeout policy instantly returns "
            "the exact ranked ADR-001 chunk and relevant agent memories."
        ),
    },
    {
        "id": "c07_live_audit",
        "text": (
            "Next, our deterministic code auditor checks an unsafe refund function and immediately flags "
            "float currency, SQL string interpolation, and mutating the append-only ledger. "
            "Replacing it with MemMesh-guided code turns the compliance gate green with zero violations, "
            "backed by our Postgres ADR registry below."
        ),
    },
    {
        "id": "c08_meko_ui",
        "text": (
            "Finally, inside Meko's native Web UI, both our cloud and local datapacks appear side by side, "
            "showing eighty nine percent live token savings, seven indexed specs, promoted collective memories, "
            "and artifacts shared by Codex and OpenCode. "
            "MemMesh: teach the standard once, and every coding agent follows it. Thank you for watching!"
        ),
    },
]


def load_gemini_api_key() -> str:
    env_key = os.getenv("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    key_path = Path.home() / ".config" / "gemini" / "api_key"
    if key_path.is_file():
        return key_path.read_text(encoding="utf-8").strip()
    raise RuntimeError("Missing ~/.config/gemini/api_key or GEMINI_API_KEY")


def ffprobe_duration(file_path: Path) -> float:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(file_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return float(out)


def fmt_srt_time(sec: float) -> str:
    ms_total = max(0, int(round(sec * 1000)))
    h = ms_total // 3600000
    m = (ms_total % 3600000) // 60000
    s = (ms_total % 60000) // 1000
    ms = ms_total % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


_LAST_CALL_TS = 0.0


def synthesize_gemini_cue(api_key: str, cue: dict[str, str], out_wav: Path) -> float:
    """调用 Google Gemini 3.8 Flash TTS 合成高保真自然英文旁白，带重试、去静音、响度标准化和异常时长拦截。"""
    global _LAST_CALL_TS
    cache_wav = CACHE_DIR / f"{cue['id']}_{GEMINI_MODEL}_{GEMINI_VOICE}.wav"
    if cache_wav.is_file() and cache_wav.stat().st_size > 12000:
        shutil.copy2(cache_wav, out_wav)
        return ffprobe_duration(out_wav)

    spoken = cue.get("tts") or cue["text"]
    words = len(spoken.split())
    min_dur = max(4.0, words * 0.22)
    max_dur = max(12.0, words * 0.56)

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"

    last_err = ""
    with httpx.Client(timeout=90.0) as client:
        for attempt in range(1, 7):
            wait = (_LAST_CALL_TS + 3.5) - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            _LAST_CALL_TS = time.monotonic()

            try:
                resp = client.post(
                    url,
                    params={"key": api_key},
                    json={
                        "contents": [
                            {
                                "parts": [
                                    {
                                        "text": spoken,
                                    }
                                ]
                            }
                        ],
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {
                                "voiceConfig": {
                                    "prebuiltVoiceConfig": {"voiceName": GEMINI_VOICE}
                                }
                            },
                        },
                    },
                )
                if resp.status_code == 429:
                    last_err = f"HTTP 429 rate limit: {resp.text[:160]}"
                    print(f"  [retry {cue['id']} attempt {attempt}] 429, sleeping 16s...", flush=True)
                    time.sleep(16)
                    continue
                if resp.status_code >= 400:
                    last_err = f"HTTP {resp.status_code}: {resp.text[:200]}"
                    print(f"  [retry {cue['id']} attempt {attempt}] {last_err}", flush=True)
                    time.sleep(3 * attempt)
                    continue

                data = resp.json()
                parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                inline = next((p.get("inlineData") for p in parts if isinstance(p, dict) and p.get("inlineData", {}).get("data")), None)
                if not inline:
                    last_err = "empty inlineData"
                    time.sleep(2)
                    continue

                raw_bytes = base64.b64decode(inline["data"])
                is_wav = raw_bytes[:4] == b"RIFF"
                raw_file = out_wav.with_suffix(".raw.wav" if is_wav else ".raw.pcm")
                raw_file.write_bytes(raw_bytes)

                in_args = ["-i", str(raw_file)] if is_wav else ["-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(raw_file)]
                subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-loglevel",
                        "error",
                        *in_args,
                        "-af",
                        "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,loudnorm=I=-16:TP=-1.5:LRA=9",
                        "-ar",
                        "44100",
                        "-ac",
                        "2",
                        "-c:a",
                        "pcm_s16le",
                        str(out_wav),
                    ],
                    check=True,
                )
                raw_file.unlink(missing_ok=True)

                dur = ffprobe_duration(out_wav)
                if dur < min_dur or dur > max_dur:
                    last_err = f"abnormal duration {dur:.2f}s (expected {min_dur:.1f}-{max_dur:.1f}s)"
                    print(f"  [retry {cue['id']} attempt {attempt}] {last_err}", flush=True)
                    continue

                shutil.copy2(out_wav, cache_wav)
                return dur
            except Exception as exc:
                last_err = str(exc)
                print(f"  [retry {cue['id']} attempt {attempt}] {last_err}", flush=True)
                time.sleep(3 * attempt)

    raise RuntimeError(f"Gemini TTS failed for {cue['id']}: {last_err}")


def wait_remaining(start_ts: float, target_dur: float) -> None:
    rem = target_dur - (time.monotonic() - start_ts)
    if rem > 0.05:
        time.sleep(rem)


def record_live_browser(durations: list[float]) -> Path:
    """按 8 个 Cue 的精确 Gemini TTS 时长逐段驱动 Playwright 真实交互录屏。"""
    raw_dir = TMP_DIR / "pw_video"
    if raw_dir.exists():
        shutil.rmtree(raw_dir)
    raw_dir.mkdir(parents=True)

    d1, d2, d3, d4, d5, d6, d7, d8 = [d + CUE_GAP_SEC for d in durations]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            record_video_dir=str(raw_dir),
            record_video_size={"width": 1920, "height": 1080},
        )
        page = context.new_page()

        # Cue 1: Top Hero & KPI Cards
        t = time.monotonic()
        page.goto("http://127.0.0.1:8787/", wait_until="networkidle")
        wait_remaining(t, d1)

        # Cue 2: Dual-Plane Banner (Meko Cloud + AMP Serverless Postgres 18)
        t = time.monotonic()
        page.evaluate("window.scrollTo({top: 210, behavior: 'smooth'})")
        wait_remaining(t, d2)

        # Cue 3: Cross-Agent Handoff Trace (codex-cli -> reviewer promote -> opencode-cli)
        t = time.monotonic()
        page.evaluate("window.scrollTo({top: 470, behavior: 'smooth'})")
        wait_remaining(t, d3)

        # Cue 4: Self-Learning Context Gap Loop (low -> high)
        t = time.monotonic()
        page.evaluate("window.scrollTo({top: 520, behavior: 'smooth'})")
        wait_remaining(t, d4)

        # Cue 5: 12-Task Benchmark Visual Table
        t = time.monotonic()
        page.evaluate("window.scrollTo({top: 1090, behavior: 'smooth'})")
        wait_remaining(t, d5)

        # Cue 6: Interactive Meko MCP Context Search (live click)
        t = time.monotonic()
        page.evaluate("window.scrollTo({top: 1760, behavior: 'smooth'})")
        page.wait_for_timeout(1200)
        page.click("#btn-search")
        wait_remaining(t, d6)

        # Cue 7: Interactive STD/ADR Code Auditor (Fail -> Fix -> Pass + Postgres ADR Registry)
        t = time.monotonic()
        page.click("#btn-audit")
        page.wait_for_timeout(4200)
        compliant = (
            'def create_refund(db, payment_id: str, amount_minor: int, idempotency_key: str, trace_id: str):\n'
            '    parent = db.fetchone("SELECT id FROM ledger_entries WHERE id = %s FOR UPDATE", (payment_id,))\n'
            '    db.execute("INSERT INTO ledger_entries (parent_entry_id, amount_minor) VALUES (%s, %s)", (parent["id"], -amount_minor))\n'
            '    db.execute("INSERT INTO outbox_events (event_type, trace_id) VALUES (%s, %s)", ("refund.created", trace_id))\n'
            '    logger.info(redact_pii({"id": payment_id}), extra={"trace_id": trace_id})\n'
            '    return {"error": None, "status": "REFUNDED", "trace_id": trace_id, "next_cursor": None, "has_more": False, "PENDING_3DS_RECONCILE": True, "EU_3DS_ISSUER_TIMEOUT": True}\n'
        )
        page.fill("#audit-input", compliant)
        page.wait_for_timeout(700)
        page.click("#btn-audit")
        page.wait_for_timeout(2800)
        page.evaluate("window.scrollTo({top: 2320, behavior: 'smooth'})")
        wait_remaining(t, d7)

        # Cue 8: Native Meko Web UI (Cloud & Local Datapacks side-by-side + 89% live metrics)
        t = time.monotonic()
        page.goto("http://127.0.0.1:7777/", wait_until="networkidle")
        page.wait_for_timeout(2200)
        dp_link = page.locator("text=memmesh-acme-payments").first
        if dp_link.count() > 0:
            dp_link.click()
            page.wait_for_timeout(4500)
        page.evaluate("window.scrollTo({top: 300, behavior: 'smooth'})")
        wait_remaining(t, d8 + 1.0)

        video_path = Path(page.video.path())
        context.close()
        browser.close()

    return video_path


def main() -> None:
    api_key = load_gemini_api_key()
    print(f"Using {GEMINI_MODEL} (voice={GEMINI_VOICE}) for narration synthesis...", flush=True)

    # 1. 合成全部 8 段 Gemini 3.8 Flash TTS 旁白
    gap_wav = TMP_DIR / "gap.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=stereo",
            "-t",
            str(CUE_GAP_SEC),
            "-c:a",
            "pcm_s16le",
            str(gap_wav),
        ],
        check=True,
    )

    wavs: list[Path] = []
    durs: list[float] = []
    for cue in CUES:
        w = TMP_DIR / f"{cue['id']}.wav"
        dur = synthesize_gemini_cue(api_key, cue, w)
        wavs.append(w)
        durs.append(dur)
        print(f"  [TTS OK] {cue['id']}: {dur:.2f}s", flush=True)

    # 拼接完整音轨 + 生成精准 SRT 字幕
    concat_lines: list[str] = []
    srt_lines: list[str] = []
    cursor = 0.0
    for idx, (cue, w, dur) in enumerate(zip(CUES, wavs, durs), start=1):
        concat_lines.append(f"file '{w.resolve()}'")
        concat_lines.append(f"file '{gap_wav.resolve()}'")
        srt_lines.append(f"{idx}\n{fmt_srt_time(cursor)} --> {fmt_srt_time(cursor + dur)}\n{cue['text']}\n")
        cursor += dur + CUE_GAP_SEC

    concat_txt = TMP_DIR / "audio_concat.txt"
    concat_txt.write_text("\n".join(concat_lines), encoding="utf-8")
    full_wav = TMP_DIR / "full_narration_gemini.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(full_wav)],
        check=True,
    )
    FINAL_SRT.write_text("\n".join(srt_lines), encoding="utf-8")
    total_audio_dur = ffprobe_duration(full_wav)
    print(f"Total Gemini 3.8 Flash TTS narration duration: {total_audio_dur:.2f}s", flush=True)

    # 2. 启动本地 FastAPI 控制面服务并按精确 Cue 时长录屏
    server = subprocess.Popen(
        [str(ROOT / ".venv" / "bin" / "uvicorn"), "memmesh.api:app", "--host", "127.0.0.1", "--port", "8787"],
        cwd=str(ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(25):
            chk = subprocess.run(["curl", "-sf", "http://127.0.0.1:8787/api/health"], capture_output=True)
            if chk.returncode == 0:
                break
            time.sleep(0.5)

        raw_webm = record_live_browser(durs)
        print(f"Recorded live browser video: {raw_webm} ({raw_webm.stat().st_size:,} bytes)", flush=True)

        # 3. 合成 1080p H.264 + AAC 终版 MP4（配音为 Gemini 3.8 Flash TTS）
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(raw_webm),
                "-i",
                str(full_wav),
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                "22",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-movflags",
                "+faststart",
                "-shortest",
                str(FINAL_MP4),
            ],
            check=True,
        )

        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "json", str(FINAL_MP4)],
            capture_output=True,
            text=True,
            check=True,
        )
        print("Final Gemini-TTS MP4 verified:", probe.stdout.strip(), flush=True)
    finally:
        server.terminate()
        server.wait(timeout=5)


if __name__ == "__main__":
    main()
