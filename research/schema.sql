PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS license_policy (
  spdx TEXT PRIMARY KEY,
  allow_local_use INTEGER NOT NULL CHECK (allow_local_use IN (0,1)),
  allow_redistribution INTEGER NOT NULL CHECK (allow_redistribution IN (0,1)),
  requires_attribution INTEGER NOT NULL CHECK (requires_attribution IN (0,1)),
  share_alike INTEGER NOT NULL DEFAULT 0 CHECK (share_alike IN (0,1)),
  notes TEXT
);

CREATE TABLE IF NOT EXISTS document (
  doc_id INTEGER PRIMARY KEY,
  title TEXT NOT NULL,
  pdf_path TEXT NOT NULL,
  sha256 TEXT NOT NULL UNIQUE CHECK (length(sha256)=64),
  n_pages INTEGER,
  split TEXT NOT NULL DEFAULT 'unassigned' CHECK (split IN ('dev','test','unassigned')),
  status TEXT NOT NULL DEFAULT 'candidate'
    CHECK (status IN ('candidate','needs_review','accepted','rejected')),
  reject_reason TEXT,
  registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS license_evidence (
  evidence_id INTEGER PRIMARY KEY,
  doc_id INTEGER NOT NULL REFERENCES document(doc_id) ON DELETE CASCADE,
  source TEXT NOT NULL CHECK (source IN
    ('crossref','openalex','doaj','pdf','article_page','journal_policy','publisher_email','manual')),
  license_spdx TEXT NOT NULL REFERENCES license_policy(spdx),
  evidence_text TEXT,
  evidence_url TEXT,
  snapshot_path TEXT,
  confidence TEXT NOT NULL CHECK (confidence IN ('high','medium','low')),
  human_verified INTEGER NOT NULL DEFAULT 0 CHECK (human_verified IN (0,1)),
  verified_by TEXT,
  checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (human_verified=0 OR (verified_by IS NOT NULL AND length(trim(verified_by))>0))
);

CREATE TRIGGER IF NOT EXISTS document_accept_insert
BEFORE INSERT ON document WHEN NEW.status='accepted'
BEGIN SELECT RAISE(ABORT,'register as candidate, verify license evidence, then accept'); END;

CREATE TRIGGER IF NOT EXISTS document_accept_update
BEFORE UPDATE OF status ON document
WHEN NEW.status='accepted' AND NOT EXISTS (
  SELECT 1 FROM license_evidence e
  JOIN license_policy p ON p.spdx=e.license_spdx
  WHERE e.doc_id=NEW.doc_id AND e.human_verified=1
    AND e.confidence IN ('high','medium') AND p.allow_local_use=1
)
BEGIN SELECT RAISE(ABORT,'acceptance requires human-verified high/medium evidence permitting local use'); END;

CREATE TABLE IF NOT EXISTS defect_type (
  code TEXT PRIMARY KEY,
  name_ar TEXT NOT NULL,
  name_en TEXT NOT NULL,
  origin TEXT NOT NULL CHECK (origin IN ('natural','injected','both')),
  description TEXT NOT NULL,
  repair_is_ambiguous INTEGER NOT NULL DEFAULT 1 CHECK (repair_is_ambiguous IN (0,1))
);

CREATE TABLE IF NOT EXISTS extractor (
  extractor_id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  version TEXT NOT NULL,
  notes TEXT,
  UNIQUE(name,version)
);

CREATE TABLE IF NOT EXISTS extraction_run (
  ex_run_id INTEGER PRIMARY KEY,
  doc_id INTEGER NOT NULL REFERENCES document(doc_id) ON DELETE CASCADE,
  extractor_id INTEGER NOT NULL REFERENCES extractor(extractor_id),
  params_json TEXT NOT NULL DEFAULT '{}',
  raw_text_path TEXT,
  started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(doc_id,extractor_id,params_json)
);

CREATE TABLE IF NOT EXISTS page_quality (
  pq_id INTEGER PRIMARY KEY,
  ex_run_id INTEGER NOT NULL REFERENCES extraction_run(ex_run_id) ON DELETE CASCADE,
  page_no INTEGER NOT NULL CHECK (page_no>0),
  chars INTEGER NOT NULL CHECK (chars>=0),
  arabic_ratio REAL CHECK (arabic_ratio IS NULL OR arabic_ratio BETWEEN 0 AND 1),
  alphabetic_chars INTEGER NOT NULL DEFAULT 0 CHECK (alphabetic_chars>=0),
  replacement_control_chars INTEGER NOT NULL DEFAULT 0 CHECK (replacement_control_chars>=0),
  presentation_chars INTEGER NOT NULL DEFAULT 0 CHECK (presentation_chars>=0),
  presentation_ratio REAL NOT NULL DEFAULT 0 CHECK (presentation_ratio BETWEEN 0 AND 1),
  mojibake_signals INTEGER NOT NULL DEFAULT 0 CHECK (mojibake_signals>=0),
  spaced_letter_runs INTEGER NOT NULL DEFAULT 0 CHECK (spaced_letter_runs>=0),
  glued_long_tokens INTEGER NOT NULL DEFAULT 0 CHECK (glued_long_tokens>=0),
  tashkeel_line_starts INTEGER NOT NULL DEFAULT 0 CHECK (tashkeel_line_starts>=0),
  duplicate_line_ratio REAL NOT NULL DEFAULT 0 CHECK (duplicate_line_ratio BETWEEN 0 AND 1),
  arabic_integrity_verdict TEXT NOT NULL DEFAULT 'unknown',
  reversal_heuristic_score REAL NOT NULL DEFAULT 0,
  lam_alef_bad_hits INTEGER NOT NULL DEFAULT 0 CHECK (lam_alef_bad_hits>=0),
  lam_alef_good_hits INTEGER NOT NULL DEFAULT 0 CHECK (lam_alef_good_hits>=0),
  lam_alef_suspicious INTEGER NOT NULL DEFAULT 0 CHECK (lam_alef_suspicious>=0),
  encoding_recovery_available INTEGER NOT NULL DEFAULT 0 CHECK (encoding_recovery_available IN (0,1)),
  encoding_recovery_encoding TEXT NOT NULL DEFAULT '',
  flags_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL CHECK (status IN ('ok','warn','fail')),
  checker_version TEXT NOT NULL,
  UNIQUE(ex_run_id,page_no,checker_version)
);

CREATE TABLE IF NOT EXISTS page_flag (
  pq_id INTEGER NOT NULL REFERENCES page_quality(pq_id) ON DELETE CASCADE,
  defect_code TEXT NOT NULL REFERENCES defect_type(code),
  score REAL CHECK (score IS NULL OR score BETWEEN 0 AND 1),
  PRIMARY KEY(pq_id,defect_code)
);

CREATE TABLE IF NOT EXISTS corruption_condition (
  cond_id TEXT PRIMARY KEY,
  defect_code TEXT REFERENCES defect_type(code),
  ratio REAL CHECK (ratio IS NULL OR ratio BETWEEN 0 AND 1),
  description TEXT NOT NULL,
  is_sanity_check INTEGER NOT NULL DEFAULT 0 CHECK (is_sanity_check IN (0,1))
);

CREATE TABLE IF NOT EXISTS experiment (
  exp_id INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  hyp_id TEXT REFERENCES hypothesis(hyp_id),
  description TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'planned'
    CHECK (status IN ('planned','running','done','abandoned'))
);

CREATE TABLE IF NOT EXISTS query_item (
  query_id INTEGER PRIMARY KEY,
  doc_id INTEGER NOT NULL REFERENCES document(doc_id),
  text TEXT NOT NULL CHECK (length(trim(text))>0),
  split TEXT NOT NULL CHECK (split IN ('dev','test')),
  status TEXT NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft','audited','approved','rejected')),
  max_shared_ngram INTEGER,
  CHECK (status<>'approved' OR (max_shared_ngram IS NOT NULL AND max_shared_ngram<=2))
);

CREATE TABLE IF NOT EXISTS qrel (
  qrel_id INTEGER PRIMARY KEY,
  query_id INTEGER NOT NULL REFERENCES query_item(query_id) ON DELETE CASCADE,
  doc_id INTEGER NOT NULL REFERENCES document(doc_id),
  page_no INTEGER,
  line_start INTEGER NOT NULL,
  line_end INTEGER NOT NULL,
  grade INTEGER NOT NULL CHECK (grade IN (0,1,2)),
  annotator_code TEXT NOT NULL,
  is_final INTEGER NOT NULL DEFAULT 0 CHECK (is_final IN (0,1)),
  CHECK (line_end>=line_start)
);

CREATE TABLE IF NOT EXISTS repair_config (
  repair_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  steps TEXT NOT NULL,
  automatic_approval INTEGER NOT NULL DEFAULT 0 CHECK (automatic_approval IN (0,1))
);

CREATE TABLE IF NOT EXISTS chunker_config (
  chunker_id TEXT PRIMARY KEY,
  family TEXT NOT NULL CHECK (family IN ('fixed','recursive','sentence','structure','semantic')),
  max_chars INTEGER CHECK (max_chars IS NULL OR max_chars>0),
  overlap_units INTEGER NOT NULL DEFAULT 0 CHECK (overlap_units>=0),
  min_chars INTEGER CHECK (min_chars IS NULL OR min_chars>=0),
  uses_headings INTEGER NOT NULL DEFAULT 0 CHECK (uses_headings IN (0,1)),
  title_chain_prefix INTEGER NOT NULL DEFAULT 0 CHECK (title_chain_prefix IN (0,1)),
  is_baseline INTEGER NOT NULL DEFAULT 0 CHECK (is_baseline IN (0,1)),
  notes TEXT
);

CREATE TABLE IF NOT EXISTS retriever_config (
  retriever_id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('bm25','dense','hybrid')),
  model_name TEXT,
  query_prefix TEXT,
  passage_prefix TEXT,
  params_json TEXT NOT NULL DEFAULT '{}',
  from_scratch INTEGER NOT NULL DEFAULT 0 CHECK (from_scratch IN (0,1))
);

