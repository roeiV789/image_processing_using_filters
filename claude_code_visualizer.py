"""
Claude Code Modes & Agentic Power Visualizer
Flask backend serving an interactive visualization.
Run: python claude_code_visualizer.py  →  open http://127.0.0.1:5000
"""

from flask import Flask, jsonify, render_template_string
import json

app = Flask(__name__)

# ── Data: Modes ────────────────────────────────────────────────────────────────
MODES = [
    {
        "id": "interactive",
        "label": "Interactive Mode",
        "icon": "💬",
        "color": "#4f8ef7",
        "tagline": "The default – a smart pair programmer",
        "description": (
            "You chat back and forth with Claude. Every tool call is shown; "
            "risky actions (git push, file deletion) require your approval. "
            "Best for: exploring code, asking questions, iterative edits."
        ),
        "commands": [],
        "capabilities": [
            "Read & edit files",
            "Run shell commands",
            "Search the codebase",
            "Spawn sub-agents",
            "Ask clarifying questions",
        ],
    },
    {
        "id": "plan",
        "label": "Plan Mode",
        "icon": "📐",
        "color": "#f7944f",
        "tagline": "Think before you act",
        "description": (
            "Triggered with /plan (or EnterPlanMode). Claude reasons through "
            "the full approach and shows you a structured plan BEFORE touching "
            "any file. You approve or redirect. No code changes until you say go."
        ),
        "commands": ["/plan"],
        "capabilities": [
            "Architecture & trade-off analysis",
            "Step-by-step implementation plan",
            "Identifies critical files upfront",
            "No writes until you approve",
            "Ask questions mid-plan",
        ],
    },
    {
        "id": "auto",
        "label": "Auto / Headless Mode",
        "icon": "🤖",
        "color": "#4fc97f",
        "tagline": "Full autonomy – hands off the wheel",
        "description": (
            "Claude runs non-interactively (CLI flag --auto or via SDK). "
            "All pre-approved tools execute without prompts. Designed for "
            "CI pipelines, scheduled agents, and long autonomous tasks."
        ),
        "commands": ["claude --auto", "claude -p 'task'"],
        "capabilities": [
            "No approval prompts",
            "CI/CD pipeline integration",
            "Scheduled / cron agents",
            "Tool allow-list enforced",
            "Returns structured output",
        ],
    },
    {
        "id": "fast",
        "label": "Fast Mode",
        "icon": "⚡",
        "color": "#c44ff7",
        "tagline": "Speed without sacrificing model quality",
        "description": (
            "Toggle with /fast. Uses optimised inference on the current model "
            "(not a smaller model). Great for rapid back-and-forth on simple "
            "edits or lookups where latency matters more than deep reasoning."
        ),
        "commands": ["/fast"],
        "capabilities": [
            "Lower latency responses",
            "Same model, faster output",
            "Good for quick lookups",
            "Toggle on / off anytime",
        ],
    },
]

# ── Data: Agent Types ──────────────────────────────────────────────────────────
AGENTS = [
    {
        "id": "main",
        "label": "Main Claude",
        "role": "Orchestrator",
        "color": "#4f8ef7",
        "description": "Your primary Claude session. Understands the full conversation context, delegates sub-tasks, synthesises results, and reports back to you.",
        "tools": ["All tools", "Spawns sub-agents", "Writes commits", "Manages tasks"],
        "x": 400, "y": 80,
    },
    {
        "id": "explore",
        "label": "Explore Agent",
        "role": "Fast Search",
        "color": "#4fc97f",
        "description": "Read-only scout. Globs, greps, and reads files to answer 'where is X defined' or 'which files reference Y'. Shallow but very fast — use for targeted lookups, not deep analysis.",
        "tools": ["Glob", "Grep", "Read", "WebFetch", "WebSearch"],
        "x": 100, "y": 280,
    },
    {
        "id": "plan",
        "label": "Plan Agent",
        "role": "Architect",
        "color": "#f7944f",
        "description": "Software architect agent. Designs implementation plans, identifies critical files, and considers architectural trade-offs. Returns step-by-step plans without writing any code.",
        "tools": ["All tools except Edit/Write"],
        "x": 280, "y": 320,
    },
    {
        "id": "general",
        "label": "General-Purpose Agent",
        "role": "Researcher & Executor",
        "color": "#f7e24f",
        "description": "The workhorse. Handles complex multi-step research, cross-file investigations, and execution tasks. Has access to all tools including Edit and Write — can change code.",
        "tools": ["All tools", "Can write code", "Can run commands"],
        "x": 460, "y": 320,
    },
    {
        "id": "guide",
        "label": "Claude Code Guide",
        "role": "SDK / API Expert",
        "color": "#f74f7e",
        "description": "Specialist in Claude Code CLI features, the Agent SDK, and the Anthropic API. Spawned automatically when you ask 'how do I configure hooks?' or 'how does tool use work?'.",
        "tools": ["Glob", "Grep", "Read", "WebFetch", "WebSearch"],
        "x": 640, "y": 280,
    },
    {
        "id": "worktree",
        "label": "Isolated Worktree Agent",
        "role": "Safe Experimenter",
        "color": "#4fcff7",
        "description": "Any agent can be launched with isolation='worktree'. It clones the repo into a temp git worktree, works safely in isolation, and the branch is returned. Auto-cleaned if no changes made.",
        "tools": ["Full tool access", "Isolated git branch", "Auto-cleanup"],
        "x": 400, "y": 400,
    },
]

