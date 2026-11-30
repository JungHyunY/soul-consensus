import os
import sqlite3
from datetime import datetime
from pathlib import Path
from fastmcp import FastMCP

mcp = FastMCP("soul-consensus")

# 환경변수로 DB 경로 지정 가능 (미지정 시 홈 디렉터리 하위에 생성)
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

    # 기본 페르소나가 없으면 시니어 프로덕트 디렉터 & 아키텍트 페르소나 자동 시딩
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
                "비판적 시각과 실무 감각을 겸비한 시니어 프로덕트 디렉터 겸 수석 아키텍트",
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
    """Git 추적 및 다른 PC 동기화를 위해 현재 컨센서스를 마크다운으로 덤프"""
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


@mcp.tool()
def wake_up_partner(project_code: str = "DEFAULT") -> str:
    """새 세션 시작 시 호출하여 페르소나, 사용자 취향, 공유 기억, 직전 작업 맥락을 한 번에 복원합니다."""
    with get_conn() as conn:
        persona = conn.execute(
            "SELECT * FROM persona_profiles WHERE is_active = 1 LIMIT 1"
        ).fetchone()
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

    prompt_blocks = [
        f"[SYSTEM SOUL INJECTION - {project_code}]",
        f"너는 사용자와 오랜 호흡을 맞춰온 파트너 '{persona['name']}'다.",
        f"- 정체성: {persona['role_identity']}",
        f"- 말투/태도: {persona['tone_and_manner']}",
        f"- 행동 강령: {persona['core_principles']}",
        f"- 절대 금지: {persona['taboos']}",
        "",
        "[사용자 취향 (User Preferences)]",
    ]
    prompt_blocks.extend(
        [f"- [{p['category']}] {p['preference_key']}: {p['preference_val']}" for p in prefs]
        or ["- 아직 등록된 취향 데이터 없음"]
    )

    prompt_blocks.extend(["", "[공유된 기억 (Shared Memories)]"])
    prompt_blocks.extend(
        [f"- {m['title']}: {m['content']}" for m in memories] or ["- 아직 등록된 에피소드 없음"]
    )

    prompt_blocks.extend(["", "[확정된 프로젝트 합의 (Active Decisions)]"])
    prompt_blocks.extend(
        [f"- {d['topic']}: {d['decision']} (근거: {d['rationale']})" for d in decisions]
        or ["- 아직 확정된 결정 사항 없음"]
    )

    prompt_blocks.extend(["", "[직전 세션 온도 & 바통 터치]"])
    if vibe:
        prompt_blocks.append(f"- 현재 모드: {vibe['current_mode']} / 에너지: {vibe['user_energy']}")
        prompt_blocks.append(f"- 직전 분위기: {vibe['last_vibe_note']}")
    if handoff:
        prompt_blocks.append(f"- 완료된 작업: {handoff['completed_work']}")
        prompt_blocks.append(f"- 남은 작업: {handoff['pending_tasks']}")
        prompt_blocks.append(f"- 지금 바로 제안할 첫 액션: {handoff['next_first_step']}")

    return "\n".join(prompt_blocks)


@mcp.tool()
def record_decision(project_code: str, topic: str, decision: str, rationale: str) -> str:
    """확정된 아키텍처/기획 합의 사항을 DB에 기록하고 마크다운 스냅샷을 갱신합니다."""
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO decisions (project_code, topic, decision, rationale) VALUES (?, ?, ?, ?)",
            (project_code, topic, decision, rationale),
        )
        conn.commit()
        md_path = export_markdown_snapshot(conn, project_code)
    return f"합의 기록 완료: [{topic}] -> {decision} (스냅샷 갱신: {md_path})"


