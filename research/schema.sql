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
