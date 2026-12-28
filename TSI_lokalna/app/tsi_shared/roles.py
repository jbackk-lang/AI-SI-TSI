"""Target competence matrix. Declares goals, not already achieved abilities."""
ROLES = {
    'signal_analyst': {
        'name_pl': 'Analityk sygnałów',
        'competences': ['data_quality', 'units_and_sampling', 'pattern_detection',
                        'hypothesis_comparison', 'uncertainty', 'evidence_explanation',
                        'monitoring', 'reporting'],
        'qualification': ['unseen_real_signals', 'noise_and_missing_data',
                          'false_alarm_and_miss_rates', 'explanation_matches_evidence'],
    },
    'budget_manager': {
        'name_pl': 'Zarządca budżetu i danych',
        'competences': ['document_import', 'reconciliation', 'categorisation',
                        'obligations_calendar', 'cashflow_forecast', 'budget_planning',
                        'scenario_comparison', 'monitoring', 'reporting', 'data_revision'],
        'qualification': ['unseen_document_formats', 'exact_balance_and_currency',
                          'corrections_and_duplicates', 'forecast_backtesting',
                          'persistent_state_recovery'],
    },
    'subject_tutor': {
        'name_pl': 'Wykładowca i nauczyciel przedmiotu',
        'competences': ['interpret_task', 'subject_prerequisites', 'method_selection',
                        'stepwise_reasoning', 'diagram_or_plot', 'error_diagnosis',
                        'adaptive_explanation', 'exercise_generation', 'progress_memory',
                        'answer_verification'],
        'qualification': ['unseen_task_families', 'counterexamples_and_domain',
                          'correct_intermediate_steps', 'learner_misconceptions',
                          'paraphrases_and_followup_dialogue'],
    },
}

AUTONOMY_TARGET = {
    'status': 'target_not_qualification',
    'cycle': ['understand_goal', 'plan', 'execute', 'verify', 'save_state', 'continue'],
    'metrics': ['correct_completion_without_help', 'consultations_per_task',
                'incorrect_autonomous_actions', 'recovery_after_interruption',
                'successful_resume_after_consultation'],
    'consultation': {
        'external_provider_connected': False,
        'request_fields': ['goal', 'source_evidence', 'completed_steps', 'specific_problem', 'question'],
        'response_use': 'verify_before_applying_then_resume',
    },
}


def role_matrix():
    columns = sorted({c for spec in ROLES.values() for c in spec['competences']})
    return {'schema': 'tsi.target_roles/1', 'status': 'target_not_qualification',
            'roles': list(ROLES), 'columns': columns,
            'matrix': [[int(c in spec['competences']) for c in columns] for spec in ROLES.values()],
            'specifications': ROLES, 'autonomy_target': AUTONOMY_TARGET}
