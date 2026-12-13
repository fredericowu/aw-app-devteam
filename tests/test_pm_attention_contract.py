"""Contract for evidence-first Project Manager attention."""

from pathlib import Path


def _skill():
    path = Path(__file__).resolve().parents[1] / "skills/aw-agent-project-manager/SKILL.md"
    return " ".join(path.read_text().split())


def test_dossier_guards_precede_ci_manual_and_pr_decisions():
    s = _skill()
    assert s.index("facts_only=true") < s.index("any_run_in_flight") < s.index("green_after_since")
    assert s.index("ci_since") < s.index("Manual step") < s.index("facts.all_prs_merged")
    assert "qa_not_needed=true" in s[s.index("green_after_since"):s.index("Manual step")]
    for condition in ("discovery_complete=true", "all_prs_merged=true", "merged_checks_failing=0",
                      "checks_failing=0", "unresolved_threads=0", "409", "qa-required"):
        assert condition in s[s.index("Manual step"):s.index("## Kick")]


def test_wall_and_park_revalidation():
    s = _skill()
    assert "head_sha" in s and "never a third coder" in s and "resets the count" in s
    assert "LastSweptAt" in s and "Revalidated at" in s and "24 hours" in s
    assert "clear SweepBlock and route" in s and "facts.ask_human.pending" in s
    assert "do not ask again and do not stamp SweepBlock" in s
    assert "product-owner` first" in s and "a product call" not in s


def test_partial_qa_requires_a_linked_replacement_before_closure():
    s = _skill()
    section = s[s.index("**Partial QA"):s.index("## Cards pulled")]
    assert "merged revision" in section and "access or infrastructure" in section
    assert section.index("skipped") < section.index("SplitCard") < section.index("close the original")
    assert "Backlog" in section and "product-owner" in section


def test_still_parked_without_pending_question_ends_the_flow():
    s = _skill()
    parked = s[s.index("**Parked cards**"):s.index("## Kick")]
    assert "facts.ask_human.pending == 0" in parked
    assert 'mark_flow_done(outcome="failed", qa_not_needed=true' in parked
    assert "preserves Need Human" in parked and "without repeating the ask" in parked
    assert "still parked" in s[s.index("## Ending the turn"):]
