"""Contract guards for the ``pr-closer`` agent, its skill, scoped gateway
profile, the Manager's dispatch rule and the Project Manager's no-re-arm rule
(card 4305bf3b-9510-818a-856c-d97a466dcc20, design 4305bf3b-9510-812e-bc0b-c1b2469edf5f).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parents[1]
CLOSER = APP_DIR / "skills/aw-agent-pr-closer/SKILL.md"


def _flat(path: Path) -> str:
    return " ".join(path.read_text().split())


@pytest.fixture(scope="module")
def manifest() -> dict:
    return json.loads((APP_DIR / "aw-app.json").read_text())


@pytest.fixture(scope="module")
def agent(manifest) -> dict:
    return next(a for a in manifest["contributes"]["agents"]["agents"] if a["slug"] == "pr-closer")


def test_agent_declaration(manifest, agent):
    assert agent["model_slug"] == "claude-runner-sonnet"
    # AP-MT resolves mcp_config from the AgentConfig and ignores the agent's own
    # (executor._resolve_agent_config), so the scope must live on the config.
    assert agent["agent_config_slug"] == "devteam-pr-closer-config"
    assert "mcp_servers" not in agent and "mcp_config" not in agent
    assert agent["system_prompt_file"] == "prompts/pr-closer.md"
    assert agent.get("group_slug") != "coders"
    assert agent["disable_harness_tools"] is True
    # Narrowest built-ins: Bash only (authenticated gh, pre-approved for gh only). No Read:
    # it could open the mounted gh credential store and the workspace .env. The skill
    # loads through the profile's load_skill tool, not the filesystem.
    assert agent["params"]["builtin_tools"] == ["Bash"]
    assert "Read" not in agent["params"]["allowed_tools"]
    # The runner model sets dangerous_skip_permissions, which bypasses allowed_tools;
    # the closer must opt out so Bash(gh:*) is the only Bash that is approved.
    assert agent["params"]["dangerous_skip_permissions"] is False
    assert agent["params"]["allowed_tools"] == ["Bash(gh:*)", "mcp__pr-closer"]
    cfgs = {c["slug"]: c for c in manifest["contributes"]["agents"]["agent_configs"]}
    cfg = cfgs["devteam-pr-closer-config"]
    assert cfg["mcp_servers"] == [{"name": "pr-closer", "server": "aw-gateway", "profile": "pr-closer"}]
    # authenticated gh stays until the typed tools ship; docker and /tmp are gone
    assert cfg["permissions"] == {"workspace_access": True, "share_network": True,
                                  "github": True, "docker": False, "tmp_access": False}
    assert "kanban_target_status" not in agent
    assert any(s["id"] == "aw-agent-pr-closer" and (APP_DIR / s["path"]).is_file()
               for s in manifest["contributes"]["skills"])
    prompt = (APP_DIR / agent["system_prompt_file"]).read_text()
    assert "load_skill" in prompt and "aw-agent-pr-closer" in prompt
    assert "/opt/aw-workspace/skills" not in prompt
    assert len(prompt.encode()) < 2048


def test_gateway_profile_scopes_exactly_the_closer_tools(manifest):
    # Declared in the manifest (contributes.mcp.profiles), never a hand-written
    # gateway-profiles.json: core renders that file and deletes a hand-written one.
    assert not (APP_DIR / "gateway-profiles.json").exists()
    prof = manifest["contributes"]["mcp"]["profiles"]["pr-closer"]
    allow = set(prof["tools_allow"])
    assert "*" not in "".join(allow) and not any("*" in t for t in allow)
    for tool in ("run_agent_async", "register_callback", "supervise_card",
                 "list_runs", "get_run", "ask_human", "mark_flow_done", "qa_search",
                 "knowledge_search", "set_pr_disposition", "create_kanban_task", "add_kanban_comment",
                 "load_skill"):
        assert tool in allow, tool
    # no scheduling, no cancelling, no secrets, no code or agent admin
    for tool in ("run_monitor_async", "run_monitor_sync", "schedule_wakeup", "cancel_run", "cancel_all_runs", "read_secret",
                 "create_agent", "update_agent", "delete_agent", "update_workspace"):
        assert tool not in allow, tool
    assert set(prof["upstreams"]) == {"aw-kanban", "agents-platform-runners", "aw-knowledgeable", "kb"}


def test_closer_is_a_flow_node_wired_manager_to_coders(manifest):
    g = manifest["contributes"]["agents"]["agent_flows"][0]["graph"]
    assert any(n["id"] == "agent-pr-closer" and n["agent_slug"] == "pr-closer" for n in g["nodes"])
    edges = {(e["source"], e["target"]) for e in g["edges"]}
    assert ("agent-manager", "agent-pr-closer") in edges
    assert ("agent-pr-closer", "group-coders") in edges


def test_closer_binds_to_closing_card_never_the_delivery_card():
    s = _flat(CLOSER)
    assert "`pr-close:<owner>/<repo>#<n>`" in s
    assert "Never bind to, move or `mark_flow_done` the delivery card" in s


def test_closer_never_polls_or_arms_wakeups():
    s = _flat(CLOSER)
    assert "never arm `schedule_wakeup`" in s and "never poll" in s
    assert "call_me_back=true" in s
    assert "No monitor tool exists in this profile" in s and "never poll" in s
    assert "ends in the card-park path below, never in a poll" in s
    assert "run_monitor_async(call_me_back" not in s
    # pending CI has no supported park reason (set_pr_disposition 422s): it must release, not park
    assert 'set_pr_disposition(pr_url, "none")' in s and "never invent one" in s
    assert "CI pending on <head sha>, released" in s
    assert "not a verdict" in s


def test_closer_stop_rules():
    s = _flat(CLOSER)
    for needle in ("**4 fixer runs**", "**10 resumes**", "**3 times**", "**6M tokens**",
                   "list_runs(notion_task_id=<closing card>)"):
        assert needle in s, needle


def test_closer_both_park_paths_end_in_terminal_actions():
    s = _flat(CLOSER)
    human = s[s.index("**Human path**"):s.index("**Card path**")]
    assert 'set_pr_disposition(pr_url, "parked"' in human
    assert 'mark_flow_done(outcome="failed"' in human and "Need Human" in human
    card = s[s.index("**Card path**"):]
    assert "blocking_card=<gap card id>" in card and "supervise_card(<gap card>" in card
    assert "Do NOT `set_blocker` the closing card" in card
    assert s.index("`qa_search`") < s.index("**Human path**")


def test_closer_fixer_dispatch_never_duplicates_and_defers_the_rules():
    s = _flat(CLOSER)
    assert "drop YOUR OWN run and every row whose `source_slug` is `pr-closer`" in s
    assert "NEVER a second dispatch" in s and "Never `register_callback` on a `pr-closer` run" in s
    assert "--commit <headRefOid>" in s and "no run on the current head yet = pending" in s
    assert "load the aw-code-review-response skill and act on PR <url>" in s
    assert "Never inline the review rules" in s and "`attach_pr_to_target`" in s


def test_closer_merges_only_under_exact_conditions_and_files_gaps():
    s = _flat(CLOSER)
    assert "Merge ONLY under exactly these conditions" in s
    assert "`devteam/merge-eligible`" in s and "--match-head-commit <sha>" in s
    assert "do NOT merge; reclassify" in s and "never from the gate JSON" in s
    assert "`gap:<area>:<subject>`" in s and "Never fix silently, never drop" in s
    assert 'mark_flow_done(outcome="success", qa_not_needed=true' in s


def test_closer_does_not_depend_on_precise_cause_sub():
    s = _flat(CLOSER)
    assert "Do not depend on `cause_sub` being precise" in s


def test_manager_dispatches_the_closer_instead_of_a_coder():
    p = _flat(APP_DIR / "skills/aw-manager/pr-closing.md")
    assert 'run_agent_async(slug="pr-closer", notion_task_id=<closing card>' in p
    assert 'target_slug="github-maintenance-plan", call_me_back=false' in p
    assert '`list_runs(notion_task_id=<closing card>, limit=1)`' in p
    assert "At most 2 closers in flight overall and never two on one repo" in p
    assert "`in_flight` / `parked`: owned. No touch." in p
    assert "LAPSED park" in p and "re-dispatching the closer" in p
    assert "NEVER bind the closer to the delivery card" in p
    core = _flat(APP_DIR / "skills/aw-manager/SKILL.md")
    assert "pr-closing.md" in core and "`pr-close:" in core


def test_project_manager_does_not_rearm_on_a_foreign_pending_question():
    s = _flat(APP_DIR / "skills/aw-agent-project-manager/SKILL.md")
    tail = s[s.index("If another session's `ask_human` is already pending"):]
    assert "Do not arm `schedule_wakeup` and do not arm a self-wake `run_monitor_async`" in tail
    assert 'mark_flow_done(outcome="failed"' in tail and "`pr-closer`" in tail
    assert "Keep that question alive and give the turn a supported continuation" not in s