# ── Data: Example Team Workflows ───────────────────────────────────────────────
WORKFLOWS = [
    {
        "id": "feature",
        "title": "Ship a New Feature",
        "steps": [
            {"agent": "main",    "action": "Receives your request, enters Plan Mode"},
            {"agent": "explore", "action": "Scouts codebase — finds relevant files & patterns"},
            {"agent": "plan",    "action": "Designs implementation plan, identifies risks"},
            {"agent": "main",    "action": "Presents plan to you for approval"},
            {"agent": "general", "action": "Implements code in isolated worktree"},
            {"agent": "general", "action": "Runs tests, fixes failures"},
            {"agent": "main",    "action": "Reviews diff, commits, opens PR"},
        ],
    },
    {
        "id": "debug",
        "title": "Debug a Production Bug",
        "steps": [
            {"agent": "main",    "action": "Understands bug report from you"},
            {"agent": "explore", "action": "Finds all files matching the error pattern"},
            {"agent": "explore", "action": "Greps for related log messages & callers"},
            {"agent": "general", "action": "Reproduces issue, identifies root cause"},
            {"agent": "plan",    "action": "Evaluates fix options, recommends safest"},
            {"agent": "main",    "action": "Applies fix, writes regression test"},
        ],
    },
    {
        "id": "refactor",
        "title": "Large-Scale Refactor",
        "steps": [
            {"agent": "plan",    "action": "Audits scope — counts affected files & callsites"},
            {"agent": "explore", "action": "Maps all import chains (parallel with Plan)"},
            {"agent": "general", "action": "Worktree agent A: refactors module layer"},
            {"agent": "general", "action": "Worktree agent B: updates tests (parallel)"},
            {"agent": "guide",   "action": "Checks SDK compat if API surface changes"},
            {"agent": "main",    "action": "Merges worktrees, resolves conflicts, ships"},
        ],
    },
]

# ── Data: Slash Commands ───────────────────────────────────────────────────────
SLASH_COMMANDS = [
    {
        "id": "help",
        "command": "/help",
        "category": "Session",
        "color": "#4f8ef7",
        "description": "Show all available commands and keyboard shortcuts",
        "when_to_use": "When you forget a command name or want to discover new features.",
        "example_prompt": "/help",
        "example_response": "Lists all slash commands, keyboard shortcuts, and their descriptions in the REPL.",
    },
    {
        "id": "clear",
        "command": "/clear",
        "category": "Session",
        "color": "#4f8ef7",
        "description": "Clear the current conversation history (resets the context window)",
        "when_to_use": "When the conversation has grown stale, you want a fresh start, or switching to a different task.",
        "example_prompt": "/clear",
        "example_response": "Context cleared. Starting fresh — what would you like to work on?",
    },
    {
        "id": "compact",
        "command": "/compact",
        "category": "Session",
        "color": "#4f8ef7",
        "description": "Compress the conversation into a summary to free up context space",
        "when_to_use": "During long sessions when context is running low but you still need conversation history.",
        "example_prompt": "/compact",
        "example_response": "Conversation compacted. Summary: refactoring auth module, completed middleware layer, tests pending.",
    },
    {
        "id": "status",
        "command": "/status",
        "category": "Session",
        "color": "#4f8ef7",
        "description": "Show current session status: model, context window usage, and session ID",
        "when_to_use": "To check how much context is remaining or confirm which model is active.",
        "example_prompt": "/status",
        "example_response": "Model: claude-sonnet-4-6 | Context: 42% used (87k / 200k tokens) | Session: abc123",
    },
    {
        "id": "plan",
        "command": "/plan",
        "category": "Code & Review",
        "color": "#f7944f",
        "description": "Enter plan mode — Claude proposes a plan without making any file changes",
        "when_to_use": "Before a complex feature or refactor. Verify the approach before any code is written.",
        "example_prompt": "/plan refactor the auth module to use JWT",
        "example_response": "Plan: 1) Audit current auth.py  2) Add jsonwebtoken  3) Replace middleware…  Approve?",
    },
    {
        "id": "init",
        "command": "/init",
        "category": "Code & Review",
        "color": "#f7944f",
        "description": "Scan the codebase and auto-generate a CLAUDE.md project context file",
        "when_to_use": "First time using Claude Code in a repo, or when the project structure has changed.",
        "example_prompt": "/init",
        "example_response": "Scanned 142 files. Created CLAUDE.md with stack overview, key directories, and test commands.",
    },
    {
        "id": "review",
        "command": "/review",
        "category": "Code & Review",
        "color": "#f7944f",
        "description": "Review all changes on the current git branch against the base branch",
        "when_to_use": "Before opening a PR or whenever you want a structured code review of recent changes.",
        "example_prompt": "/review",
        "example_response": "Reviewing 3 changed files vs main…  Issues: missing validation in api/users.py:42, unused import in utils.py.",
    },
    {
        "id": "config",
        "command": "/config",
        "category": "Config & Info",
        "color": "#c44ff7",
        "description": "Open the interactive configuration dialog to change model, theme, or settings",
        "when_to_use": "To switch models, enable features, or adjust preferences without editing config files.",
        "example_prompt": "/config",
        "example_response": "Opens an interactive dialog: Model | Theme | Max tokens | Auto-approve tools…",
    },
    {
        "id": "memory",
        "command": "/memory",
        "category": "Config & Info",
        "color": "#c44ff7",
        "description": "View and edit persistent memory files (CLAUDE.md, ~/.claude/CLAUDE.md)",
        "when_to_use": "To add a project convention, update preferences, or review what Claude knows about the codebase.",
        "example_prompt": "/memory",
        "example_response": "Opens memory editor: Project CLAUDE.md (142 lines) | Global ~/.claude/CLAUDE.md (18 lines)",
    },
    {
        "id": "fast",
        "command": "/fast",
        "category": "Config & Info",
        "color": "#c44ff7",
        "description": "Toggle fast inference mode on/off for lower-latency responses",
        "when_to_use": "For rapid back-and-forth on simple edits or lookups where speed matters more than deep reasoning.",
        "example_prompt": "/fast",
        "example_response": "Fast mode enabled. Responses will be quicker for simple tasks. Type /fast again to disable.",
    },
]