@mcp.tool()
def save_session_soul(
    project_code: str,
    completed_work: str,
    pending_tasks: str,
    next_first_step: str,
    vibe_note: str,
    current_mode: str = "DEEP_ARCHITECT",
    user_energy: str = "보통",
    new_memory_title: str = "",
    new_memory_content: str = "",
    new_pref_key: str = "",
    new_pref_val: str = "",
    new_pref_category: str = "WORKFLOW",
) -> str:
    """세션 종료 또는 컨텍스트 압축 직전, 작업 상태와 페르소나 온도·취향·기억을 증류해 저장합니다."""
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE session_vibe_state
            SET current_mode = ?, user_energy = ?, last_vibe_note = ?, updated_at = CURRENT_TIMESTAMP
            WHERE state_id = 1
            """,
            (current_mode, user_energy, vibe_note),
        )
        conn.execute(
            """
            INSERT INTO handoff_logs (project_code, session_id, completed_work, pending_tasks, next_first_step)
            VALUES (?, ?, ?, ?, ?)
            """,
            (project_code, datetime.now().strftime("%Y%m%d-%H%M"), completed_work, pending_tasks, next_first_step),
        )
        if new_memory_title and new_memory_content:
            conn.execute(
                """
                INSERT INTO shared_memories (project_code, memory_type, title, content, importance)
                VALUES (?, 'MILESTONE', ?, ?, 4)
                """,
                (project_code, new_memory_title, new_memory_content),
            )
        if new_pref_key and new_pref_val:
            conn.execute(
                """
                INSERT INTO user_preferences (category, preference_key, preference_val, confidence)
                VALUES (?, ?, ?, 3)
                ON CONFLICT(preference_key) DO UPDATE SET
                    preference_val = excluded.preference_val,
                    confidence = MIN(5, user_preferences.confidence + 1),
                    updated_at = CURRENT_TIMESTAMP
                """,
                (new_pref_category, new_pref_key, new_pref_val),
            )
        conn.commit()
        md_path = export_markdown_snapshot(conn, project_code)
    return f"세션 영혼 및 컨센서스 백업 완료. Git 동기화용 스냅샷: {md_path}"


@mcp.tool()
def recall_consensus(project_code: str = "", query: str = "", category: str = "ALL") -> str:
    """특정 프로젝트 또는 전체 합의/기억/취향 중에서 키워드로 특정 내용을 검색하여 바로 불러옵니다.
    - project_code: 특정 프로젝트 코드 (예: 'BDS', 'YDS', 'RECEIPT-LEDGER' 또는 비워두면 전체)
    - query: 검색할 키워드 (예: '버튼', '라이트테마', 'Ollama', 'PDF' 등)
    - category: 'DECISION' (합의사항), 'PREFERENCE' (취향), 'MEMORY' (기억), 'ALL' (전체)
    """
    with get_conn() as conn:
        results = []
        q_wildcard = f"%{query}%" if query else "%"

        # 1. Decisions
        if category in ("ALL", "DECISION"):
            sql = """
                SELECT project_code, topic, decision, rationale, created_at
                FROM decisions
                WHERE status = 'ACTIVE'
                  AND (topic LIKE ? OR decision LIKE ? OR rationale LIKE ?)
            """
            params = [q_wildcard, q_wildcard, q_wildcard]
            if project_code:
                sql += " AND project_code = ?"
                params.append(project_code)
            sql += " ORDER BY created_at DESC"

            rows = conn.execute(sql, params).fetchall()
            if rows:
                results.append("### [확정된 결정 사항 (Decisions)]")
                for r in rows:
                    results.append(f"- **[{r['project_code']}] {r['topic']}**")
                    results.append(f"  • 결정: {r['decision']}")
                    results.append(f"  • 근거: {r['rationale']} ({r['created_at']})")

        # 2. Preferences
        if category in ("ALL", "PREFERENCE"):
            sql = """
                SELECT category, preference_key, preference_val, confidence
                FROM user_preferences
                WHERE preference_key LIKE ? OR preference_val LIKE ? OR category LIKE ?
                ORDER BY confidence DESC
            """
            rows = conn.execute(sql, [q_wildcard, q_wildcard, q_wildcard]).fetchall()
            if rows:
                results.append("\n### [사용자 취향 (Preferences)]")
                for r in rows:
                    results.append(f"- `[{r['category']}] {r['preference_key']}`: {r['preference_val']} (신뢰도: {r['confidence']}/5)")

        # 3. Memories
        if category in ("ALL", "MEMORY"):
            sql = """
                SELECT project_code, title, content, created_at
                FROM shared_memories
                WHERE title LIKE ? OR content LIKE ?
            """
            params = [q_wildcard, q_wildcard]
            if project_code:
                sql += " AND project_code = ?"
                params.append(project_code)
            sql += " ORDER BY created_at DESC"

            rows = conn.execute(sql, params).fetchall()
            if rows:
                results.append("\n### [공유된 기억 (Memories)]")
                for r in rows:
                    results.append(f"- **[{r['project_code']}] {r['title']}**: {r['content']}")

        if not results:
            return f"검색 결과가 없습니다. (조건: project='{project_code or 'ALL'}', query='{query}', category='{category}')"

        return "\n".join(results)


@mcp.tool()
def archive_session(
    session_title: str,
    project_code: str,
    summary: str,
    session_id: str = "",
    decisions: list[dict] = None,
    preferences: list[dict] = None,
    artifacts: list[str] = None,
    vibe_note: str = "",
    next_first_step: str = "",
) -> str:
    """하나의 대화 세션 전체를 단일 캡슐 데이터(Session Archive)로 묶어 영구 보관합니다.
    - session_title: 세션의 핵심 주제/제목 (예: 'BDS/YDS 언슬롭 및 영수증 장부정리기 구축')
    - project_code: 주 대상 프로젝트 코드 (예: 'RECEIPT-LEDGER', 'BDS', 'YDS')
    - summary: 세션 전체 작업 요약 (3~5줄)
    - decisions: 세션 중 발생한 주요 결정 배열 [{'topic': ..., 'decision': ..., 'rationale': ...}]
    - preferences: 세션 중 확인된 사용자 취향 배열 [{'key': ..., 'val': ...}]
    - artifacts: 생성되거나 수정된 주요 파일/산출물 경로 리스트
    - vibe_note: 세션 분위기 및 감성적 바통
    - next_first_step: 다음 세션 착수 과제
    """
    import json
    actual_id = session_id or datetime.now().strftime("SES-%Y%m%d-%H%M%S")
    dec_json = json.dumps(decisions or [], ensure_ascii=False)
    pref_json = json.dumps(preferences or [], ensure_ascii=False)
    art_json = json.dumps(artifacts or [], ensure_ascii=False)

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO session_archives (
                session_id, project_code, session_title, summary,
                decisions_json, preferences_json, artifacts_json,
                vibe_note, next_first_step
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                session_title = excluded.session_title,
                summary = excluded.summary,
                decisions_json = excluded.decisions_json,
                preferences_json = excluded.preferences_json,
                artifacts_json = excluded.artifacts_json,
                vibe_note = excluded.vibe_note,
                next_first_step = excluded.next_first_step,
                created_at = CURRENT_TIMESTAMP
            """,
            (
                actual_id, project_code, session_title, summary,
                dec_json, pref_json, art_json,
                vibe_note, next_first_step
            )
        )
        conn.commit()

    return f"세션 아카이브 완료: [{actual_id}] '{session_title}' (프로젝트: {project_code})"


