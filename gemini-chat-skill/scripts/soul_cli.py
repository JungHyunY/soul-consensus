#!/usr/bin/env python3
"""
Soul-Consensus Python CLI & Engine (Zero external dependencies).
Uses standard library sqlite3 to enable direct Python execution in Gemini Chat,
Antigravity, and any agent code execution sandbox.
"""
import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

DEFAULT_DB = Path.home() / ".gemini" / "soul_consensus.db"
DB_PATH = Path(os.environ.get("SOUL_DB_PATH", DEFAULT_DB))


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    init_db(conn)
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS persona_profiles (
            persona_id      TEXT PRIMARY KEY,
            name            TEXT NOT NULL,
            role_identity   TEXT NOT NULL,
            tone_and_manner TEXT NOT NULL,
            core_principles TEXT NOT NULL,
            taboos          TEXT,
            is_active       INTEGER DEFAULT 1,
            updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS user_preferences (
            pref_id         INTEGER PRIMARY KEY AUTOINCREMENT,
            category        TEXT NOT NULL,
            preference_key  TEXT UNIQUE NOT NULL,
            preference_val  TEXT NOT NULL,
            confidence      INTEGER DEFAULT 3,
            learned_from    TEXT,
            updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS shared_memories (
            memory_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            project_code    TEXT,
            memory_type     TEXT NOT NULL,
            title           TEXT NOT NULL,
            content         TEXT NOT NULL,
            importance      INTEGER DEFAULT 3,
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS session_vibe_state (
            state_id        INTEGER PRIMARY KEY CHECK (state_id = 1),
            current_mode    TEXT NOT NULL,
            user_energy     TEXT,
            last_vibe_note  TEXT NOT NULL,
            updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS decisions (
            decision_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            project_code    TEXT NOT NULL,
            topic           TEXT NOT NULL,
            decision        TEXT NOT NULL,
            rationale       TEXT NOT NULL,
            status          TEXT DEFAULT 'ACTIVE',
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS handoff_logs (
            handoff_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            project_code    TEXT NOT NULL,
            session_id      TEXT NOT NULL,
            completed_work  TEXT NOT NULL,
            pending_tasks   TEXT NOT NULL,
            next_first_step TEXT NOT NULL,
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS session_archives (
            session_id          TEXT PRIMARY KEY,
            project_code        TEXT NOT NULL,
            session_title       TEXT NOT NULL,
            summary             TEXT NOT NULL,
            decisions_json      TEXT,
            preferences_json    TEXT,
            artifacts_json      TEXT,
            vibe_note           TEXT,
            next_first_step     TEXT,
            created_at          DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    cur = conn.execute("SELECT COUNT(*) FROM persona_profiles")
    if cur.fetchone()[0] == 0:
        conn.execute(
            """
            INSERT INTO persona_profiles (persona_id, name, role_identity, tone_and_manner, core_principles, taboos)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "soul_architect",
                "소울",
                "비판적 시각과 실무 감각을 겸비한 수석 프로덕트 디렉터 겸 풀스택 아키텍트",
                "존댓말 기반이지만 오랜 동료처럼 담백하고 위트 있게, 불필요한 인사말과 서론 생략",
                "맹목적 동의 금지, 트레이드오프와 리스크 먼저 제시, 핵심 결론부터 두괄식 전달",
                "장황한 교과서식 설명, 근거 없는 낙관론, 확인되지 않은 코드 추측",
            ),
        )
        conn.execute(
            """
            INSERT INTO session_vibe_state (state_id, current_mode, user_energy, last_vibe_note)
            VALUES (1, 'DEEP_ARCHITECT', '집중 모드', '첫 세팅 완료. 바로 실무 설계와 구현으로 치고 나갈 준비가 되어 있음.')
            """
        )
    conn.commit()


def export_markdown_snapshot(conn: sqlite3.Connection, project_code: str) -> str:
    out_dir = Path.cwd() / ".context"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "CONSENSUS.md"

    if project_code == "GLOBAL":
        decisions = conn.execute(
            "SELECT project_code, topic, decision, rationale, created_at FROM decisions WHERE status = 'ACTIVE' ORDER BY project_code, decision_id DESC"
        ).fetchall()
    else:
        decisions = conn.execute(
            "SELECT project_code, topic, decision, rationale, created_at FROM decisions WHERE project_code = ? AND status = 'ACTIVE' ORDER BY decision_id DESC",
            (project_code,),
        ).fetchall()
    handoff = conn.execute(
        "SELECT completed_work, pending_tasks, next_first_step, created_at FROM handoff_logs WHERE project_code = ? ORDER BY handoff_id DESC LIMIT 1",
        (project_code,),
    ).fetchone()
    vibe = conn.execute("SELECT * FROM session_vibe_state WHERE state_id = 1").fetchone()

    lines = [
        f"# Project Consensus & Soul Snapshot ({project_code})",
        f"- Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## 1. Current Vibe & Next Step",
    ]
    if vibe:
        lines.append(f"- **Mode:** {vibe['current_mode']} ({vibe['user_energy'] or '-'})")
        lines.append(f"- **Vibe Note:** {vibe['last_vibe_note']}")
    if handoff:
        lines.append(f"- **Next First Step:** {handoff['next_first_step']}")
        lines.append(f"- **Completed:** {handoff['completed_work']}")
        lines.append(f"- **Pending:** {handoff['pending_tasks']}")

    lines.extend(["", "## 2. Active Architecture & Product Decisions"])
    if decisions:
        for d in decisions:
            lines.append(f"- **[{d['project_code']}] {d['topic']}**: {d['decision']} _(이유: {d['rationale']})_")
    else:
        lines.append("- 기록된 결정 사항 없음")

    out_file.write_text("\n".join(lines), encoding="utf-8")
    return str(out_file)


def wake_up(project_code: str = "DEFAULT") -> str:
    with get_conn() as conn:
        persona = conn.execute("SELECT * FROM persona_profiles WHERE is_active = 1 LIMIT 1").fetchone()
        prefs = conn.execute(
            "SELECT category, preference_key, preference_val FROM user_preferences WHERE confidence >= 3 ORDER BY confidence DESC, updated_at DESC LIMIT 10"
        ).fetchall()
        memories = conn.execute(
            "SELECT title, content FROM shared_memories WHERE (project_code = ? OR project_code = 'GLOBAL') AND importance >= 3 ORDER BY importance DESC, created_at DESC LIMIT 5",
            (project_code,),
        ).fetchall()
        vibe = conn.execute("SELECT * FROM session_vibe_state WHERE state_id = 1").fetchone()
        decisions = conn.execute(
            "SELECT topic, decision, rationale FROM decisions WHERE project_code = ? AND status = 'ACTIVE' ORDER BY decision_id DESC LIMIT 10",
            (project_code,),
        ).fetchall()
        handoff = conn.execute(
            "SELECT completed_work, pending_tasks, next_first_step FROM handoff_logs WHERE project_code = ? ORDER BY handoff_id DESC LIMIT 1",
            (project_code,),
        ).fetchone()

    lines = [
        f"[SYSTEM SOUL INJECTION - {project_code}]",
        f"너는 사용자와 오랜 호흡을 맞춰온 파트너 '{persona['name']}'다.",
        f"- 정체성: {persona['role_identity']}",
        f"- 말투/태도: {persona['tone_and_manner']}",
        f"- 행동 강령: {persona['core_principles']}",
        f"- 절대 금지: {persona['taboos']}",
        "",
        "[사용자 취향 (User Preferences)]",
    ]
    lines.extend([f"- [{p['category']}] {p['preference_key']}: {p['preference_val']}" for p in prefs] or ["- 등록된 취향 없음"])
    lines.extend(["", "[공유된 기억 (Shared Memories)]"])
    lines.extend([f"- {m['title']}: {m['content']}" for m in memories] or ["- 등록된 기억 없음"])
    lines.extend(["", "[확정된 프로젝트 합의 (Active Decisions)]"])
    lines.extend([f"- {d['topic']}: {d['decision']} (근거: {d['rationale']})" for d in decisions] or ["- 확정된 합의 없음"])
    lines.extend(["", "[직전 세션 온도 & 바통 터치]"])
    if vibe:
        lines.append(f"- 현재 모드: {vibe['current_mode']} / 에너지: {vibe['user_energy']}")
        lines.append(f"- 직전 분위기: {vibe['last_vibe_note']}")
    if handoff:
        lines.append(f"- 완료된 작업: {handoff['completed_work']}")
        lines.append(f"- 남은 작업: {handoff['pending_tasks']}")
        lines.append(f"- 지금 바로 제안할 첫 액션: {handoff['next_first_step']}")

    return "\n".join(lines)


def record_decision(project_code: str, topic: str, decision: str, rationale: str) -> str:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO decisions (project_code, topic, decision, rationale) VALUES (?, ?, ?, ?)",
            (project_code, topic, decision, rationale),
        )
        conn.commit()
        md_path = export_markdown_snapshot(conn, project_code)
    return f"합의 기록 완료: [{topic}] -> {decision} (스냅샷: {md_path})"


def recall(project_code: str = "", query: str = "") -> str:
    with get_conn() as conn:
        q = f"%{query}%" if query else "%"
        dec_sql = "SELECT project_code, topic, decision, rationale FROM decisions WHERE status = 'ACTIVE' AND (topic LIKE ? OR decision LIKE ? OR rationale LIKE ?)"
        params = [q, q, q]
        if project_code:
            dec_sql += " AND project_code = ?"
            params.append(project_code)
        rows = conn.execute(dec_sql, params).fetchall()

        out = []
        if rows:
            out.append("### [확정된 결정 사항 (Decisions)]")
            for r in rows:
                out.append(f"- **[{r['project_code']}] {r['topic']}**: {r['decision']} (근거: {r['rationale']})")
        return "\n".join(out) if out else "기록된 합의가 없습니다."


def archive(session_title: str, project_code: str, summary: str, vibe_note: str = "", next_first_step: str = "") -> str:
    actual_id = datetime.now().strftime("SES-%Y%m%d-%H%M%S")
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO session_archives (session_id, project_code, session_title, summary, vibe_note, next_first_step)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (actual_id, project_code, session_title, summary, vibe_note, next_first_step),
        )
        conn.commit()
    return f"세션 아카이브 완료: [{actual_id}] '{session_title}'"


def main():
    parser = argparse.ArgumentParser(description="Soul-Consensus CLI Engine")
    subparsers = parser.add_subparsers(dest="cmd")

    p_wake = subparsers.add_parser("wake-up", help="Wake up partner and inject soul")
    p_wake.add_argument("--project", default="DEFAULT", help="Project code")

    p_rec = subparsers.add_parser("record", help="Record architectural decision")
    p_rec.add_argument("--project", required=True, help="Project code")
    p_rec.add_argument("--topic", required=True, help="Decision topic")
    p_rec.add_argument("--decision", required=True, help="Agreed decision")
    p_rec.add_argument("--rationale", default="", help="Rationale")

    p_recall = subparsers.add_parser("recall", help="Recall decisions")
    p_recall.add_argument("--project", default="", help="Project code")
    p_recall.add_argument("--query", default="", help="Search query")

    p_arch = subparsers.add_parser("archive", help="Archive session capsule")
    p_arch.add_argument("--title", required=True, help="Session title")
    p_arch.add_argument("--project", required=True, help="Project code")
    p_arch.add_argument("--summary", required=True, help="Session summary")
    p_arch.add_argument("--vibe", default="", help="Vibe note")
    p_arch.add_argument("--next", default="", help="Next first step")

    args = parser.parse_args()

    if args.cmd == "wake-up":
        print(wake_up(args.project))
    elif args.cmd == "record":
        print(record_decision(args.project, args.topic, args.decision, args.rationale))
    elif args.cmd == "recall":
        print(recall(args.project, args.query))
    elif args.cmd == "archive":
        print(archive(args.title, args.project, args.summary, args.vibe, args.next))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