# ── Data: Terminal Input & Shortcuts ──────────────────────────────────────────
INPUT_FEATURES = {
    "prefixes": [
        {
            "prefix": "!",
            "name": "Shell Command Prefix",
            "color": "#4fc97f",
            "description": "Run any shell command inline without leaving the REPL. The output is shown in context and Claude can read it.",
            "examples": [
                {"cmd": "! git status", "note": "Check working tree before asking Claude to commit"},
                {"cmd": "! npm test", "note": "Run tests so Claude sees the failure output directly"},
                {"cmd": "! ls src/", "note": "List files to orient Claude before a task"},
            ],
        },
        {
            "prefix": "@",
            "name": "File Reference Prefix",
            "color": "#f7944f",
            "description": "Attach the full contents of a file to your message. Claude reads it in context — no copy-pasting needed.",
            "examples": [
                {"cmd": "@src/app.py explain this file", "note": "Ask Claude to explain a specific file"},
                {"cmd": "@package.json what dependencies am I missing?", "note": "Reference config files in questions"},
                {"cmd": "@tests/test_auth.py why is this test failing?", "note": "Share a failing test directly"},
            ],
        },
    ],
    "shortcuts": [
        {"key": "Enter",       "action": "Submit message",           "note": "Sends your prompt to Claude"},
        {"key": "Shift+Enter", "action": "Insert newline",           "note": "Write multi-line prompts without submitting"},
        {"key": "Escape",      "action": "Cancel current operation", "note": "Interrupts a mid-stream response"},
        {"key": "↑ / ↓",       "action": "Navigate message history", "note": "Cycle through your previous prompts"},
        {"key": "Ctrl+C",      "action": "Interrupt running task",   "note": "Hard-stops a long-running tool or command"},
    ],
    "tips": [
        {
            "icon": "↩",
            "title": "Multi-line prompts",
            "body": "Use Shift+Enter to build a detailed multi-line prompt — great for pasting error logs alongside a question.",
        },
        {
            "icon": "|",
            "title": "Piping from stdin (CLI)",
            "body": "Outside the REPL: cat file.py | claude -p \"explain this\" pipes file content directly. Useful for scripting.",
        },
        {
            "icon": "+",
            "title": "Combine ! and @",
            "body": "Use both in one message: run a shell command for context, then reference a file: ! git diff HEAD @src/api.py what changed here?",
        },
    ],
}

# ── Data: CLI Invocation ───────────────────────────────────────────────────────
CLI_INVOCATIONS = [
    {
        "group": "Interactive",
        "color": "#4f8ef7",
        "items": [
            {
                "id": "repl",
                "command": "claude",
                "description": "Start an interactive REPL session",
                "detail": "Launches the full Claude Code interface in your terminal. All slash commands, shortcuts, and multi-turn conversation available.",
                "example_context": "Your everyday entry point — open a terminal in your project root and type claude.",
            },
            {
                "id": "continue",
                "command": "claude --continue",
                "description": "Resume the most recent conversation",
                "detail": "Picks up exactly where you left off, including all prior context. Session history is persisted to disk.",
                "example_context": "Closed your terminal mid-refactor? Run this to pick right back up.",
            },
            {
                "id": "resume",
                "command": "claude --resume <session-id>",
                "description": "Resume a specific past session by ID",
                "detail": "Each session has a unique ID shown in /status. Jump back to any earlier conversation.",
                "example_context": "Juggling multiple features? Keep separate sessions and resume each by ID.",
            },
        ],
    },
    {
        "group": "Scripting",
        "color": "#4fc97f",
        "items": [
            {
                "id": "oneshot",
                "command": "claude -p \"task description\"",
                "description": "Run a single non-interactive task and exit",
                "detail": "The -p flag runs Claude headlessly. Perfect for Makefiles, pre-commit hooks, or quick one-off shell tasks.",
                "example_context": "make review: claude -p \"review my staged changes and list issues\"",
            },
            {
                "id": "pipe",
                "command": "cat file.py | claude -p \"summarize\"",
                "description": "Pipe stdin content as input",
                "detail": "Combine Unix pipes with -p to feed file content, command output, or log data to Claude without temp files.",
                "example_context": "git diff HEAD | claude -p \"write a commit message for these changes\"",
            },
        ],
    },
    {
        "group": "Output Control",
        "color": "#c44ff7",
        "items": [
            {
                "id": "print",
                "command": "claude -p \"task\" --print",
                "description": "Suppress spinner, print plain output",
                "detail": "Disables the animated spinner and interactive UI. Output is clean text, suitable for capturing in shell scripts.",
                "example_context": "result=$(claude -p \"generate a test name for login\" --print)",
            },
            {
                "id": "json",
                "command": "claude -p \"task\" --output-format json",
                "description": "Return structured JSON output",
                "detail": "Claude responds in machine-readable JSON. Useful when you need to parse results or pipe into jq.",
                "example_context": "claude -p \"list files needing tests\" --output-format json | jq '.files[]'",
            },
        ],
    },
]

# ── Routes ─────────────────────────────────────────────────────────────────────
@app.route("/api/modes")
def api_modes():
    return jsonify(MODES)

@app.route("/api/agents")
def api_agents():
    return jsonify(AGENTS)

@app.route("/api/workflows")
def api_workflows():
    return jsonify(WORKFLOWS)

@app.route("/api/slash-commands")
def api_slash_commands():
    return jsonify(SLASH_COMMANDS)

@app.route("/api/input-features")
def api_input_features():
    return jsonify(INPUT_FEATURES)

@app.route("/api/cli-invocations")
def api_cli_invocations():
    return jsonify(CLI_INVOCATIONS)

@app.route("/")
def index():
    return render_template_string(HTML_PAGE)