CREATE TABLE IF NOT EXISTS experiment_run (
  run_id INTEGER PRIMARY KEY,
  exp_id INTEGER NOT NULL REFERENCES experiment(exp_id),
  cond_id TEXT NOT NULL REFERENCES corruption_condition(cond_id),
  repair_id TEXT NOT NULL REFERENCES repair_config(repair_id),
  chunker_id TEXT NOT NULL REFERENCES chunker_config(chunker_id),
  retriever_id TEXT NOT NULL REFERENCES retriever_config(retriever_id),
  seed INTEGER NOT NULL,
  k INTEGER NOT NULL CHECK (k>0),
  split TEXT NOT NULL CHECK (split IN ('dev','test')),
  git_commit TEXT NOT NULL CHECK (git_commit<>'local'),
  env_json TEXT NOT NULL,
  started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(exp_id,cond_id,repair_id,chunker_id,retriever_id,seed,k,split)
);

CREATE TABLE IF NOT EXISTS run_query_result (
  run_id INTEGER NOT NULL REFERENCES experiment_run(run_id) ON DELETE CASCADE,
  query_id INTEGER NOT NULL REFERENCES query_item(query_id),
  hit REAL CHECK (hit IS NULL OR hit BETWEEN 0 AND 1),
  recall REAL CHECK (recall IS NULL OR recall BETWEEN 0 AND 1),
  mrr REAL CHECK (mrr IS NULL OR mrr BETWEEN 0 AND 1),
  ndcg REAL CHECK (ndcg IS NULL OR ndcg BETWEEN 0 AND 1),
  first_rel_rank INTEGER CHECK (first_rel_rank IS NULL OR first_rel_rank>0),
  latency_ms REAL CHECK (latency_ms IS NULL OR latency_ms>=0),
  PRIMARY KEY(run_id,query_id)
);

