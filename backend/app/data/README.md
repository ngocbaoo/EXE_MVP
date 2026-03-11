# Data Files

`cv_section_headers.json`
- Synonyms for Vietnamese/English CV section detection.

`skill_normalization.json`
- Lightweight normalization map used in MVP post-processing.
- Scope is intentionally small and focused on demo roles.

`normalization_rules.json`
- STT post-processing aliases, filler words, and basic noise tokens.

`domain_lexicon/*.json`
- Domain vocabulary used for STT prompt-building and transcript normalization.

`interview_prompts/*.txt`
- Prompt templates for interviewer/evaluator and role-specific behavior.

`rubrics/*.json`
- Role-level scoring dimensions and red-flag definitions for evaluator LLM.

`role_kb.json`
- Planner/evidence configuration:
  - `roles -> <role> -> evidence_unit + levels -> <level> -> topic_thresholds + agenda`
  - `depth_signal_definitions` for rule-based evidence/depth extraction.
  - Business roles (`hr`, `marketing`) use experience/campaign evidence tags to avoid forcing project-only prompts.