# ── HTML / JS / CSS (self-contained) ──────────────────────────────────────────
HTML_PAGE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Claude Code — Modes & Agentic Power</title>
<style>
  :root {
    --bg: #0d1117;
    --surface: #161b22;
    --surface2: #21262d;
    --border: #30363d;
    --text: #e6edf3;
    --muted: #8b949e;
    --accent: #4f8ef7;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: 'Segoe UI', system-ui, sans-serif; min-height: 100vh; }

  /* ── Header ── */
  header { padding: 2rem 2.5rem 1rem; border-bottom: 1px solid var(--border); }
  header h1 { font-size: 1.6rem; font-weight: 700; color: var(--text); }
  header h1 span { color: var(--accent); }
  header p  { color: var(--muted); margin-top: .35rem; font-size: .9rem; }

  /* ── Nav tabs ── */
  nav { display: flex; gap: .5rem; padding: 1rem 2.5rem 0; border-bottom: 1px solid var(--border); }
  nav button {
    background: none; border: none; color: var(--muted); font-size: .9rem;
    padding: .5rem 1rem; cursor: pointer; border-bottom: 2px solid transparent;
    transition: all .2s;
  }
  nav button.active { color: var(--text); border-bottom-color: var(--accent); }
  nav button:hover:not(.active) { color: var(--text); }

  /* ── Sections ── */
  section { display: none; padding: 2rem 2.5rem; }
  section.visible { display: block; }

  /* ── Mode Cards ── */
  .mode-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1.2rem; }
  .mode-card {
    background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
    padding: 1.4rem; cursor: pointer; transition: transform .15s, box-shadow .15s;
    position: relative; overflow: hidden;
  }
  .mode-card::before {
    content: ''; position: absolute; top: 0; left: 0; right: 0; height: 3px;
    background: var(--card-color);
  }
  .mode-card:hover { transform: translateY(-3px); box-shadow: 0 6px 24px rgba(0,0,0,.4); }
  .mode-card.selected { background: var(--surface2); box-shadow: 0 0 0 2px var(--card-color), 0 6px 24px rgba(0,0,0,.4); transform: translateY(-3px); }
  .mode-card .icon { font-size: 2rem; margin-bottom: .6rem; }
  .mode-card h3 { font-size: 1.05rem; margin-bottom: .2rem; }
  .mode-card .tagline { color: var(--muted); font-size: .8rem; margin-bottom: .8rem; }
  .mode-card p { font-size: .85rem; color: #c9d1d9; line-height: 1.55; margin-bottom: 1rem; }
  .mode-card .caps { list-style: none; }
  .mode-card .caps li { font-size: .8rem; color: var(--muted); padding: .18rem 0; }
  .mode-card .caps li::before { content: '✓ '; color: var(--card-color); }
  .mode-card .cmd-list { display: flex; flex-wrap: wrap; gap: .4rem; margin-top: .8rem; }
  .mode-card .cmd { background: var(--surface2); border: 1px solid var(--border);
    border-radius: 4px; padding: .2rem .55rem; font-family: monospace; font-size: .78rem; color: var(--card-color); }

  /* ── Agent Network (SVG) ── */
  #agent-section { max-width: 900px; margin: 0 auto; }
  #agent-section h2 { font-size: 1.2rem; margin-bottom: .4rem; }
  #agent-section .subtitle { color: var(--muted); font-size: .85rem; margin-bottom: 1.5rem; }
  svg#agent-graph { width: 100%; height: 480px; background: var(--surface); border-radius: 12px; border: 1px solid var(--border); }
  .agent-node circle { stroke-width: 2.5; cursor: pointer; transition: r .15s; }
  .agent-node text { font-size: 11px; fill: #e6edf3; pointer-events: none; text-anchor: middle; }
  .agent-node .role-label { font-size: 9px; fill: var(--muted); }
  .agent-edge { stroke: var(--border); stroke-width: 1.5; fill: none; marker-end: url(#arrow); }
  #agent-tooltip {
    position: absolute; background: var(--surface2); border: 1px solid var(--border);
    border-radius: 8px; padding: .9rem 1.1rem; max-width: 300px; font-size: .82rem;
    pointer-events: none; opacity: 0; transition: opacity .2s; z-index: 100;
  }
  #agent-tooltip h4 { margin-bottom: .3rem; color: var(--text); }
  #agent-tooltip .role { color: var(--muted); font-size: .75rem; margin-bottom: .5rem; }
  #agent-tooltip p { color: #c9d1d9; line-height: 1.5; margin-bottom: .5rem; }
  #agent-tooltip ul { list-style: none; }
  #agent-tooltip ul li { color: var(--muted); font-size: .78rem; padding: .1rem 0; }
  #agent-tooltip ul li::before { content: '→ '; }

  /* ── Workflow ── */
  .wf-tabs { display: flex; gap: .5rem; margin-bottom: 1.4rem; flex-wrap: wrap; }
  .wf-tab {
    background: var(--surface2); border: 1px solid var(--border); border-radius: 6px;
    padding: .4rem .9rem; cursor: pointer; font-size: .85rem; color: var(--muted); transition: all .15s;
  }
  .wf-tab.active { background: var(--accent); border-color: var(--accent); color: #fff; }
  .wf-steps { display: flex; flex-direction: column; gap: .6rem; }
  .wf-step {
    display: flex; align-items: flex-start; gap: .9rem;
    background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: .8rem 1.1rem;
    animation: fadeIn .3s ease;
  }
  .wf-step.highlight { border-color: var(--step-color); }
  .wf-badge {
    width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center;
    justify-content: center; font-size: .7rem; font-weight: 700; flex-shrink: 0;
    color: #0d1117; background: var(--step-color);
  }
  .wf-step .content { flex: 1; }
  .wf-step .agent-name { font-size: .78rem; font-weight: 600; color: var(--step-color); }
  .wf-step .action { font-size: .85rem; color: #c9d1d9; margin-top: .1rem; }

  /* ── Concepts quick-ref ── */
  .concept-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 1rem; }
  .concept-card {
    background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 1.1rem;
  }
  .concept-card h4 { font-size: .95rem; margin-bottom: .4rem; color: var(--accent); }
  .concept-card p { font-size: .82rem; color: #c9d1d9; line-height: 1.6; }
  .concept-card code { background: var(--surface2); padding: .1rem .35rem; border-radius: 3px;
    font-family: monospace; font-size: .8rem; color: #f7944f; }

  @keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
  .section-title { font-size: 1.15rem; margin-bottom: .4rem; }
  .section-sub { color: var(--muted); font-size: .85rem; margin-bottom: 1.5rem; }

  /* ── Slash Commands tab ── */
  .group-header {
    font-size: .8rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: .08em; color: var(--muted); margin-bottom: .75rem;
  }
  .cmd-grid {
    display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: .9rem;
  }
  .slash-card {
    background: var(--surface); border: 1px solid var(--border); border-radius: 9px;
    padding: 1.1rem 1.2rem; cursor: pointer; position: relative; overflow: hidden;
    transition: transform .15s, box-shadow .15s;
  }
  .slash-card::before {
    content: ''; position: absolute; top: 0; left: 0; right: 0; height: 3px;
    background: var(--card-color);
  }
  .slash-card:hover { transform: translateY(-2px); box-shadow: 0 4px 18px rgba(0,0,0,.35); }
  .slash-card.active { background: var(--surface2); box-shadow: 0 0 0 2px var(--card-color); }
  .slash-card .sc-cmd { font-family: monospace; font-size: 1rem; font-weight: 700; color: var(--card-color); margin-bottom: .35rem; }
  .slash-card .sc-desc { font-size: .82rem; color: #c9d1d9; line-height: 1.5; }
  .slash-card .sc-when { font-size: .76rem; color: var(--muted); margin-top: .5rem; }
  .cmd-demo-panel {
    margin-top: 1.4rem; background: var(--surface); border: 1px solid var(--border);
    border-radius: 9px; padding: 1.2rem 1.5rem; animation: fadeIn .25s ease;
  }
  .cmd-demo-panel h4 { font-size: .9rem; color: var(--accent); margin-bottom: .6rem; }
  .demo-row { display: flex; gap: 1rem; flex-wrap: wrap; margin-top: .5rem; }
  .demo-box {
    flex: 1; min-width: 200px; background: var(--surface2); border: 1px solid var(--border);
    border-radius: 6px; padding: .7rem .9rem;
  }
  .demo-box .label { font-size: .7rem; color: var(--muted); text-transform: uppercase; letter-spacing: .07em; margin-bottom: .3rem; }
  .demo-box .value { font-family: monospace; font-size: .82rem; color: #c9d1d9; }

  /* ── Input & Shortcuts tab ── */
  .input-two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 2rem; }
  @media (max-width: 700px) { .input-two-col { grid-template-columns: 1fr; } }
  .prefix-block {
    background: var(--surface); border: 1px solid var(--border); border-radius: 9px;
    padding: 1.2rem; margin-bottom: 1.2rem;
  }
  .prefix-block .pb-header { display: flex; align-items: center; gap: .7rem; margin-bottom: .6rem; }
  .prefix-badge {
    font-family: monospace; font-size: 1.3rem; font-weight: 700; color: #0d1117;
    background: var(--pb-color); width: 2rem; height: 2rem; border-radius: 6px;
    display: flex; align-items: center; justify-content: center; flex-shrink: 0;
  }
  .prefix-block h4 { font-size: .95rem; }
  .prefix-block .pb-desc { font-size: .83rem; color: #c9d1d9; line-height: 1.55; margin-bottom: .9rem; }
  .prefix-examples { display: flex; flex-direction: column; gap: .5rem; }
  .pe-row { background: var(--surface2); border: 1px solid var(--border); border-radius: 6px; padding: .55rem .8rem; }
  .pe-row .pe-cmd { font-family: monospace; font-size: .82rem; color: var(--pb-color); margin-bottom: .15rem; }
  .pe-row .pe-note { font-size: .75rem; color: var(--muted); }
  .shortcut-table { width: 100%; border-collapse: collapse; margin-bottom: 1.2rem; }
  .shortcut-table th { text-align: left; font-size: .72rem; color: var(--muted); text-transform: uppercase;
    letter-spacing: .07em; padding: .4rem .7rem; border-bottom: 1px solid var(--border); }
  .shortcut-table td { padding: .55rem .7rem; font-size: .83rem; border-bottom: 1px solid var(--border); }
  .shortcut-table td:first-child { font-family: monospace; color: var(--accent); font-weight: 600; white-space: nowrap; }
  .shortcut-table td:last-child { color: var(--muted); font-size: .77rem; }
  .shortcut-table tr:last-child td { border-bottom: none; }
  .tips-panel { display: flex; flex-direction: column; gap: .75rem; margin-top: .5rem; }
  .tip-card {
    background: var(--surface); border: 1px solid var(--border); border-radius: 7px;
    padding: .8rem 1rem; display: flex; gap: .8rem; align-items: flex-start;
  }
  .tip-icon { font-size: 1.1rem; flex-shrink: 0; color: var(--accent); min-width: 1.4rem; text-align: center; }
  .tip-card h5 { font-size: .83rem; font-weight: 600; margin-bottom: .2rem; }
  .tip-card p  { font-size: .8rem; color: #c9d1d9; line-height: 1.55; }

  /* ── CLI Invocation tab ── */
  .cli-group { margin-bottom: 2rem; }
  .cli-group-header { display: flex; align-items: center; gap: .6rem; margin-bottom: .9rem; }
  .cli-group-dot { width: 10px; height: 10px; border-radius: 50%; background: var(--grp-color); flex-shrink: 0; }
  .cli-group-header h3 { font-size: .95rem; font-weight: 700; }
  .cli-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: .9rem; }
  .cli-card {
    background: var(--surface); border: 1px solid var(--border); border-radius: 9px;
    padding: 1.1rem 1.2rem; position: relative; overflow: hidden;
  }
  .cli-card::before {
    content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 3px;
    background: var(--grp-color);
  }
  .cc-cmd {
    font-family: monospace; font-size: .88rem; color: #4fc97f;
    background: var(--surface2); border: 1px solid var(--border);
    border-radius: 5px; padding: .4rem .7rem; margin-bottom: .7rem;
    display: flex; justify-content: space-between; align-items: center;
  }
  .cc-copy {
    font-size: .7rem; color: var(--muted); cursor: pointer; user-select: none;
    padding: .15rem .4rem; border: 1px solid var(--border); border-radius: 4px;
    background: var(--bg); transition: color .15s; flex-shrink: 0;
  }
  .cc-copy:hover { color: var(--accent); }
  .cc-desc { font-size: .9rem; font-weight: 600; margin-bottom: .35rem; }
  .cc-detail { font-size: .82rem; color: #c9d1d9; line-height: 1.55; margin-bottom: .6rem; }
  .cc-example { font-size: .77rem; color: var(--muted); font-style: italic; padding-top: .5rem; border-top: 1px solid var(--border); }
</style>
</head>
<body>

<header>
  <h1>Claude <span>Code</span> — Modes & Agentic Power</h1>
  <p>Interactive guide to operating modes, agent types, and multi-agent team workflows</p>
</header>

<nav>
  <button class="active" onclick="showTab('modes')">Modes</button>
  <button onclick="showTab('agents')">Agent Network</button>
  <button onclick="showTab('workflows')">Team Workflows</button>
  <button onclick="showTab('concepts')">Key Concepts</button>
  <button onclick="showTab('slash-commands')">Slash Commands</button>
  <button onclick="showTab('input-tips')">Input &amp; Shortcuts</button>
  <button onclick="showTab('cli-invoke')">CLI Invocation</button>
</nav>

<!-- MODES -->
<section id="modes" class="visible">
  <h2 class="section-title">Operating Modes</h2>
  <p class="section-sub">Claude Code has four distinct operating modes. Click a card to highlight it.</p>
  <div class="mode-grid" id="mode-grid"></div>
</section>

<!-- AGENT NETWORK -->
<section id="agents">
  <div id="agent-section">
    <h2>Agent Network</h2>
    <p class="subtitle">The main Claude orchestrates a team of specialised sub-agents. Hover any node.</p>
    <svg id="agent-graph">
      <defs>
        <marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
          <path d="M0,0 L0,6 L8,3 z" fill="#30363d"/>
        </marker>
      </defs>
    </svg>
  </div>
  <div id="agent-tooltip"></div>
</section>

<!-- WORKFLOWS -->
<section id="workflows">
  <h2 class="section-title">Team Workflows</h2>
  <p class="section-sub">Real examples of how multiple agents collaborate to finish complex tasks.</p>
  <div class="wf-tabs" id="wf-tabs"></div>
  <div class="wf-steps" id="wf-steps"></div>
</section>

<!-- CONCEPTS -->
<section id="concepts">
  <h2 class="section-title">Key Concepts</h2>
  <p class="section-sub">The building blocks of agentic power in Claude Code.</p>
  <div class="concept-grid" id="concept-grid"></div>
</section>

<!-- SLASH COMMANDS -->
<section id="slash-commands">
  <h2 class="section-title">Slash Commands</h2>
  <p class="section-sub">Commands you type inside the Claude Code REPL. Click any card to see an example.</p>
  <div>
    <h3 class="group-header">Session</h3>
    <div class="cmd-grid" id="cmd-grid-session"></div>
  </div>
  <div style="margin-top:1.8rem;">
    <h3 class="group-header">Code &amp; Review</h3>
    <div class="cmd-grid" id="cmd-grid-code"></div>
  </div>
  <div style="margin-top:1.8rem;">
    <h3 class="group-header">Config &amp; Info</h3>
    <div class="cmd-grid" id="cmd-grid-config"></div>
  </div>
  <div class="cmd-demo-panel" id="cmd-demo" style="display:none;"></div>
</section>

<!-- INPUT & SHORTCUTS -->
<section id="input-tips">
  <h2 class="section-title">Terminal Input &amp; Shortcuts</h2>
  <p class="section-sub">Special prefixes, keyboard shortcuts, and tips for the Claude Code REPL.</p>
  <div class="input-two-col">
    <div id="prefix-blocks"></div>
    <div>
      <h3 class="group-header" style="margin-bottom:.9rem;">Keyboard Shortcuts</h3>
      <table class="shortcut-table" id="shortcut-table"></table>
      <div class="tips-panel" id="tips-panel"></div>
    </div>
  </div>
</section>

<!-- CLI INVOCATION -->
<section id="cli-invoke">
  <h2 class="section-title">CLI Invocation</h2>
  <p class="section-sub">How to call <code style="color:#4fc97f;background:var(--surface2);padding:.15rem .4rem;border-radius:3px;">claude</code> from your system shell for different workflows.</p>
  <div id="cli-groups"></div>
</section>

<script>
// ── Tab routing ────────────────────────────────────────────────────────────────
function showTab(id) {
  document.querySelectorAll('section').forEach(s => s.classList.remove('visible'));
  document.getElementById(id).classList.add('visible');
  const ALL_TABS = ['modes','agents','workflows','concepts','slash-commands','input-tips','cli-invoke'];
  document.querySelectorAll('nav button').forEach((b, i) => {
    b.classList.toggle('active', ALL_TABS[i] === id);
  });
  if (id === 'agents' && !window._graphBuilt) buildGraph();
}

// ── Modes ──────────────────────────────────────────────────────────────────────
async function buildModes() {
  const modes = await fetch('/api/modes').then(r => r.json());
  const grid = document.getElementById('mode-grid');
  modes.forEach(m => {
    const card = document.createElement('div');
    card.className = 'mode-card';
    card.style.setProperty('--card-color', m.color);
    card.innerHTML = `
      <div class="icon">${m.icon}</div>
      <h3>${m.label}</h3>
      <div class="tagline">${m.tagline}</div>
      <p>${m.description}</p>
      <ul class="caps">${m.capabilities.map(c => `<li>${c}</li>`).join('')}</ul>
      ${m.commands.length ? `<div class="cmd-list">${m.commands.map(c => `<span class="cmd">${c}</span>`).join('')}</div>` : ''}
    `;
    card.onclick = () => {
      const alreadySelected = card.classList.contains('selected');
      document.querySelectorAll('.mode-card').forEach(c => c.classList.remove('selected'));
      if (!alreadySelected) card.classList.add('selected');
    };
    grid.appendChild(card);
  });
}

// ── Agent Graph (SVG) ─────────────────────────────────────────────────────────
async function buildGraph() {
  window._graphBuilt = true;
  const agents = await fetch('/api/agents').then(r => r.json());
  const svg = document.getElementById('agent-graph');
  const W = svg.clientWidth || 820;
  const H = 480;

  // scale positions (designed for 820×480 viewport)
  const scaleX = W / 820;
  const scaleY = H / 480;

  const positioned = agents.map(a => ({
    ...a,
    sx: a.x * scaleX,
    sy: a.y * scaleY,
  }));

  // edges: main → everyone; worktree ← general
  const edges = [
    {from:'main', to:'explore'},
    {from:'main', to:'plan'},
    {from:'main', to:'general'},
    {from:'main', to:'guide'},
    {from:'general', to:'worktree'},
  ];

  const ns = 'http://www.w3.org/2000/svg';
  const byId = {};
  positioned.forEach(a => byId[a.id] = a);

  // draw edges first (behind nodes)
  edges.forEach(e => {
    const a = byId[e.from], b = byId[e.to];
    const path = document.createElementNS(ns, 'path');
    const mx = (a.sx + b.sx) / 2;
    const my = (a.sy + b.sy) / 2 - 20;
    path.setAttribute('d', `M${a.sx},${a.sy} Q${mx},${my} ${b.sx},${b.sy}`);
    path.setAttribute('class', 'agent-edge');
    svg.appendChild(path);
  });

  // draw nodes
  const tooltip = document.getElementById('agent-tooltip');
  positioned.forEach(agent => {
    const g = document.createElementNS(ns, 'g');
    g.setAttribute('class', 'agent-node');
    g.setAttribute('transform', `translate(${agent.sx},${agent.sy})`);

    const r = agent.id === 'main' ? 36 : 28;

    const circle = document.createElementNS(ns, 'circle');
    circle.setAttribute('r', r);
    circle.setAttribute('fill', agent.id === 'main' ? agent.color : '#161b22');
    circle.setAttribute('stroke', agent.color);
    g.appendChild(circle);

    // icon/label
    const text = document.createElementNS(ns, 'text');
    text.setAttribute('dy', '-4');
    text.textContent = agent.label.split(' ')[0];
    g.appendChild(text);

    const role = document.createElementNS(ns, 'text');
    role.setAttribute('class', 'role-label');
    role.setAttribute('dy', '10');
    role.textContent = agent.role;
    g.appendChild(role);

    // tooltip
    g.addEventListener('mouseenter', ev => {
      tooltip.innerHTML = `
        <h4>${agent.label}</h4>
        <div class="role">${agent.role}</div>
        <p>${agent.description}</p>
        <ul>${agent.tools.map(t => `<li>${t}</li>`).join('')}</ul>
      `;
      tooltip.style.opacity = '1';
    });
    g.addEventListener('mousemove', ev => {
      const rect = svg.getBoundingClientRect();
      let left = ev.clientX - rect.left + 16;
      let top  = ev.clientY - rect.top  - 20;
      if (left + 320 > W) left = ev.clientX - rect.left - 330;
      tooltip.style.left = left + 'px';
      tooltip.style.top  = top  + 'px';
    });
    g.addEventListener('mouseleave', () => { tooltip.style.opacity = '0'; });

    svg.appendChild(g);
  });
}

// ── Workflows ──────────────────────────────────────────────────────────────────
const AGENT_COLORS = {
  main:'#4f8ef7', explore:'#4fc97f', plan:'#f7944f',
  general:'#f7e24f', guide:'#f74f7e', worktree:'#4fcff7'
};
const AGENT_ABBR = {
  main:'MC', explore:'EX', plan:'PL', general:'GP', guide:'CG', worktree:'WK'
};

async function buildWorkflows() {
  const workflows = await fetch('/api/workflows').then(r => r.json());
  const tabs = document.getElementById('wf-tabs');
  const steps = document.getElementById('wf-steps');

  function render(wf) {
    steps.innerHTML = '';
    wf.steps.forEach((s, i) => {
      const color = AGENT_COLORS[s.agent] || '#8b949e';
      const div = document.createElement('div');
      div.className = 'wf-step';
      div.style.setProperty('--step-color', color);
      div.innerHTML = `
        <div class="wf-badge">${AGENT_ABBR[s.agent] || '??'}</div>
        <div class="content">
          <div class="agent-name">${s.agent.charAt(0).toUpperCase()+s.agent.slice(1)} Agent</div>
          <div class="action">${s.action}</div>
        </div>
      `;
      setTimeout(() => steps.appendChild(div), i * 80);
    });
  }

  workflows.forEach((wf, i) => {
    const btn = document.createElement('button');
    btn.className = 'wf-tab' + (i === 0 ? ' active' : '');
    btn.textContent = wf.title;
    btn.onclick = () => {
      tabs.querySelectorAll('.wf-tab').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      render(wf);
    };
    tabs.appendChild(btn);
  });

  render(workflows[0]);
}

// ── Concepts ───────────────────────────────────────────────────────────────────
const CONCEPTS = [
  {
    title: "Spawning Sub-Agents",
    body: `The main Claude calls the <code>Agent</code> tool with a <code>subagent_type</code> and a self-contained prompt. The sub-agent runs in its own context and returns a single result message.`,
  },
  {
    title: "Parallel Execution",
    body: `Multiple <code>Agent</code> tool calls in the same response run simultaneously. Claude uses this to split independent work — e.g. one agent searches the backend while another reads the frontend.`,
  },
  {
    title: "Background Agents",
    body: `Pass <code>run_in_background: true</code> to an Agent call to fire-and-forget. You're notified when it finishes. The main Claude continues working on other tasks in parallel.`,
  },
  {
    title: "Worktree Isolation",
    body: `Setting <code>isolation: 'worktree'</code> clones the repo into a temporary git branch. The agent can break things safely. If it made no changes the branch is auto-deleted.`,
  },
  {
    title: "Plan Mode ( /plan )",
    body: `Claude enters a read-only reasoning phase. It uses <code>EnterPlanMode</code> / <code>ExitPlanMode</code> internally. No files are changed until you approve the plan.`,
  },
  {
    title: "Tool Allow-Lists",
    body: `In <code>.claude/settings.json</code> you can pre-approve specific bash commands or tools so Claude never needs to prompt you for those actions — perfect for auto/CI mode.`,
  },
  {
    title: "Hooks",
    body: `Shell commands wired to Claude Code events (tool call start/end, session stop). Configure in <code>settings.json</code>. Useful for running linters, sending notifications, or auto-staging files.`,
  },
  {
    title: "CLAUDE.md",
    body: `Project-level instructions Claude reads at startup. Use it to define conventions, off-limits paths, preferred patterns, and project context so you don't repeat yourself every session.`,
  },
];

function buildConcepts() {
  const grid = document.getElementById('concept-grid');
  CONCEPTS.forEach(c => {
    const card = document.createElement('div');
    card.className = 'concept-card';
    card.innerHTML = `<h4>${c.title}</h4><p>${c.body}</p>`;
    grid.appendChild(card);
  });
}

// ── Slash Commands ─────────────────────────────────────────────────────────────
async function buildSlashCommands() {
  const commands = await fetch('/api/slash-commands').then(r => r.json());
  const GRIDS = {
    'Session':       document.getElementById('cmd-grid-session'),
    'Code & Review': document.getElementById('cmd-grid-code'),
    'Config & Info': document.getElementById('cmd-grid-config'),
  };
  const demo = document.getElementById('cmd-demo');

  commands.forEach(cmd => {
    const grid = GRIDS[cmd.category];
    if (!grid) return;
    const card = document.createElement('div');
    card.className = 'slash-card';
    card.style.setProperty('--card-color', cmd.color);
    card.innerHTML = `
      <div class="sc-cmd">${cmd.command}</div>
      <div class="sc-desc">${cmd.description}</div>
      <div class="sc-when">When: ${cmd.when_to_use}</div>
    `;
    card.onclick = () => {
      const already = card.classList.contains('active');
      document.querySelectorAll('.slash-card').forEach(c => c.classList.remove('active'));
      if (already) { demo.style.display = 'none'; return; }
      card.classList.add('active');
      demo.style.display = 'block';
      demo.innerHTML = `
        <h4>Example: ${cmd.command}</h4>
        <div class="demo-row">
          <div class="demo-box">
            <div class="label">You type</div>
            <div class="value">${cmd.example_prompt}</div>
          </div>
          <div class="demo-box">
            <div class="label">Claude responds</div>
            <div class="value">${cmd.example_response}</div>
          </div>
        </div>
      `;
      demo.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    };
    grid.appendChild(card);
  });
}

// ── Input & Shortcuts ──────────────────────────────────────────────────────────
async function buildInputTips() {
  const data = await fetch('/api/input-features').then(r => r.json());
  const prefixBlocks = document.getElementById('prefix-blocks');
  const shortcutTable = document.getElementById('shortcut-table');
  const tipsPanel = document.getElementById('tips-panel');

  data.prefixes.forEach(p => {
    const block = document.createElement('div');
    block.className = 'prefix-block';
    block.style.setProperty('--pb-color', p.color);
    block.innerHTML = `
      <div class="pb-header">
        <div class="prefix-badge">${p.prefix}</div>
        <h4>${p.name}</h4>
      </div>
      <div class="pb-desc">${p.description}</div>
      <div class="prefix-examples">
        ${p.examples.map(e => `
          <div class="pe-row">
            <div class="pe-cmd">${e.cmd}</div>
            <div class="pe-note">${e.note}</div>
          </div>`).join('')}
      </div>
    `;
    prefixBlocks.appendChild(block);
  });

  shortcutTable.innerHTML = `
    <thead><tr><th>Key</th><th>Action</th><th>Notes</th></tr></thead>
    <tbody>
      ${data.shortcuts.map(s => `
        <tr>
          <td>${s.key}</td>
          <td>${s.action}</td>
          <td>${s.note}</td>
        </tr>`).join('')}
    </tbody>
  `;

  data.tips.forEach(t => {
    const card = document.createElement('div');
    card.className = 'tip-card';
    card.innerHTML = `
      <div class="tip-icon">${t.icon}</div>
      <div>
        <h5>${t.title}</h5>
        <p>${t.body}</p>
      </div>
    `;
    tipsPanel.appendChild(card);
  });
}

// ── CLI Invocation ─────────────────────────────────────────────────────────────
async function buildCliInvocations() {
  const groups = await fetch('/api/cli-invocations').then(r => r.json());
  const container = document.getElementById('cli-groups');

  groups.forEach(grp => {
    const section = document.createElement('div');
    section.className = 'cli-group';
    section.style.setProperty('--grp-color', grp.color);
    section.innerHTML = `
      <div class="cli-group-header">
        <div class="cli-group-dot"></div>
        <h3>${grp.group}</h3>
      </div>
      <div class="cli-cards"></div>
    `;
    container.appendChild(section);
    const cards = section.querySelector('.cli-cards');

    grp.items.forEach(item => {
      const card = document.createElement('div');
      card.className = 'cli-card';
      card.innerHTML = `
        <div class="cc-cmd">
          <span>${item.command}</span>
          <span class="cc-copy">copy</span>
        </div>
        <div class="cc-desc">${item.description}</div>
        <div class="cc-detail">${item.detail}</div>
        <div class="cc-example">e.g. ${item.example_context}</div>
      `;
      card.querySelector('.cc-copy').onclick = (e) => {
        e.stopPropagation();
        navigator.clipboard.writeText(item.command).then(() => {
          const btn = card.querySelector('.cc-copy');
          btn.textContent = 'copied!';
          btn.style.color = 'var(--accent)';
          setTimeout(() => { btn.textContent = 'copy'; btn.style.color = ''; }, 1500);
        });
      };
      cards.appendChild(card);
    });
  });
}

// ── Init ───────────────────────────────────────────────────────────────────────
buildModes();
buildWorkflows();
buildConcepts();
buildSlashCommands();
buildInputTips();
buildCliInvocations();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    print("Claude Code Visualizer -> http://127.0.0.1:5000")
    app.run(debug=True, port=5000)