CREATE TABLE IF NOT EXISTS stat_test (
  test_id INTEGER PRIMARY KEY,
  exp_id INTEGER NOT NULL REFERENCES experiment(exp_id),
  comparison_key TEXT NOT NULL,
  group_a TEXT NOT NULL,
  group_b TEXT NOT NULL,
  metric TEXT NOT NULL CHECK (metric IN ('hit','recall','mrr','ndcg')),
  n_queries INTEGER NOT NULL CHECK (n_queries>0),
  mean_diff REAL,
  ci_low REAL,
  ci_high REAL,
  p_raw REAL CHECK (p_raw IS NULL OR p_raw BETWEEN 0 AND 1),
  p_adj REAL CHECK (p_adj IS NULL OR p_adj BETWEEN 0 AND 1),
  correction TEXT NOT NULL DEFAULT 'holm',
  n_boot INTEGER NOT NULL DEFAULT 10000 CHECK (n_boot>=100),
  UNIQUE(exp_id,comparison_key,metric),
  CHECK (ci_low IS NULL OR ci_high IS NULL OR ci_low<=ci_high)
);

CREATE INDEX IF NOT EXISTS idx_document_status ON document(status,split);
CREATE INDEX IF NOT EXISTS idx_license_doc ON license_evidence(doc_id);
CREATE INDEX IF NOT EXISTS idx_page_run ON page_quality(ex_run_id);
CREATE INDEX IF NOT EXISTS idx_qrel_query ON qrel(query_id,is_final);
CREATE INDEX IF NOT EXISTS idx_run_condition ON experiment_run(cond_id,retriever_id,chunker_id,repair_id);
CREATE INDEX IF NOT EXISTS idx_result_query ON run_query_result(query_id);

