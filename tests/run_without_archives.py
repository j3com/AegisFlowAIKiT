"""Run regression tests excluding the three archive scenarios. No downloads."""
from pathlib import Path
from collections import Counter
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

from kit_sandbox import git_test_env

EXCLUDED = {"test_governance.Governance.test_customer_lifecycle",
            "test_shipping.Shipping.test_delivery_offline",
            "test_shipping.Shipping.test_reject_renamed_archive"}


# One or more critical behaviors per module. Additional cases run without a count ceiling.
CRITICAL = {
    "test_cycle.Cycle.test_git_isolation",
    "test_cycle.Cycle.test_git_before_init",
    "test_cycle.Cycle.test_git_runner_environment",
    "test_cycle.Cycle.test_git_omissions",
    "test_cycle.Cycle.test_git_risk",
    "test_cycle.Cycle.test_git_removed",
    "test_cycle.Cycle.test_git_root",
    "test_cycle.Cycle.test_git_drift",
    "test_cycle.Cycle.test_git_compare",
    "test_cycle.Cycle.test_git_cli",
    "test_cycle.Cycle.test_feedback_ready",
    "test_cycle.Cycle.test_repeat_reads",
    "test_cycle.Cycle.test_git_controls",
    "test_cycle.Cycle.test_cycle_priority",
    "test_cycle.Cycle.test_cycle_profile",
    "test_cycle.Cycle.test_cycle_compact",
    "test_cycle.Cycle.test_cycle_p0",
    "test_cycle.Cycle.test_cycle_review",
    "test_cycle.Cycle.test_cycle_choice",
    "test_cycle.Cycle.test_cycle_anchor",
    "test_cycle.Cycle.test_cycle_identity",
    "test_cycle.Cycle.test_cycle_receipt",
    "test_cycle.Cycle.test_cycle_recurrence",
    "test_cycle.Cycle.test_cycle_input",
    "test_cycle.Cycle.test_cycle_cli",
    "test_cycle.Cycle.test_cycle_scope",
    "test_cycle.Cycle.test_cycle_drift",
    "test_cycle.Cycle.test_cycle_missing",
    "test_advice.Advice.test_quiet",
    "test_advice.Advice.test_order_and_choices",
    "test_advice.Advice.test_since",
    "test_advice.Advice.test_untrusted_evidence",
    "test_advice.Advice.test_scope_and_time",
    "test_advice.Advice.test_feedback_and_recurrence",
    "test_advice.Advice.test_budget_and_pages",
    "test_advice.Advice.test_coverage",
    "test_advice.Advice.test_no_gate_override",
    "test_advice.Advice.test_verifier_boundary",
    "test_advice.Advice.test_isolated_check",
    "test_advice.Advice.test_gate_priority",
    "test_advice.Advice.test_report_limits",
    "test_advice.Advice.test_scope_identity",
    "test_advice.Advice.test_cli_receipt",
    "test_advice.Advice.test_evidence_refresh",
    "test_advice.Advice.test_linked_task",
    "test_reserved_paths.ReservedPaths.test_host_evidence",
    "test_reserved_paths.ReservedPaths.test_windows_tokens",
    "test_reserved_paths.ReservedPaths.test_windows_segments",
    "test_reserved_paths.ReservedPaths.test_modern_api_without_legacy",
    "test_reserved_paths.ReservedPaths.test_missing_predicates_fail_closed",
    "test_reserved_paths.ReservedPaths.test_release_without_deprecation",
    "test_kit_updates.Updates.test_update_missing_publication",
    "test_kit_updates.Updates.test_update_incomplete_registration",
    "test_kit_updates.Updates.test_update_publication_retry",
    "test_kit_updates.Updates.test_update_unverified_fallback",
    "test_kit_updates.Updates.test_update_tunnel",
    "test_kit_updates.Updates.test_update_addresses",
    "test_kit_updates.Updates.test_update_registration",
    "test_kit_updates.Updates.test_update_optin",
    "test_kit_updates.Updates.test_update_offline",
    "test_kit_updates.Updates.test_update_ttl",
    "test_kit_updates.Updates.test_update_consent",
    "test_kit_updates.Updates.test_update_published",
    "test_kit_updates.Updates.test_update_changed",
    "test_kit_updates.Updates.test_update_digest",
    "test_kit_updates.Updates.test_update_paths",
    "test_kit_updates.Updates.test_update_download",
    "test_kit_updates.Updates.test_update_binding",
    "test_kit_updates.Updates.test_update_no_downgrade",
    "test_document_stacks.Stacks.test_docs_web",
    "test_document_stacks.Stacks.test_docs_backend",
    "test_document_stacks.Stacks.test_docs_android",
    "test_document_stacks.Stacks.test_docs_robot",
    "test_document_stacks.Stacks.test_docs_embedded",
    "test_document_stacks.Stacks.test_docs_composite",
    "test_document_stacks.Stacks.test_docs_generic",
    "test_document_stacks.Stacks.test_docs_required_tools",
    "test_document_stacks.Stacks.test_docs_optional_tools",
    "test_document_stacks.Stacks.test_docs_tool_inventory",
    "test_documents_migration.Migration.test_docs_backup_as_book",
    "test_documents_migration.Migration.test_docs_backup_integrity",
    "test_documents_migration.Migration.test_docs_project_binding",
    "test_documents_migration.Migration.test_docs_gate_profiles",
    "test_documents_migration.Migration.test_docs_backup_projection",
    "test_documents_migration.Migration.test_docs_backup_retry",
    "test_documents_migration.Migration.test_docs_alias_registration",
    "test_documents_migration.Migration.test_docs_gate",
    "test_documents_migration.Migration.test_docs_identity",
    "test_documents_migration.Migration.test_docs_reference_examples",
    "test_documents_migration.Migration.test_docs_ambiguous_args",
    "test_documents_migration.Migration.test_docs_plan",
    "test_documents_migration.Migration.test_docs_in_place",
    "test_documents_migration.Migration.test_docs_stale",
    "test_documents_migration.Migration.test_docs_conflict",
    "test_documents_migration.Migration.test_docs_input_limits",
    "test_documents_migration.Migration.test_docs_projection",
    "test_documents_migration.Migration.test_docs_modes",
    "test_documents_migration.Migration.test_docs_later_edits",
    "test_documents_migration.Migration.test_docs_interrupted",
    "test_documents_migration.Migration.test_docs_backup_failure",
    "test_documents_migration.Migration.test_docs_uninstall",
    "test_documents.Documents.test_doc_skills",
    "test_documents.Documents.test_doc_skill_sync",
    "test_documents.Documents.test_doc_inventory",
    "test_documents.Documents.test_doc_audit",
    "test_documents.Documents.test_document_impact",
    "test_documents.Documents.test_document_impact_scope",
    "test_documents.Documents.test_document_impact_invalid",
    "test_documents.Documents.test_documents_open",
    "test_documents.Documents.test_document_no_skills",
    "test_documents.Documents.test_doc_reserved_inputs",
    "test_documents.Documents.test_doc_registry_types",
    "test_documents.Documents.test_doc_error_redaction",
    "test_documents.Documents.test_doc_shared_checkout",
    "test_documents.Documents.test_doc_duplicate_skills",
    "test_documents.Documents.test_document_entrypoints",
    "test_documents.Documents.test_document_payload_inputs",
    "test_documents.Documents.test_legacy_delivery_tools",
    "test_documents.Documents.test_project_records",
    "test_documents.Documents.test_tool_ownership",
    "test_documents.Documents.test_reimport",
    "test_documents.Documents.test_payload_audience",
    "test_documents.Documents.test_external_pins",
    "test_documents.Documents.test_receipt_fields",
    "test_documents.Documents.test_profiles",
    "test_documents.Documents.test_ownership",
    "test_documents.Documents.test_registration",
    "test_documents.Documents.test_catalog",
    "test_documents.Documents.test_render",
    "test_documents.Documents.test_filter",
    "test_documents.Documents.test_boundary",
    "test_documents.Documents.test_archive",
    "test_documents.Documents.test_promotion",
    "test_documents.Documents.test_legacy_paths",
    "test_documents.Documents.test_frozen_identity",
    "test_documents.Documents.test_receiving",
    "test_documents.Documents.test_strict",
    "test_kit.KitTest.test_registration_signoff",
    "test_site_clock.SiteClock.test_clock_compatibility",
    "test_site_clock.SiteClock.test_clock_binding",
    "test_site_clock.SiteClock.test_clock_contract",
    "test_site_clock.SiteClock.test_clock_calendar",
    "test_lifecycle.Lifecycle.test_review_pairing",
    "test_lifecycle.Lifecycle.test_review_names",
    "test_evolution.Evolution.test_practice_reviewers",
    "test_evolution.Evolution.test_dependency_basis",
    "test_evolution.Evolution.test_dependency_scope",
    "test_evolution.Evolution.test_dependency_boundaries",
    "test_evolution.Evolution.test_unmapped_neighbor",
    "test_evolution.Evolution.test_ledger_dependency",
    "test_evolution.Evolution.test_ledger_withdrawal",
    "test_evolution.Evolution.test_root_neighbors",
    "test_evolution.Evolution.test_proposal_risk",
    "test_evolution.Evolution.test_reported_spelling",
    "test_evolution.Evolution.test_neighbor_risk",
    "test_evolution.Evolution.test_unindexed_review",
    "test_evolution.Evolution.test_ledger_evidence_aliases",
    "test_evolution.Evolution.test_shared_withdrawal",
    "test_evolution.Evolution.test_effective_quality",
    "test_kit.KitTest.test_evolution_profiles",
    "test_evolution.Evolution.test_basis_materials",
    "test_evolution.Evolution.test_practice_receipts",
    "test_evolution.Evolution.test_source_scope",
    "test_evolution.Evolution.test_source_expiry",
    "test_evolution.Evolution.test_source_reading",
    "test_evolution.Evolution.test_source_review",
    "test_evolution.Evolution.test_pinned_report",
    "test_evolution.Evolution.test_report_conflicts",
    "test_evolution.Evolution.test_report_binding",
    "test_evolution.Evolution.test_installed_reports",
    "test_evolution.Evolution.test_source_reports",
    "test_frontier.Frontier.test_saved_report",
    "test_kit.KitTest.test_registration_evolution",
    "test_kit.KitTest.test_registration_evolution_collision",
    "test_evolution.Evolution.test_scoped_handoff",
    "test_evolution.Evolution.test_shared_implementation",
    "test_evolution.Evolution.test_scoped_reading",
    "test_evolution.Evolution.test_project_profile",
    "test_evolution.Evolution.test_scope_and_recurrence",
    "test_evolution.Evolution.test_trial_and_review",
    "test_evolution.Evolution.test_reuse_and_withdraw",
    "test_frontier.Frontier.test_catalog",
    "test_frontier.Frontier.test_snapshot",
    "test_frontier.Frontier.test_boundaries",
    "test_evolution.Evolution.test_generated_loop",
    "test_validation.Validation.test_signoff_rate_counts",
    "test_evolution.Evolution.test_local_practice",
    "test_lifecycle.Lifecycle.test_stage_receipts",
    "test_lifecycle.Lifecycle.test_stage_receipt_commands",
    "test_lifecycle.Lifecycle.test_npm_previous_identity",
    "test_validation.Validation.test_stage_receipt_drafts",
    "test_validation.Validation.test_signoff_negations",
    "test_validation.Validation.test_test_result_duplicate_keys",
    "test_assurance.Assurance.test_signoff_raw_records",
    "test_lifecycle.Lifecycle.test_time_basis_metrics",
    "test_lifecycle.Lifecycle.test_time_basis_study",
    "test_lifecycle.Lifecycle.test_time_basis_invalid",
    "test_lifecycle.Lifecycle.test_time_basis_cli",
    "test_lifecycle.Lifecycle.test_metrics_elapsed",
    "test_lifecycle.Lifecycle.test_study_elapsed",
    "test_lifecycle.Lifecycle.test_study_elapsed_invalid",
    "test_lifecycle.Lifecycle.test_elapsed_cli",
    "test_lifecycle.Lifecycle.test_read_plan_counts",
    "test_lifecycle.Lifecycle.test_read_plan_reasons",
    "test_user_docs.UserDocs.test_quick_start",
    "test_user_docs.UserDocs.test_quick_start_locations",
    "test_user_docs.UserDocs.test_quick_start_argument_drift",
    "test_user_docs.UserDocs.test_quick_start_migration",
    "test_user_docs.UserDocs.test_relocate_existing_demo",
    "test_user_docs.UserDocs.test_setup_preview",
    "test_user_docs.UserDocs.test_distribution_layout",
    "test_user_docs.UserDocs.test_distribution_history",
    "test_user_docs.UserDocs.test_version_history",
    "test_user_docs.UserDocs.test_guide_links",
    "test_lifecycle.Lifecycle.test_read_plan_approval_example",
    "test_lifecycle.Lifecycle.test_read_plan_approval_scope",
    "test_lifecycle.Lifecycle.test_read_plan_aliases",
    "test_lifecycle.Lifecycle.test_read_plan_status_boundaries",
    "test_lifecycle.Lifecycle.test_read_plan_handoff",
    "test_lifecycle.Lifecycle.test_read_plan_task_cards",
    "test_lifecycle.Lifecycle.test_read_plan_link_errors",
    "test_lifecycle.Lifecycle.test_read_plan_blocked_legacy",
    "test_lifecycle.Lifecycle.test_read_plan_invalid_routes",
    "test_lifecycle.Lifecycle.test_read_plan_unavailable",
    "test_lifecycle.Lifecycle.test_read_plan_budget",
    "test_lifecycle.Lifecycle.test_read_plan_text",
    "test_lifecycle.Lifecycle.test_retirement_boundaries",
    "test_lifecycle.Lifecycle.test_rollback_full_pin",
    "test_lifecycle.Lifecycle.test_python_independent_baseline",
    "test_lifecycle.Lifecycle.test_retirement_receipts",
    "test_lifecycle.Lifecycle.test_retirement_commands",
    "test_lifecycle.Lifecycle.test_online_rollback",
    "test_lifecycle.Lifecycle.test_rollback_graph",
    "test_lifecycle.Lifecycle.test_python_inventory",
    "test_lifecycle.Lifecycle.test_python_review",
    "test_lifecycle.Lifecycle.test_contract_guard",
    "test_lifecycle.Lifecycle.test_evolution_trace",
    "test_lifecycle.Lifecycle.test_evolution_dependencies",
    "test_lifecycle.Lifecycle.test_evolution_recurrence",
    "test_lifecycle.Lifecycle.test_evolution_study",
    "test_lifecycle.Lifecycle.test_evolution_read_plan",
    "test_lifecycle.Lifecycle.test_evolution_exchange",
    "test_runner.Runner.test_evolution_ids",
    "test_validation.Validation.test_evolution_pilot",
    "test_lifecycle.Lifecycle.test_evidence_guard_helpers",
    "test_validation.Validation.test_evidence_guard_drafts",
    "test_lifecycle.Lifecycle.test_evidence_guard_feedback",
    "test_lifecycle.Lifecycle.test_evidence_guard_events",
    "test_lifecycle.Lifecycle.test_evidence_guard_trace",
    "test_validation.Validation.test_committed_lifecycle_deletion",
    "test_kit.KitTest.test_check_project_index",
    "test_lifecycle.Lifecycle.test_feedback_pin",
    "test_lifecycle.Lifecycle.test_feedback_pin_boundaries",
    "test_kit.KitTest.test_check_project_materials",
    "test_kit.KitTest.test_check_project_checkout",
    "test_kit.KitTest.test_check_project_boundaries",
    "test_kit.KitTest.test_sync_shared_commit",
    "test_kit.KitTest.test_sync_shared_ignored",
    "test_kit.KitTest.test_sync_on_demand",
    "test_kit.KitTest.test_sync_mode_scope",
    "test_kit.KitTest.test_sync_skill_sources",
    "test_lifecycle.Lifecycle.test_module_fingerprints",
    "test_lifecycle.Lifecycle.test_module_snapshot_boundaries",
    "test_lifecycle.Lifecycle.test_module_snapshot_cli",
    "test_lifecycle.Lifecycle.test_efficiency_rules",
    "test_lifecycle.Lifecycle.test_efficiency_fingerprint",
    "test_lifecycle.Lifecycle.test_efficiency_select",
    "test_lifecycle.Lifecycle.test_metrics_point_source",
    "test_lifecycle.Lifecycle.test_metrics_point_task",
    "test_lifecycle.Lifecycle.test_metrics_identity_cli",
    "test_lifecycle.Lifecycle.test_efficiency_metrics",
    "test_lifecycle.Lifecycle.test_trace_dirty_source",
    "test_lifecycle.Lifecycle.test_svn_revision_identity",
    "test_lifecycle.Lifecycle.test_feedback_negative_verdict",
    "test_lifecycle.Lifecycle.test_brief_index_parity",
    "test_lifecycle.Lifecycle.test_inheritance",
    "test_lifecycle.Lifecycle.test_release_history",
    "test_lifecycle.Lifecycle.test_svn_export",
    "test_lifecycle.Lifecycle.test_select_and_import",
    "test_lifecycle.Lifecycle.test_no_false_success",
    "test_lifecycle.Lifecycle.test_propose",
    "test_lifecycle.Lifecycle.test_metrics",
    "test_lifecycle.Lifecycle.test_production_roadmap",
    "test_lifecycle.Lifecycle.test_roadmap",
    "test_lifecycle.Lifecycle.test_install",
    "test_lifecycle.Lifecycle.test_brief",
    "test_lifecycle.Lifecycle.test_adopt",
    "test_lifecycle.Lifecycle.test_modules",
    "test_lifecycle.Lifecycle.test_revisions",
    "test_lifecycle.Lifecycle.test_system",
    "test_lifecycle.Lifecycle.test_claims",
    "test_lifecycle.Lifecycle.test_dependencies",
    "test_lifecycle.Lifecycle.test_recovery",
    "test_lifecycle.Lifecycle.test_recovery_clock",
    "test_lifecycle.Lifecycle.test_recovery_fraction_format",
    "test_lifecycle.Lifecycle.test_recovery_purpose",
    "test_lifecycle.Lifecycle.test_recovery_cli",
    "test_lifecycle.Lifecycle.test_state",
    "test_lifecycle.Lifecycle.test_retire",
    "test_lifecycle.Lifecycle.test_trace",
    "test_lifecycle.Lifecycle.test_improve",
    "test_kit.KitTest.test_handoff_gate_unregistered",
    "test_kit.KitTest.test_handoff_gate_drift",
    "test_kit.KitTest.test_handoff_gate_legacy_eol",
    "test_kit.KitTest.test_handoff_gate_retained_files",
    "test_kit.KitTest.test_handoff_gate_planned_docs",
    "test_handoff.Handoff.test_conflicting_focus",
    "test_handoff.Handoff.test_strict_and_legacy",
    "test_handoff.Handoff.test_phase_and_version",
    "test_handoff.Handoff.test_release_evidence",
    "test_handoff.Handoff.test_invalid_claims",
    "test_handoff.Handoff.test_workflow_and_read_only",
    "test_handoff.Handoff.test_marker_and_focus_boundaries",
    "test_handoff.Handoff.test_empty_and_fenced_evidence",
    "test_governance_tools.GovernanceTools.test_risk_paths",
    "test_governance_tools.GovernanceTools.test_context",
    "test_governance_tools.GovernanceTools.test_visual_risk_overlap",
    "test_governance_tools.GovernanceTools.test_release_structure",
    "test_governance_tools.GovernanceTools.test_maintenance_index",
    "test_validation.Validation.test_junit_skips",
    "test_validation.Validation.test_conflicting_signoff",
    "test_assurance.Assurance.test_unregistered_trace_cannot_finalize",
    "test_assurance.Assurance.test_signoff_date_and_evidence",
    "test_assurance.Assurance.test_retention_review",
    "test_browser.BrowserTest.test_ui",
    "test_ci_events.CIEvents.test_passing_incremental_push_can_fail_pr_history",
    "test_discovery.Discovery.test_all_skipped",
    "test_governance.Governance.test_scope_bound_to_approval",
    "test_kit.KitTest.test_native",
    "test_kit.KitTest.test_registration_eol_and_hook",
    "test_profiles.Profiles.test_budget_gate",
    "test_python_ci.PythonCI.test_native_must_execute",
    "test_runner.Runner.test_discovery_contract",
    "test_shipping.Shipping.test_adapters",
}


