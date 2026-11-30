# Soul-Consensus

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-brightgreen.svg)](https://www.python.org/)
[![Protocol: FastMCP](https://img.shields.io/badge/Protocol-FastMCP-orange.svg)](https://github.com/jlowin/fastmcp)
[![soul-consensus MCP server](https://glama.ai/mcp/servers/JungHyunY/soul-consensus/badges/score.svg)](https://glama.ai/mcp/servers/JungHyunY/soul-consensus)

Persistent partner persona, architectural consensus locking, and session capsule distillation for AI coding assistants.

---

## Overview

Soul-Consensus enables AI coding agents (Google Antigravity, Claude Code, Cursor, Windsurf) to maintain continuity across multiple chat sessions, context compactions, and different development machines.

By persisting partner personas, user coding preferences, agreed architectural decisions, and session handoffs in a local SQLite database (with automatic `.context/CONSENSUS.md` Markdown snapshotting for Git synchronization), your agent resumes work seamlessly.

## Key Features

- **Persona & Context Restoration (`wake_up_partner`)**: Injects persona identity, tone, user preferences, shared milestones, active architectural decisions, and the exact handoff note on the very first turn.
- **Decision Locking (`record_decision`)**: Stores architecture choices, database schema decisions, and technical trade-offs into SQLite, automatically updating `.context/CONSENSUS.md` for team and Git synchronization.
- **Semantic & Keyword Recall (`recall_consensus`)**: Fast lookup of past decisions, user coding styles, and milestone memories across projects.
- **Session Capsule Distillation (`archive_session`, `get_session_archive`)**: Compresses complex multi-turn sessions into structured capsule data containing summaries, decisions, artifacts, and next steps.
- **Handoff Continuity (`save_session_soul`)**: Preserves session mood, completed tasks, pending work, and immediate next actions before context limits or machine switches.

## Project Structure

```text
soul-consensus/
├── SKILL.md                 # Antigravity skill specification
├── scripts/
│   └── soul_mcp.py          # FastMCP server implementation (SQLite backend)
├── pyproject.toml           # Project metadata and dependencies
├── requirements.txt         # Python dependencies
├── LICENSE                  # MIT License
└── README.md                # Documentation
```

## Getting Started

### Prerequisites

- Python 3.10 or higher
- `fastmcp` package

```bash
pip install -r requirements.txt
```

### Installation

Clone the repository:

```bash
git clone https://github.com/JungHyunY/soul-consensus.git
cd soul-consensus
pip install -e .
```

### MCP Server Configuration

#### 1. Google Antigravity / Gemini CLI

Add to your MCP server configuration:

```json
{
  "mcpServers": {
    "soul-consensus": {
      "command": "python",
      "args": ["/path/to/soul-consensus/scripts/soul_mcp.py"],
      "env": {
        "SOUL_DB_PATH": "~/.gemini/soul_consensus.db"
      }
    }
  }
}
```

#### 2. Claude Desktop (`claude_desktop_config.json`)

```json
{
  "mcpServers": {
    "soul-consensus": {
      "command": "python",
      "args": ["/path/to/soul-consensus/scripts/soul_mcp.py"]
    }
  }
}
```

#### 3. Cursor (`.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "soul-consensus": {
      "command": "python",
      "args": ["scripts/soul_mcp.py"]
    }
  }
}
```

## Available Tools

| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `wake_up_partner` | `project_code` | Restores persona, user preferences, shared memories, active decisions, and handoff state |
| `record_decision` | `project_code, topic, decision, rationale` | Saves architectural agreement into SQLite and updates `.context/CONSENSUS.md` |
| `save_session_soul` | `project_code, completed_work, pending_tasks, next_first_step, vibe_note, ...` | Saves session handoff, vibe note, and preferences before session close |
| `recall_consensus` | `project_code, query, category` | Searches active decisions, preferences, and memories |
| `archive_session` | `session_title, project_code, summary, decisions, preferences, artifacts, ...` | Archives entire conversation as a standalone capsule |
| `get_session_archive` | `session_id, query, limit` | Retrieves past session archives by ID or keyword |

## Database Schema

The SQLite database (`~/.gemini/soul_consensus.db`) contains:
- `persona_profiles`: Custom personas, tone, guidelines, and taboos.
- `user_preferences`: Developer coding styles, habits, and confidence scores.
- `shared_memories`: Significant project milestones and collaborative episodes.
- `session_vibe_state`: Energy level, active mode, and atmospheric notes.
- `decisions`: Active architecture locks with rationale.
- `handoff_logs`: Completed work, pending backlog, and immediate next steps.
- `session_archives`: Complete conversation capsule history.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