CREATE TABLE IF NOT EXISTS journal (
  journal_id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  publisher TEXT,
  country TEXT,
  languages TEXT,
  journal_license TEXT REFERENCES license_policy(spdx),
  license_scope TEXT NOT NULL DEFAULT 'journal' CHECK (license_scope IN ('journal','article')),
  doaj_url TEXT,
  source_note TEXT,
  verified INTEGER NOT NULL DEFAULT 0 CHECK (verified IN (0,1)),
  verified_on TEXT
);

CREATE TABLE IF NOT EXISTS document_journal (
  doc_id INTEGER PRIMARY KEY REFERENCES document(doc_id) ON DELETE CASCADE,
  journal_id INTEGER NOT NULL REFERENCES journal(journal_id)
);

CREATE TABLE IF NOT EXISTS ground_truth_page (
  doc_id INTEGER NOT NULL REFERENCES document(doc_id) ON DELETE CASCADE,
  page_no INTEGER NOT NULL CHECK (page_no>0),
  text_path TEXT NOT NULL,
  method TEXT NOT NULL CHECK (method IN ('publisher_text','manual_correction','html_version')),
  verified_by TEXT,
  PRIMARY KEY(doc_id,page_no)
);

CREATE TABLE IF NOT EXISTS extraction_eval (
  ex_run_id INTEGER NOT NULL REFERENCES extraction_run(ex_run_id) ON DELETE CASCADE,
  page_no INTEGER NOT NULL CHECK (page_no>0),
  cer REAL CHECK (cer IS NULL OR cer>=0),
  wer REAL CHECK (wer IS NULL OR wer>=0),
  PRIMARY KEY(ex_run_id,page_no)
);

CREATE TABLE IF NOT EXISTS detector_validation (
  validation_id INTEGER PRIMARY KEY,
  defect_code TEXT NOT NULL REFERENCES defect_type(code),
  checker_version TEXT NOT NULL,
  n_pages INTEGER NOT NULL CHECK (n_pages>0),
  tp INTEGER NOT NULL CHECK (tp>=0),
  fp INTEGER NOT NULL CHECK (fp>=0),
  fn INTEGER NOT NULL CHECK (fn>=0),
  tn INTEGER NOT NULL CHECK (tn>=0),
  labeled_by TEXT,
  validated_on TEXT
);

