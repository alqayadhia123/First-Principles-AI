INSERT OR IGNORE INTO license_policy VALUES
('CC0-1.0',1,1,0,0,'Public domain dedication'),
('CC-BY-4.0',1,1,1,0,'Attribution required'),
('CC-BY-SA-4.0',1,1,1,1,'Attribution and share-alike'),
('CC-BY-NC-4.0',1,0,1,0,'Non-commercial; local research use only subject to terms'),
('CC-BY-NC-SA-4.0',1,0,1,1,'Non-commercial share-alike'),
('CC-BY-ND-4.0',1,0,1,0,'No derivatives; local handling requires case-specific review'),
('CC-BY-NC-ND-4.0',1,0,1,0,'Non-commercial, no derivatives'),
('ALL-RIGHTS-RESERVED',0,0,0,0,'No reuse permission established'),
('UNKNOWN',0,0,0,0,'License not established');

INSERT OR IGNORE INTO defect_type
(code,name_ar,name_en,origin,description,repair_is_ambiguous) VALUES
('REVERSED_LINES','أسطر معكوسة','Reversed lines','both','Generic candidate label; must not conflate character reversal and word-order reversal.',1),
('CHARACTER_REVERSAL','قلب محارف السطر','Character reversal','injected','Reverse Unicode character order in selected lines; this is not word-order reversal.',1),
('WORD_ORDER_SHUFFLE','خلط ترتيب الكلمات','Word-order shuffle','injected','Shuffle tokens within selected lines while retaining the token multiset.',1),
('LAM_ALEF_SWAP','اضطراب لام-ألف','Lam-alef ordering anomaly','both','Candidate pattern only; not proof of intended original text.',1),
('PRESENTATION_FORMS','أشكال العرض العربية','Arabic presentation forms','both','Compatibility forms; record before NFKC normalization.',0),
('DETACHED_DIACRITICS','تشكيل منفصل','Detached diacritics','natural','Diacritics detached from their base characters.',1),
('LETTER_SPACING','تفريق الحروف','Letter spacing','natural','Arabic letters separated by extraction-introduced spaces.',1),
('SPLIT_ARTICLE','فصل أداة التعريف','Split Arabic article','natural','Possible split between ال and the following word.',1),
('GLUED_WORDS','التصاق الكلمات','Glued words','natural','Possible missing spaces; token length alone is not ground truth.',1),
('MOJIBAKE','فساد الترميز','Mojibake','both','Text decoded with an incompatible character encoding.',1),
('SCANNED_PAGE','صفحة منخفضة النص','Low-text or scanned page','natural','Low extracted text volume; requires visual confirmation.',1),
('PUNCT_MISPLACED','علامات ترقيم مشبوهة','Suspicious punctuation placement','natural','Heuristic indicator only.',1);

INSERT OR IGNORE INTO corruption_condition VALUES
('C0',NULL,0.0,'Untouched source baseline',1),
('C1','CHARACTER_REVERSAL',0.10,'10% of eligible lines transformed',0),
('C2','CHARACTER_REVERSAL',0.30,'30% of eligible lines transformed',0),
('C3','CHARACTER_REVERSAL',0.60,'60% of eligible lines transformed',0),
('C4','WORD_ORDER_SHUFFLE',0.30,'30% of eligible lines have word order shuffled',0),
('C5','PRESENTATION_FORMS',0.30,'30% of eligible lines converted to Arabic presentation forms',0);

INSERT OR IGNORE INTO repair_config VALUES
('R0','Identity','No text transformation',0),
('R1','Unicode normalization','NFKC and conservative removal of bidi controls/tatweel',0),
('R2','Human-reviewed candidates','R1 plus separately logged ambiguous repair candidates; never auto-approve',0);

INSERT OR IGNORE INTO chunker_config
(chunker_id,family,max_chars,overlap_units,min_chars,uses_headings,title_chain_prefix,is_baseline,notes) VALUES
('K0','fixed',500,0,0,0,0,1,'Fixed character baseline'),
('K1','recursive',500,1,0,0,0,1,'Recursive baseline'),
('K4','structure',800,1,150,1,1,0,'Structure-aware chunking aligned with package implementation');

INSERT OR IGNORE INTO retriever_config VALUES
('BM25_OWN','bm25',NULL,NULL,NULL,'{"k1":1.5,"b":0.75}',1),
('E5_SMALL','dense','intfloat/multilingual-e5-small','query: ','passage: ','{}',0),
('HYBRID_RRF','hybrid',NULL,NULL,NULL,'{"fusion":"rrf","rrf_k":60}',0);

INSERT OR IGNORE INTO experiment(name,description,status) VALUES
('E1_reversal_gradient','Compare retrieval under C0-C3 corruption conditions using paired query-level metrics.','planned'),
('E2_defect_family','Compare distinct Arabic extraction defect families; run only when validated corruption generators exist.','planned'),
('E3_repair_recovery','Measure repair recovery against C0/R0 with explicit no-gap handling.','planned');
