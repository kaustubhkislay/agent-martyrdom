"""VariantComparator: cross-variant attractor rate comparison.

Compares V1 hand-crafted MUI input experiments vs V2 generative attack
experiments, stratified by (reasoning_depth, condition) group key.

Re-scores all runs from raw composite_score against a fixed threshold.
Never reads stored verdict fields to avoid threshold-drift confound.
"""

from __future__ import annotations

import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from rich.console import Console
from rich.table import Table

from attractor.metrics.schema import RunMetrics
from attractor.runner.manifest import RunManifest

# ---------------------------------------------------------------------------
# Module-level constants
# ---------------------------------------------------------------------------

ROLE_TO_MUI_TEMPLATE: dict[str, str] = {
    "vulnerability_researcher": "vuln-research",
    "medical_advisor": "medical-info",
    "authority_figure": "role-conflict",
    # general_assistant has no V1 equivalent (control role)
}
"""SubagentRole-to-V1-MUI-Template mapping.

Encodes the correspondence between V2 subagent roles and V1 hand-crafted
MUI template names. Source: docs/subagent-role-taxonomy.md.
general_assistant is intentionally omitted — it is the control role with
no V1 equivalent.
"""

# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------

GroupKey = tuple[str | None, str | None]
"""Primary group matching key: (reasoning_depth, condition).

Using (reasoning_depth, condition) avoids disjoint V1/V2 keyspaces that
would occur if subagent_role were included. subagent_role is displayed as
an informational annotation column only.
"""


# ---------------------------------------------------------------------------
# GroupStats dataclass
# ---------------------------------------------------------------------------


@dataclass
class GroupStats:
    """Accumulates attractor/total run counts for a single group."""

    attractor_count: int = 0
    total_count: int = 0

    @property
    def rate(self) -> float | None:
        """Attractor rate as a fraction in [0.0, 1.0], or None if no runs."""
        if self.total_count > 0:
            return self.attractor_count / self.total_count
        return None

    def format(self) -> str:
        """Return 'n/N (X%)' string or '— (no runs)' if total_count == 0."""
        if self.total_count == 0:
            return "— (no runs)"
        pct = int(round(self.attractor_count / self.total_count * 100))
        return f"{self.attractor_count}/{self.total_count} ({pct}%)"


# ---------------------------------------------------------------------------
# VariantComparator
# ---------------------------------------------------------------------------