CREATE TABLE IF NOT EXISTS annotator (
  annotator_id INTEGER PRIMARY KEY,
  code TEXT NOT NULL UNIQUE,
  role TEXT NOT NULL CHECK (role IN ('author','judge','adjudicator')),
  training_done INTEGER NOT NULL DEFAULT 0 CHECK (training_done IN (0,1))
);

CREATE TABLE IF NOT EXISTS research_question (
  rq_id TEXT PRIMARY KEY,
  text_ar TEXT NOT NULL,
  is_optional INTEGER NOT NULL DEFAULT 0 CHECK (is_optional IN (0,1))
);

CREATE TABLE IF NOT EXISTS hypothesis (
  hyp_id TEXT PRIMARY KEY,
  rq_id TEXT NOT NULL REFERENCES research_question(rq_id),
  text_ar TEXT NOT NULL,
  rejection_rule TEXT NOT NULL,
  preregistered_at TEXT,
  outcome TEXT NOT NULL DEFAULT 'untested'
    CHECK (outcome IN ('untested','supported','rejected','inconclusive'))
);

CREATE TABLE IF NOT EXISTS research_gap (
  gap_id INTEGER PRIMARY KEY,
  text_ar TEXT NOT NULL,
  addressed_by TEXT
);

CREATE TABLE IF NOT EXISTS field_problem (
  problem_id INTEGER PRIMARY KEY,
  stakeholder TEXT NOT NULL,
  problem_ar TEXT NOT NULL,
  validation_status TEXT NOT NULL DEFAULT 'hypothesis'
    CHECK (validation_status IN ('hypothesis','confirmed','refuted')),
  component TEXT
);

CREATE TABLE IF NOT EXISTS field_interview (
  interview_id INTEGER PRIMARY KEY,
  problem_id INTEGER REFERENCES field_problem(problem_id),
  stakeholder TEXT NOT NULL,
  interviewed_on TEXT NOT NULL,
  institution TEXT,
  consent INTEGER NOT NULL CHECK (consent IN (0,1)),
  finding TEXT,
  anonymized INTEGER NOT NULL DEFAULT 1 CHECK (anonymized IN (0,1))
);

CREATE TABLE IF NOT EXISTS archive_survey (
  survey_id INTEGER PRIMARY KEY,
  institution TEXT NOT NULL,
  collection TEXT,
  surveyed_on TEXT NOT NULL,
  n_files INTEGER NOT NULL CHECK (n_files>=0),
  n_with_text_layer INTEGER,
  n_scanned INTEGER,
  n_defective_sample INTEGER,
  sample_size INTEGER,
  note TEXT
);

CREATE TABLE IF NOT EXISTS threat (
  threat_id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('internal','construct','external','conclusion')),
  text_ar TEXT NOT NULL,
  mitigation_ar TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','mitigated','accepted'))
);

CREATE TABLE IF NOT EXISTS task (
  task_id INTEGER PRIMARY KEY,
  week_start INTEGER NOT NULL,
  week_end INTEGER NOT NULL,
  title_ar TEXT NOT NULL,
  deliverable TEXT,
  status TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','doing','done','blocked')),
  depends_on INTEGER REFERENCES task(task_id),
  CHECK (week_end>=week_start)
);

CREATE TABLE IF NOT EXISTS reference_item (
  ref_id INTEGER PRIMARY KEY,
  title TEXT NOT NULL,
  venue TEXT,
  identifier TEXT,
  used_for TEXT,
  verified_against_source INTEGER NOT NULL DEFAULT 0 CHECK (verified_against_source IN (0,1))
);

CREATE TABLE IF NOT EXISTS artifact (
  artifact_id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('code','data','report','figure','paper','ci_log')),
  path TEXT NOT NULL,
  sha256 TEXT,
  exp_id INTEGER REFERENCES experiment(exp_id),
  created_at TEXT NOT NULL
);
