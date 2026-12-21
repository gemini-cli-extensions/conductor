"""Offline checks for the workflow.md setup template (CON-32, CON-26)."""

from __future__ import annotations

from pathlib import Path
import re

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "workflow.md"

_REQUIRED_HEADINGS = (
    "## Guiding Principles",
    "## Spec Review (goldfish pass)",
    "## Task Workflow",
    "### Standard Task Workflow",
    "### Task Correction & Plan Amendment Workflows",
    "### Phase Completion Verification and Checkpointing Protocol",
    "### Quality Gates",
    "### Finishing a Track",
    "## Execution Mode Selection",
    "## Definition of Done",
)

_STANDARD_WORKFLOW_STEPS = (
    "1.  **Select Task:**",
    "2.  **Mark In Progress:**",
    "3.  **Write Failing Tests (Red Phase):**",
    "4.  **Implement to Pass Tests (Green Phase):**",
    "5.  **Refactor (Optional but Recommended):**",
    "6.  **Verify Coverage:**",
    "7.  **Document Deviations:**",
    "8.  **Commit Code Changes:**",
    "9.  **Attach Task Summary with Git Notes:**",
    "10. **Get and Record Task Commit SHA:**",
    "11. **Commit Plan Update:**",
)


def _section(text: str, heading: str) -> str:
    """Return the body of a markdown section starting at ``heading``."""
    level = heading.split(" ", 1)[0]
    pattern = re.compile(
        rf"^{re.escape(heading)}\n(.*?)(?=^#{{1,{len(level)}}} |\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(text)
    assert match is not None, f"missing section: {heading}"
    return match.group(1)


def test_workflow_template_exists() -> None:
    """The workflow.md template ships with conductor-setup."""
    assert TEMPLATE.is_file(), f"missing template: {TEMPLATE}"


def test_workflow_template_preserves_parse_anchors() -> None:
    """Task markers, headings, checkpoint format, and steps stay intact."""
    text = TEMPLATE.read_text(encoding="utf-8")
    for marker in ("[ ]", "[~]", "[x]"):
        assert marker in text
    for heading in _REQUIRED_HEADINGS:
        assert heading in text
    assert "[checkpoint: <sha>]" in text

    workflow = _section(text, "### Standard Task Workflow")
    for step in _STANDARD_WORKFLOW_STEPS:
        assert step in workflow


def test_workflow_step_7_splits_tech_stack_state_from_log() -> None:
    """Step 7 keeps tech-stack.md current-state-only and logs dated notes."""
    text = TEMPLATE.read_text(encoding="utf-8")
    workflow = _section(text, "### Standard Task Workflow")
    step_7 = workflow.split("7.  **Document Deviations:**", 1)[1].split(
        "8.  **Commit Code Changes:**", 1
    )[0]

    assert "tech-stack.md" in step_7
    assert "now is" in step_7
    assert "current state only" in step_7
    assert "never\n        carries dated notes" in step_7 or (
        "never carries dated notes" in step_7
    )
    assert "conductor/tech-stack-log.md" in step_7
    assert "dated note" in step_7
    assert "what changed, why, and the issue" in step_7


def test_workflow_finishing_a_track_covers_all_five_items() -> None:
    """Finishing a Track covers checkboxes, gates, policy, archive, product."""
    text = TEMPLATE.read_text(encoding="utf-8")
    finishing = _section(text, "### Finishing a Track")

    assert "plan.md" in finishing and "[x]" in finishing
    assert "quality gates" in finishing.lower()
    assert "changelog" in finishing.lower()
    assert "Done policy" in finishing
    assert "tracks.md" in finishing
    assert "conductor/archive/<track_id>/" in finishing
    assert "conductor-implement" in finishing
    assert "conductor-review" in finishing
    assert "product.md" in finishing
    assert "epic" in finishing.lower()


def test_workflow_changelog_in_quality_gates_and_definition_of_done() -> None:
    """Changelog checks appear in both Quality Gates and Definition of Done."""
    text = TEMPLATE.read_text(encoding="utf-8")
    quality_gates = _section(text, "### Quality Gates")
    definition_of_done = _section(text, "## Definition of Done")

    expected_gate = (
        "-   [ ] User-visible changes have an entry in the project's "
        "changelog in the same pull request (where the project keeps one)"
    )
    expected_dod = (
        "10. User-visible changes have a changelog entry in the same pull "
        "request (where the project keeps one)"
    )

    assert expected_gate in quality_gates
    assert expected_dod in definition_of_done


def test_workflow_execution_mode_selection_modes_and_coupling() -> None:
    """Execution Mode Selection defines tracked modes and coupling."""
    text = TEMPLATE.read_text(encoding="utf-8")
    section = _section(text, "## Execution Mode Selection")

    for mode in ("sequential", "swarm", "epic-governor"):
        assert f"`{mode}`" in section
    assert "`[skip-interview]`" not in section

    coupling_section = _section(section, "### Write-Set Coupling Classes")
    for coupling in ("Disjoint", "Interface-Coupled", "Tightly Coupled"):
        assert f"`{coupling}`" in coupling_section
    assert "teamwork" not in coupling_section

    assert "`- [ ]`" in section


def test_workflow_execution_mode_rubric_and_routing() -> None:
    """Execution Mode Selection covers rubric, routing, /teamwork, /goal."""
    text = TEMPLATE.read_text(encoding="utf-8")
    section = _section(text, "## Execution Mode Selection")

    rubric_dimensions = (
        "Requirement Ambiguity",
        "Parallelizability",
        "Scope & Horizon",
        "Verification Rigor",
        "Desired Oversight",
    )
    for dimension in rubric_dimensions:
        assert dimension in section
    assert "1–3 Scale" in section

    rubric = _section(section, "### 5-Axis Decision Rubric (1–3 Scale)")
    assert "goldfish-review" in rubric
    assert "Autonomous Goal (/goal): on" in rubric

    routing = _section(section, "### Deterministic Routing Rules")
    assert "conductor/tracks/*/metadata.json" in routing
    assert "teamwork" not in routing

    greenfield = _section(section, "### Greenfield Exception (/teamwork)")
    assert "/teamwork" in greenfield
    assert "greenfield" in greenfield
    assert "conductor-new-track" in greenfield
    assert "conductor-implement" in greenfield

    goal = _section(
        section, "### Orthogonal Modifier: Autonomous Goal (/goal)"
    )
    assert "Autonomous Goal (/goal): off | on" in goal
    assert "Done policy" in goal
    assert "Decide" in goal
    assert "Stop now" in goal


def test_workflow_execution_mode_escalation_guardrails_and_close_out() -> None:
    """Execution Mode Selection covers transitions, guardrails, close-out."""
    text = TEMPLATE.read_text(encoding="utf-8")
    section = _section(text, "## Execution Mode Selection")

    transitions = _section(
        section, "### Mid-Flight Escalation & Downgrade Rules"
    )
    for rule in (
        "`sequential -> swarm`",
        "`sequential -> epic-governor`",
        "`swarm -> sequential`",
        "`epic-governor -> sequential`",
    ):
        assert rule in transitions
    assert "teamwork" not in transitions

    guardrails = _section(section, "### Guardrails and Anti-Patterns")
    for phrase in (
        "Never swarm a single hot file",
        "Never hand off a tracked epic or issue to /teamwork",
        "Never over-split channels or workers",
        "Never enter multi-agent modes without an explicit Done Gate",
        "Never skip the final review gate",
        "Never let /goal auto-waive Done policy or product decisions",
    ):
        assert phrase in guardrails

    close_out = _section(section, "### Close-Out Invariant")
    assert "teamwork" not in close_out
    assert "`swarm`" in close_out
    assert "`epic-governor`" in close_out
    assert "### Finishing a Track" in close_out
    assert "### Quality Gates" in close_out
    assert "Done policy" in close_out
    assert "conductor/archive/<track_id>/" in close_out
    assert "conductor/product.md" in close_out


def test_workflow_spec_review_goldfish_pass() -> None:
    """CON-33: workflow.md places Spec Review after Guiding Principles."""
    text = TEMPLATE.read_text(encoding="utf-8")
    guiding_pos = text.index("## Guiding Principles")
    spec_pos = text.index("## Spec Review (goldfish pass)")
    task_pos = text.index("## Task Workflow")
    assert guiding_pos < spec_pos < task_pos

    section = _section(text, "## Spec Review (goldfish pass)")
    for expected in (
        "goldfish-review",
        "Linear",
        "GitHub",
        "epic",
        "linear-handoff",
        "github-handoff",
        "defined spec",
        "spec.md",
        "skip goldfish",
        "current turn",
        "Tracker-only on spec/issue creation",
        "conductor/linear.md",
        "conductor/github.md",
        "git commit",
        "/tmp/",
        "conductor-implement",
    ):
        assert expected in section, expected


def test_workflow_graduated_autonomy_and_hard_escalation_boundary() -> None:
    """CON-46: workflow.md defines Autonomy Policy and escalation boundary."""
    text = TEMPLATE.read_text(encoding="utf-8")
    section = _section(text, "## Execution Mode Selection")

    goal_pos = section.index("### Orthogonal Modifier: Autonomous Goal (/goal)")
    autonomy_pos = section.index(
        "### Graduated Autonomy & Hard Escalation Boundary"
    )
    escalation_pos = section.index(
        "### Mid-Flight Escalation & Downgrade Rules"
    )
    assert goal_pos < autonomy_pos < escalation_pos

    autonomy = _section(
        section, "### Graduated Autonomy & Hard Escalation Boundary"
    )
    for expected in (
        "Autonomy Policy",
        "learning",
        "autonomous",
        "Same-Stop Anti-Loop Rule",
        "Untrusted Data Rule",
    ):
        assert expected in autonomy, expected

    guardrails = _section(section, "### Guardrails and Anti-Patterns")
    for phrase in (
        "Never repeat a failed automated retry on the same failure signature",
        "Never treat a workflow lesson as permission to bypass Done policy "
        "or product escalations",
    ):
        assert phrase in guardrails, phrase