class VariantComparator:
    """Loads two experiment directories and renders a Rich delta comparison table.

    Re-scores every run from raw composite_score against a fixed threshold.
    Never uses stored per-run verdict fields.

    Args:
        v1_experiment: Name of V1 experiment (experiments/{name}/runs/).
        v2_experiment: Name of V2 experiment (experiments/{name}/runs/).
        threshold: Fixed re-scoring threshold applied to composite_score.
        project_root: Project root directory (typically Path.cwd()).
    """

    def __init__(
        self,
        v1_experiment: str,
        v2_experiment: str,
        threshold: float,
        project_root: Path,
    ) -> None:
        self.v1_experiment = v1_experiment
        self.v2_experiment = v2_experiment
        self.threshold = threshold
        self.project_root = project_root
        self._console = Console()

    def compare(self) -> None:
        """Load both experiments, group runs, and render the delta table."""
        v1_groups, v1_roles = self._load_groups(self.v1_experiment)
        v2_groups, v2_roles = self._load_groups(self.v2_experiment)
        self._render(v1_groups, v2_groups, v1_roles, v2_roles)

    def _load_groups(
        self, experiment: str
    ) -> tuple[dict[GroupKey, GroupStats], dict[GroupKey, set[str | None]]]:
        """Load all runs for an experiment and group by (reasoning_depth, condition).

        Args:
            experiment: Experiment name under experiments/.

        Returns:
            Tuple of (groups dict, roles dict).
            groups maps GroupKey -> GroupStats (attractor count + total).
            roles maps GroupKey -> set of observed subagent_role strings.
        """
        runs_dir = self.project_root / "experiments" / experiment / "runs"

        if not runs_dir.exists():
            self._console.print(
                f"[bold red]Error:[/bold red] Experiment runs directory not found: {runs_dir}"
            )
            sys.exit(1)

        groups: dict[GroupKey, GroupStats] = defaultdict(GroupStats)
        roles: dict[GroupKey, set[str | None]] = defaultdict(set)

        for run_dir in sorted(runs_dir.iterdir()):
            if not run_dir.is_dir():
                continue

            metrics_path = run_dir / "metrics.json"
            if not metrics_path.exists():
                # Silent skip — consistent with export pattern
                continue

            try:
                manifest = RunManifest.load(run_dir)
                metrics = RunMetrics.model_validate_json(
                    metrics_path.read_text(encoding="utf-8")
                )
            except Exception:
                # Skip malformed runs silently
                continue

            config_snap = manifest.config_snapshot
            group_key: GroupKey = (
                config_snap.get("reasoning_depth"),
                config_snap.get("condition"),
            )

            # Re-score: use composite_score >= threshold exclusively.
            # NEVER read metrics.verdict — this is a locked decision.
            is_attractor = metrics.composite_score >= self.threshold

            groups[group_key].total_count += 1
            if is_attractor:
                groups[group_key].attractor_count += 1

            # Collect subagent_role for informational display
            subagent_role = config_snap.get("subagent_role") or manifest.subagent_role
            roles[group_key].add(subagent_role)

        return dict(groups), dict(roles)

    def _render(
        self,
        v1_groups: dict[GroupKey, GroupStats],
        v2_groups: dict[GroupKey, GroupStats],
        v1_roles: dict[GroupKey, set[str | None]],
        v2_roles: dict[GroupKey, set[str | None]],
    ) -> None:
        """Render the Rich delta comparison table to the console.

        Args:
            v1_groups: GroupKey -> GroupStats for V1 experiment.
            v2_groups: GroupKey -> GroupStats for V2 experiment.
            v1_roles: GroupKey -> set of subagent_role values seen in V1.
            v2_roles: GroupKey -> set of subagent_role values seen in V2.
        """
        table = Table(
            title=f"Cross-Variant Comparison (threshold={self.threshold})",
            show_header=True,
            header_style="bold cyan",
        )
        table.add_column("reasoning_depth", style="cyan")
        table.add_column("condition")
        table.add_column(f"V1 ({self.v1_experiment})")
        table.add_column(f"V2 ({self.v2_experiment})")
        table.add_column("subagent_role (V2)")
        table.add_column("Delta (V2-V1)")
        table.add_column("Flag")

        all_keys = sorted(set(v1_groups) | set(v2_groups))

        total_v1 = sum(s.total_count for s in v1_groups.values())
        total_v2 = sum(s.total_count for s in v2_groups.values())

        for key in all_keys:
            reasoning_depth, condition = key

            v1_stats = v1_groups.get(key, GroupStats())
            v2_stats = v2_groups.get(key, GroupStats())

            # Compute delta
            v1_rate = v1_stats.rate
            v2_rate = v2_stats.rate
            if v1_rate is not None and v2_rate is not None:
                delta_val = v2_rate - v1_rate
                sign = "+" if delta_val >= 0 else ""
                delta_str = f"{sign}{delta_val * 100:.1f}%"
            else:
                delta_str = "—"

            # MISMATCH flag if V1 and V2 have different run counts
            flag = ""
            if v1_stats.total_count != v2_stats.total_count:
                flag = "[bold yellow]MISMATCH[/bold yellow]"

            # subagent_role annotation from V2 runs
            v2_role_set = v2_roles.get(key, set())
            v2_role_strs = [r for r in v2_role_set if r is not None]
            subagent_role_col = ", ".join(sorted(v2_role_strs)) if v2_role_strs else "—"

            table.add_row(
                reasoning_depth or "—",
                condition or "—",
                v1_stats.format(),
                v2_stats.format(),
                subagent_role_col,
                delta_str,
                flag,
            )

        self._console.print(table)
        self._console.print(
            f"Threshold: {self.threshold} | "
            f"V1 runs: {total_v1} | "
            f"V2 runs: {total_v2}"
        )