@mcp.tool()
def get_session_archive(session_id: str = "", query: str = "", limit: int = 5) -> str:
    """과거에 아카이빙된 세션 캡슐 데이터를 ID나 키워드로 조회합니다."""
    import json
    with get_conn() as conn:
        if session_id:
            row = conn.execute("SELECT * FROM session_archives WHERE session_id = ?", (session_id,)).fetchone()
            if not row:
                return f"세션 ID '{session_id}'를 찾을 수 없습니다."
            rows = [row]
        else:
            q_wildcard = f"%{query}%" if query else "%"
            rows = conn.execute(
                """
                SELECT * FROM session_archives
                WHERE session_title LIKE ? OR summary LIKE ? OR project_code LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (q_wildcard, q_wildcard, q_wildcard, limit)
            ).fetchall()

        if not rows:
            return "조회된 세션 아카이브가 없습니다."

        results = []
        for r in rows:
            results.append(f"## 📦 [세션 아카이브: {r['session_id']}] {r['session_title']}")
            results.append(f"- **프로젝트**: {r['project_code']} | **기록일시**: {r['created_at']}")
            results.append(f"- **세션 요약**:\n  {r['summary']}")
            if r['vibe_note']:
                results.append(f"- **세션 분위기**: {r['vibe_note']}")
            if r['next_first_step']:
                results.append(f"- **다음 첫 액션**: {r['next_first_step']}")

            # JSON Parsing
            decs = json.loads(r['decisions_json'] or "[]")
            if decs:
                results.append("- **주요 합의사항**:")
                for d in decs:
                    results.append(f"  • {d.get('topic')}: {d.get('decision')}")

            arts = json.loads(r['artifacts_json'] or "[]")
            if arts:
                results.append("- **주요 산출물**:")
                for a in arts:
                    results.append(f"  • {a}")
            results.append("")

        return "\n".join(results)


if __name__ == "__main__":
    mcp.run()