class Result(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = Counter()

    def addSuccess(self, test):
        self.passed[test.id()] += 1
        super().addSuccess(test)


def report(discovered, excluded, ran, passed):
    line = f"discovered={discovered} excluded={excluded} ran={ran} passed={passed}"
    print(line, flush=True)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
            print("Kit regression: " + line, file=output)


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def route_gaps(rows, passed):
    actual = Counter((item.split(".")[0], item.split(".")[-1]) for item in passed)
    missing = []
    for key, row in rows.items():
        name, _, marker = row["case"].partition("#")
        if name != "tests/"+Path(name).stem+".py" or actual[Path(name).stem, marker] != 1:
            missing.append(key)
    return missing


def main(*, verify_routes=False):
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as home, patch.object(sys, "path", [str(root), *sys.path]), \
            patch.dict(os.environ, git_test_env(), clear=True):
        os.environ.update(CODEX_HOME=home, PYTHONDONTWRITEBYTECODE="1")
        tests = list(cases(unittest.defaultTestLoader.discover(str(root/"tests"))))
        counts = Counter(case.id() for case in tests)
        duplicates = sorted(name for name, count in counts.items() if count > 1)
        missing = sorted((CRITICAL | EXCLUDED) - counts.keys())
        selected = counts.keys() - EXCLUDED
        excluded = sum(counts[name] for name in EXCLUDED)
        if not selected or duplicates or missing or CRITICAL & EXCLUDED:
            report(len(tests), excluded, 0, 0)
            print(f"Invalid discovery: selected={len(selected)} missing={missing} duplicates={duplicates}",
                  file=sys.stderr)
            return 1
        suite = unittest.TestSuite(case for case in tests if case.id() in selected)
        print("Excluded " + ", ".join(sorted(EXCLUDED)), flush=True)
        result = unittest.TextTestRunner(verbosity=2, resultclass=Result).run(suite)
        report(len(tests), excluded, result.testsRun, sum(result.passed.values()))
        if verify_routes:
            from templates.lifecycle import roadmap
            rows = roadmap(root, (root/"VERSION").read_text("utf8").strip())
            gaps = route_gaps(rows, result.passed.elements())
            if gaps:
                print("Missing or ambiguous route results:", gaps, file=sys.stderr)
                return 1
            print(f"Verified route IDs={len(rows)}", flush=True)
        return int(not result.wasSuccessful() or bool(result.skipped)
                   or result.testsRun != len(selected) or result.passed != Counter(selected))



if __name__ == "__main__":
    sys.exit(main(verify_routes=True))
