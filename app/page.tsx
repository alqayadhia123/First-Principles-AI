"use client";

import { useEffect, useRef, useState } from "react";

type PageReport = {
  page: number; chars: number; arabic_letter_ratio: number; arabic_letters: number;
  arabic_base_letters: number; arabic_presentation_letters: number; presentation_chars: number;
  presentation_ratio: number; replacement_chars: number; control_chars: number;
  bidi_control_chars: number; replacement_control_chars: number; mojibake_signals: number;
  spaced_letter_runs: number; glued_long_tokens: number; duplicate_line_ratio: number;
  integrity_verdict: string; status: "ok" | "warn"; flags: string[];
};
type PdfResult = {
  mode: "pdf"; filename: string; sha256: string; page_count: number; total_chars: number;
  pages: PageReport[]; warnings: string[]; warning_counts: Record<string, number>;
  warning_types_count: number; text_preview: string; limitations: string[];
};
type Chunk = { index: number; text: string; kind: string; section_path: string[]; start_char: number; end_char: number };
type ChunkResult = { mode: "chunk"; chunk_count: number; chunks: Chunk[]; method: string; notice: string };
type RetrievalQuery = { query_id: string; query: string; relevant_count: number; retrieved_ids: string[]; hits: string[]; recall_at_k: number; reciprocal_rank: number; ndcg_at_k: number; ranked: { id: string; score: number; snippet: string }[] };
type RetrievalResult = { mode: string; retriever: string; metrics: { recall_at_k: number; mrr: number; ndcg_at_k: number; query_count: number; document_count: number; k: number }; queries: RetrievalQuery[]; limitations: string[] };
type Experiment = { id: string; name: string; created_at: string; retriever: string; metrics: RetrievalResult["metrics"]; source: string; };
type Tab = "pdf" | "chunk" | "retrieval" | "experiments";
type Locale = "ar" | "en";

const copy = {
  ar: {
    workspace: "مساحة العمل", dashboard: "لوحة المختبر", pdf: "فحص ملفات PDF", chunk: "مختبر التقطيع",
    retrieval: "تقييم الاسترجاع", experiments: "سجل التجارب", integrity: "نزاهة بحثية أولاً",
    integrityText: "المؤشرات لا تعادل الحقيقة المرجعية.", repo: "مستودع المشروع ↗", version: "الإصدار 0.2.0 · معاينة بحثية",
    lab: "المختبر البحثي", pdfTitle: "فحص جودة PDF", chunkTitle: "تقطيع المستندات",
    retrievalTitle: "تقييم الاسترجاع", experimentsTitle: "سجل التجارب", engineChecking: "جارٍ فحص المحرك",
    engineOnline: "محرك التحليل متصل", engineOffline: "المحرك غير متاح", heading: "مختبر تحليل المستندات",
    intro: "افحص سلامة النص العربي، واختبر التقطيع البنيوي، وقيّم الاسترجاع بمقاييس قابلة للمراجعة.",
    research: "تنبيه منهجي:", notice: "الكواشف استدلالية. لا تُعامل التنبيهات كتصنيفات مؤكدة، ولا تعتمد نتائج بحثية قبل مراجعة بشرية وبيانات مرجعية موثقة.",
    tabPdf: "فحص PDF", tabChunk: "تقطيع النص", tabRetrieval: "تقييم الاسترجاع", tabExperiments: "سجل التجارب",
    uploadTitle: "تحميل مستند PDF", uploadDesc: "ارفع مستنداً يحتوي على نص قابل للاستخراج.",
    chooseFile: "انقر لاختيار ملف آخر", choosePrompt: "انقر لاستعراض الملفات من جهازك", maxPdf: "PDF · حتى 4 MB · 30 صفحة كحد أقصى",
    analyze: "بدء فحص المستند", analyzing: "جارٍ التحليل...", privacy: "يعالج الملف مؤقتاً ولا يُحفظ على الخادم.",
    diagnostics: "ما الذي نفحصه؟", diagnosticsDesc: "مؤشرات على مستوى الصفحة من محرك PDF الحالي.",
    diag1: "سلامة النص العربي", diag1d: "سلامة الترميز ومؤشرات الانعكاس",
    diag2: "كثافة الحروف العربية", diag2d: "نسبة الحروف العربية إلى الأبجدية",
    diag3: "تفكيك الكلمات والتلاصق", diag3d: "مسافات داخل الكلمات ورموز طويلة",
    diag4: "تكرار الأسطر وحجم النص", diag4d: "إشارات الصفحات الفارغة أو المتكررة",
    report: "تقرير فحص المستند", pages: "عدد الصفحات", extractedPages: "صفحة مستخرجة",
    chars: "إجمالي المحارف", textLayer: "من طبقة النص", warned: "صفحات بتنبيهات", humanReview: "تحتاج فحصاً بشرياً",
    signals: "إشارات مختلفة", signalTypes: "أنواع مؤشرات مرصودة", pageDetails: "تفاصيل الصفحات",
    page: "الصفحة", arabicRatio: "نسبة العربية", forms: "أشكال العرض", replacement: "الاستبدال",
    controls: "التحكم", bidi: "اتجاه النص", encoding: "إشارات الترميز", status: "الحالة",
    review: "مراجعة", prelimOk: "سليم مبدئياً", found: "المؤشرات المكتشفة", types: "نوع",
    limitations: "حدود التقرير", readCarefully: "اقرأ بعناية", preview: "معاينة النص المستخرج",
    firstChars: "أول 6,000 محرف", noText: "لم يتم استخراج نص من طبقة PDF.",
    noFlags: "لم تُسجل مؤشرات وفق العتبات الحالية. هذا لا يثبت خلو المستند من العيوب.",
    chunkLab: "اختبر التقطيع البنيوي", chunkDesc: "أدخل نصاً عربياً أو إنجليزياً لمعاينة المقاطع وبياناتها الوصفية.",
    docText: "نص المستند", maxChunk: "الحد الأقصى للمقطع", charsCount: "حرف",
    runChunk: "تشغيل التقطيع", chunking: "جارٍ التقطيع...", chunkResult: "نتيجة التقطيع",
    chunkCount: "مقطع", structureAware: "تقطيع بنيوي", retrievalLab: "مختبر تقييم الاسترجاع",
    retrievalDesc: "شغّل BM25 على مجموعة مستنداتك وأسئلتك، مع أحكام صلة (qrels) تحددها أنت.",
    lexicalOnly: "المحرك الحالي: BM25 Okapi (استرجاع معجمي). التضمين الكثيف والاسترجاع الهجين غير منفذين بعد.",
    docsJson: "المستندات (JSON)", queriesJson: "الاستعلامات وأحكام الصلة (JSON)",
    docsHint: "كل مستند يحتاج id و text. استخدم معرفات ثابتة وفريدة.",
    queriesHint: "كل استعلام يحتاج id و text و relevant_ids (معرفات المستندات ذات الصلة).",
    topK: "قيمة k", runEval: "تشغيل تقييم الاسترجاع", running: "جارٍ التقييم...",
    loadExample: "تحميل مثال توضيحي", clearInputs: "مسح المدخلات",
    demoWarning: "المثال اصطناعي لاختبار عمل الواجهة فقط؛ لا يمثل مجموعة بيانات بحثية ولا يدعم استنتاجاً علمياً.",
    resultMetrics: "مقاييس الاسترجاع", recall: "Recall@k", mrr: "MRR", ndcg: "nDCG@k",
    queryResults: "نتائج كل استعلام", rankedDocs: "ترتيب المستندات", retrieved: "المستندات المسترجعة",
    relevantHits: "إصابات ذات صلة", saveExperiment: "حفظ ملخص التجربة", saved: "حُفظ الملخص محلياً",
    evalLimitations: "حدود التقييم", localLog: "السجل محفوظ في هذا المتصفح فقط ولا تتم مزامنته مع الخادم أو حسابات أخرى.",
    experimentName: "اسم التجربة", experimentNamePlaceholder: "مثال: Arabic BM25 — baseline 01",
    history: "التجارب المحفوظة", noExperiments: "لا توجد تجارب محفوظة بعد. شغّل التقييم ثم احفظ ملخصه.",
    date: "التاريخ", retriever: "المسترجع", documents: "المستندات", queries: "الاستعلامات",
    exportLog: "تصدير السجل JSON", clearLog: "حذف السجل المحلي", confirmClear: "هل تريد حذف جميع ملخصات التجارب من هذا المتصفح؟",
    loadError: "تعذر قراءة JSON. تحقق من الصياغة والمعرفات.", emptyError: "أدخل نصاً صالحاً قبل التشغيل.",
    invalidFile: "يرجى اختيار ملف PDF فقط.", tooLarge: "حجم الملف يتجاوز الحد الحالي (4 ميغابايت).",
    fileFailed: "فشل تحليل الملف.", chunkFailed: "تعذر تقطيع النص.", retrievalFailed: "تعذر تنفيذ تقييم الاسترجاع.",
    runNameRequired: "أدخل اسماً للتجربة أولاً.", noResultToSave: "شغّل التقييم قبل حفظ التجربة.",
    footer: "صُمم للشفافية وقابلية إعادة الإنتاج · لا ادعاءات أداء دون تجارب موثقة",
    heuristic: "مؤشرات استدلالية وليست حقيقة مرجعية.", binaryQrels: "أحكام الصلة ثنائية ومن إدخال المستخدم.",
    noCI: "لا توجد فواصل ثقة أو اختبارات دلالة إحصائية.", noBenchmark: "لا تتضمن المنصة مجموعة benchmark معتمدة.",
    noDense: "Dense وHybrid غير متاحين في هذا الإصدار.", stateless: "لا يحفظ خادم الاسترجاع محتوى الطلب.",
    download: "تنزيل", remove: "حذف", language: "اللغة", macro: "متوسط كلي", meanReciprocalRank: "متوسط الرتبة العكسية", normalizedDcg: "الربح التراكمي المخصوم المعياري"
  },
  en: {
    workspace: "Workspace", dashboard: "Lab overview", pdf: "PDF diagnostics", chunk: "Chunking lab",
    retrieval: "Retrieval evaluation", experiments: "Experiment log", integrity: "Research integrity first",
    integrityText: "Signals are not ground truth.", repo: "Project repository ↗", version: "VERSION 0.2.0 · RESEARCH PREVIEW",
    lab: "Research lab", pdfTitle: "PDF quality check", chunkTitle: "Document chunking",
    retrievalTitle: "Retrieval evaluation", experimentsTitle: "Experiment log", engineChecking: "Checking engine",
    engineOnline: "Analysis engine online", engineOffline: "Engine unavailable", heading: "Document analysis lab",
    intro: "Inspect Arabic text integrity, test structure-aware chunking, and evaluate retrieval with reviewable metrics.",
    research: "Methodological note:", notice: "Detectors are heuristic. Alerts are not confirmed labels; research claims require human review and documented reference data.",
    tabPdf: "PDF diagnostics", tabChunk: "Text chunking", tabRetrieval: "Retrieval evaluation", tabExperiments: "Experiment log",
    uploadTitle: "Upload a PDF", uploadDesc: "Upload a document with an extractable text layer.",
    chooseFile: "Choose another file", choosePrompt: "Browse files on your device", maxPdf: "PDF · up to 4 MB · 30 pages max",
    analyze: "Analyze document", analyzing: "Analyzing...", privacy: "The file is processed temporarily and is not stored on the server.",
    diagnostics: "What is inspected?", diagnosticsDesc: "Page-level signals from the current PDF engine.",
    diag1: "Arabic text integrity", diag1d: "Encoding integrity and reversal signals",
    diag2: "Arabic character density", diag2d: "Arabic letters as a share of alphabetic characters",
    diag3: "Word splitting and concatenation", diag3d: "Internal spaces and unusually long tokens",
    diag4: "Repeated lines and text volume", diag4d: "Potentially empty or repeated pages",
    report: "Document analysis report", pages: "Pages", extractedPages: "pages extracted",
    chars: "Total characters", textLayer: "from the text layer", warned: "Flagged pages", humanReview: "require human review",
    signals: "Distinct signals", signalTypes: "observed signal types", pageDetails: "Page details",
    page: "Page", arabicRatio: "Arabic ratio", forms: "Presentation forms", replacement: "Replacement",
    controls: "Controls", bidi: "Bidi controls", encoding: "Encoding signals", status: "Status",
    review: "Review", prelimOk: "No heuristic flags", found: "Detected signals", types: "types",
    limitations: "Report limitations", readCarefully: "READ CAREFULLY", preview: "Extracted text preview",
    firstChars: "First 6,000 characters", noText: "No text was extracted from the PDF text layer.",
    noFlags: "No signals were raised at the current thresholds. This does not prove the document is defect-free.",
    chunkLab: "Test structure-aware chunking", chunkDesc: "Enter Arabic or English text to inspect chunks and their metadata.",
    docText: "Document text", maxChunk: "Maximum chunk size", charsCount: "characters",
    runChunk: "Run chunking", chunking: "Chunking...", chunkResult: "Chunking result",
    chunkCount: "chunks", structureAware: "Structure-aware", retrievalLab: "Retrieval evaluation lab",
    retrievalDesc: "Run BM25 over your document set and queries using relevance judgments (qrels) you provide.",
    lexicalOnly: "Current engine: BM25 Okapi (lexical retrieval). Dense embeddings and hybrid retrieval are not implemented yet.",
    docsJson: "Documents (JSON)", queriesJson: "Queries and relevance judgments (JSON)",
    docsHint: "Each document needs a unique, stable id and text.",
    queriesHint: "Each query needs id, text, and relevant_ids (IDs of relevant documents).",
    topK: "Cutoff k", runEval: "Run retrieval evaluation", running: "Evaluating...",
    loadExample: "Load illustrative example", clearInputs: "Clear inputs",
    demoWarning: "This synthetic example only checks the interface. It is not a research benchmark and supports no scientific inference.",
    resultMetrics: "Retrieval metrics", recall: "Recall@k", mrr: "MRR", ndcg: "nDCG@k",
    queryResults: "Per-query results", rankedDocs: "Ranked documents", retrieved: "Retrieved documents",
    relevantHits: "Relevant hits", saveExperiment: "Save experiment summary", saved: "Summary saved locally",
    evalLimitations: "Evaluation limitations", localLog: "The log is stored in this browser only. It is not synced to the server or other accounts.",
    experimentName: "Experiment name", experimentNamePlaceholder: "e.g. Arabic BM25 — baseline 01",
    history: "Saved experiments", noExperiments: "No saved experiments yet. Run an evaluation, then save its summary.",
    date: "Date", retriever: "Retriever", documents: "Documents", queries: "Queries",
    exportLog: "Export log JSON", clearLog: "Clear local log", confirmClear: "Delete all experiment summaries from this browser?",
    loadError: "Could not parse JSON. Check syntax and identifiers.", emptyError: "Enter valid text before running.",
    invalidFile: "Please select a PDF file.", tooLarge: "The file exceeds the current 4 MB limit.",
    fileFailed: "Document analysis failed.", chunkFailed: "Chunking failed.", retrievalFailed: "Retrieval evaluation failed.",
    runNameRequired: "Enter an experiment name first.", noResultToSave: "Run an evaluation before saving an experiment.",
    footer: "Built for transparency and reproducibility · No performance claims without documented experiments",
    heuristic: "Heuristic signals, not ground truth.", binaryQrels: "Binary relevance judgments supplied by the user.",
    noCI: "No confidence intervals or statistical significance tests.", noBenchmark: "No curated benchmark corpus is bundled.",
    noDense: "Dense and hybrid retrieval are not available in this release.", stateless: "The retrieval server does not retain request content.",
    download: "Download", remove: "Delete", language: "Language", macro: "Macro average", meanReciprocalRank: "Mean reciprocal rank", normalizedDcg: "Normalized discounted cumulative gain"
  }
} as const;

const flagLabels: Record<string, { ar: string; en: string }> = {
  low_text_volume_possible_scan_or_sparse_page: { ar: "نص قليل — قد تكون الصفحة مصوّرة أو شبه فارغة", en: "Low text volume — possibly scanned or sparse" },
  low_arabic_letter_ratio: { ar: "نسبة الحروف العربية منخفضة", en: "Low Arabic letter ratio" },
  replacement_or_control_characters: { ar: "محارف استبدال أو تحكم", en: "Replacement or control characters" },
  unicode_replacement_character: { ar: "محرف Unicode بديل (U+FFFD)", en: "Unicode replacement character (U+FFFD)" },
  disallowed_control_characters: { ar: "محارف تحكم غير مسموح بها", en: "Disallowed control characters" },
  bidi_format_controls_review: { ar: "علامات اتجاه النص — مراجعة السياق", en: "Bidi formatting controls — review context" },
  possible_mojibake_fragments: { ar: "اشتباه تشوّه ترميز", en: "Possible mojibake fragments" },
  encoding_recovery_candidate_available: { ar: "يتوفر مرشح لاستعادة الترميز", en: "Encoding recovery candidate available" },
  arabic_integrity_heuristic_alert: { ar: "تنبيه سلامة النص العربي", en: "Arabic integrity heuristic alert" },
  arabic_presentation_forms: { ar: "أشكال عرض Unicode عربية", en: "Arabic Unicode presentation forms" },
  possible_disconnected_arabic_letters: { ar: "اشتباه تفكيك الحروف", en: "Possible disconnected Arabic letters" },
  unusually_long_arabic_tokens: { ar: "كلمات عربية طويلة بصورة غير معتادة", en: "Unusually long Arabic tokens" },
  diacritics_at_line_start: { ar: "تشكيل في بداية السطر", en: "Diacritics at line start" },
  high_duplicate_line_ratio: { ar: "تكرار مرتفع للأسطر", en: "High duplicate-line ratio" },
  possible_lam_alef_order_issue: { ar: "اشتباه ترتيب لام-ألف", en: "Possible lam-alef order issue" }
};

const demoDocuments = [
  { id: "doc-01", text: "تتناول هذه الورقة استخراج النصوص العربية من ملفات PDF وتأثير أخطاء الترميز على أنظمة الاسترجاع." },
  { id: "doc-02", text: "يعتمد BM25 على تكرار المصطلح وطول المستند وتواتر المصطلح في مجموعة الوثائق." },
  { id: "doc-03", text: "تساعد أحكام الصلة qrels في تقييم جودة استرجاع المستندات باستخدام Recall و MRR و nDCG." },
  { id: "doc-04", text: "التقطيع البنيوي يحافظ على العناوين والفقرات والقوائم والجداول في المستندات." }
];
const demoQueries = [
  { id: "q-01", text: "أخطاء استخراج النص العربي من PDF", relevant_ids: ["doc-01"] },
  { id: "q-02", text: "حساب مقاييس تقييم الاسترجاع و qrels", relevant_ids: ["doc-03", "doc-02"] },
  { id: "q-03", text: "خوارزمية BM25 وطول المستند", relevant_ids: ["doc-02"] }
];

function translateApiText(value: string, locale: Locale) {\n  const translations: Record<string, { ar: string; en: string }> = {\n    "المؤشرات استدلالية وليست تسميات حقيقة أرضية مؤكدة.": { ar: "المؤشرات استدلالية وليست تسميات حقيقة أرضية مؤكدة.", en: "All diagnostic signals are heuristic candidates, not confirmed ground-truth labels." },\n    "لا ينفذ هذا المسار OCR للصفحات المصورة.": { ar: "لا ينفذ هذا المسار OCR للصفحات المصورة.", en: "This workflow does not run OCR on scanned pages." },\n    "لا يصلح النص تلقائياً ولا يحسم حقوق إعادة الاستخدام.": { ar: "لا يصلح النص تلقائياً ولا يحسم حقوق إعادة الاستخدام.", en: "Text is not automatically repaired, and reuse rights are not adjudicated." },\n    "التحليل مؤقت ولا يحفظ الملف أو محتواه في قاعدة بيانات.": { ar: "التحليل مؤقت ولا يحفظ الملف أو محتواه في قاعدة بيانات.", en: "Processing is temporary; the file and its content are not stored in a database." },\n    "نسبة العربية = الحروف العربية الأساسية وأشكال العرض ÷ جميع المحارف الأبجدية.": { ar: "نسبة العربية = الحروف العربية الأساسية وأشكال العرض ÷ جميع المحارف الأبجدية.", en: "Arabic ratio = base Arabic letters and presentation forms divided by all alphabetic characters." },\n    "نسبة أشكال العرض = حروف Presentation Forms ÷ جميع الحروف العربية؛ النسب محصورة بين 0 و100%.": { ar: "نسبة أشكال العرض = حروف Presentation Forms ÷ جميع الحروف العربية؛ النسب محصورة بين 0 و100%.", en: "Presentation-form ratio = presentation-form letters divided by all Arabic letters; ratios are bounded from 0 to 100%." },\n    "محارف الاستبدال ومحارف التحكم وعلامات اتجاه النص تُعرض كفئات منفصلة؛ وقد تكون بعض علامات الاتجاه مشروعة في سياق RTL.": { ar: "محارف الاستبدال ومحارف التحكم وعلامات اتجاه النص تُعرض كفئات منفصلة؛ وقد تكون بعض علامات الاتجاه مشروعة في سياق RTL.", en: "Replacement characters, control characters, and bidi marks are reported separately; some bidi marks may be legitimate in RTL context." },\n    "المخرجات ناتجة عن محرك التقطيع الحالي؛ راجع حدود المقاطع قبل استخدامها بحثياً.": { ar: "المخرجات ناتجة عن محرك التقطيع الحالي؛ راجع حدود المقاطع قبل استخدامها بحثياً.", en: "Output comes from the current chunking engine; review chunk boundaries before research use." },\n    "Lexical BM25 only; dense and hybrid retrieval are not implemented in this release.": { ar: "BM25 المعجمي فقط؛ الاسترجاع الكثيف والهجين غير منفذين في هذا الإصدار.", en: "Lexical BM25 only; dense and hybrid retrieval are not implemented in this release." },\n    "Binary qrels supplied by the user; relevance judgments are not independently verified.": { ar: "أحكام صلة ثنائية يقدمها المستخدم، ولم تُتحقق المنصة منها بشكل مستقل.", en: "Binary qrels supplied by the user; relevance judgments are not independently verified." },\n    "Macro-averaged metrics over the submitted queries; no confidence intervals or significance tests.": { ar: "المقاييس متوسطات كلية عبر الاستعلامات المقدمة؛ لا توجد فواصل ثقة أو اختبارات دلالة.", en: "Macro-averaged metrics over submitted queries; no confidence intervals or significance tests." },\n    "No benchmark corpus is bundled and no scientific performance claim is implied.": { ar: "لا تتضمن المنصة مجموعة benchmark معتمدة ولا تدعي أداءً علمياً.", en: "No benchmark corpus is bundled and no scientific performance claim is implied." },\n    "This endpoint is stateless; request content is not retained.": { ar: "واجهة API عديمة الحالة ولا تحتفظ بمحتوى الطلب.", en: "This endpoint is stateless; request content is not retained." }\n  };\n  return translations[value]?.[locale] || value;\n}\n\nfunction formatRatio(value: number) {
  if (!Number.isFinite(value) || value < 0 || value > 1) return "—";
  return (value * 100).toFixed(1) + "%";
}
function pretty(value: number, locale: Locale) {
  return value.toLocaleString(locale === "ar" ? "ar" : "en");
}

export default function Home() {
  const fileInput = useRef<HTMLInputElement>(null);
  const [locale, setLocale] = useState<Locale>("ar");
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">("checking");
  const [activeTab, setActiveTab] = useState<Tab>("pdf");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [pdfResult, setPdfResult] = useState<PdfResult | null>(null);
  const [chunkResult, setChunkResult] = useState<ChunkResult | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [chunkText, setChunkText] = useState("## المقدمة\n\nيهدف هذا البحث إلى دراسة أثر عيوب استخراج النصوص العربية من ملفات PDF على أنظمة الاسترجاع المعزز بالتوليد.\n\n## المنهجية\n\nنقارن بين أساليب التقطيع البنيوي والتقطيع الثابت، مع توثيق مصدر كل مقطع وحدوده.");
  const [maxChars, setMaxChars] = useState(900);
  const [documentsJson, setDocumentsJson] = useState("");
  const [queriesJson, setQueriesJson] = useState("");
  const [topK, setTopK] = useState(5);
  const [demoMode, setDemoMode] = useState(false);
  const [retrievalResult, setRetrievalResult] = useState<RetrievalResult | null>(null);
  const [experimentName, setExperimentName] = useState("");
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [savedMessage, setSavedMessage] = useState(false);

  const t = (key: keyof typeof copy.ar) => copy[locale][key];
  const warningCount = pdfResult?.pages.filter((page) => page.status === "warn").length ?? 0;

  useEffect(() => {
    fetch("/api/analyze").then((response) => setApiStatus(response.ok ? "online" : "offline")).catch(() => setApiStatus("offline"));
    try {
      const saved = window.localStorage.getItem("fpai-experiment-log-v1");
      if (saved) {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed)) setExperiments(parsed);
      }
    } catch { /* ignore malformed browser-local history */ }
  }, []);

  useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "ar" ? "rtl" : "ltr";
  }, [locale]);

  async function analyzePdf(file: File | null) {
    if (!file) return;
    setError(""); setPdfResult(null);
    if (!file.name.toLowerCase().endsWith(".pdf")) { setError(t("invalidFile")); return; }
    if (file.size > 4 * 1024 * 1024) { setError(t("tooLarge")); return; }
    setSelectedFile(file); setBusy(true);
    const form = new FormData(); form.append("file", file);
    try {
      const response = await fetch("/api/analyze", { method: "POST", body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || t("fileFailed"));
      setPdfResult(payload as PdfResult);
    } catch (reason) { setError(reason instanceof Error ? reason.message : t("fileFailed")); }
    finally { setBusy(false); }
  }

  async function runChunking() {
    setError(""); setChunkResult(null); setBusy(true);
    try {
      const response = await fetch("/api/analyze", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: "chunk", text: chunkText, max_chars: maxChars, overlap_units: 1 })
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || t("chunkFailed"));
      setChunkResult(payload as ChunkResult);
    } catch (reason) { setError(reason instanceof Error ? reason.message : t("chunkFailed")); }
    finally { setBusy(false); }
  }

  async function runRetrieval() {
    setError(""); setRetrievalResult(null); setSavedMessage(false);
    let documents: unknown, queries: unknown;
    try { documents = JSON.parse(documentsJson); queries = JSON.parse(queriesJson); }
    catch { setError(t("loadError")); return; }
    setBusy(true);
    try {
      const response = await fetch("/api/retrieval", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ documents, queries, k: topK })
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || t("retrievalFailed"));
      setRetrievalResult(payload as RetrievalResult);
      setActiveTab("retrieval");
    } catch (reason) { setError(reason instanceof Error ? reason.message : t("retrievalFailed")); }
    finally { setBusy(false); }
  }

  function loadExample() {
    setDocumentsJson(JSON.stringify(demoDocuments, null, 2));
    setQueriesJson(JSON.stringify(demoQueries, null, 2));
    setDemoMode(true); setRetrievalResult(null); setError("");
  }
  function clearRetrievalInputs() {
    setDocumentsJson(""); setQueriesJson(""); setDemoMode(false); setRetrievalResult(null); setError("");
  }
  function saveExperiment() {
    if (!retrievalResult) { setError(t("noResultToSave")); return; }
    if (!experimentName.trim()) { setError(t("runNameRequired")); return; }
    const entry: Experiment = {
      id: String(Date.now()) + "-" + Math.random().toString(36).slice(2, 8),
      name: experimentName.trim(), created_at: new Date().toISOString(),
      retriever: retrievalResult.retriever, metrics: retrievalResult.metrics,
      source: demoMode ? "synthetic-demo" : "user-supplied-corpus"
    };
    const next = [entry, ...experiments].slice(0, 100);
    setExperiments(next);
    try { window.localStorage.setItem("fpai-experiment-log-v1", JSON.stringify(next)); setSavedMessage(true); setExperimentName(""); }
    catch { setError(locale === "ar" ? "تعذر الحفظ في مساحة المتصفح. قد تكون السعة ممتلئة." : "Could not save to browser storage. It may be full."); }
  }
  function deleteExperiment(id: string) {
    const next = experiments.filter((item) => item.id !== id);
    setExperiments(next); window.localStorage.setItem("fpai-experiment-log-v1", JSON.stringify(next));
  }
  function clearExperiments() {
    if (!window.confirm(t("confirmClear"))) return;
    setExperiments([]); window.localStorage.removeItem("fpai-experiment-log-v1");
  }
  function exportExperiments() {
    const blob = new Blob([JSON.stringify({ schema: "fpai-experiment-log-v1", exported_at: new Date().toISOString(), experiments }, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob); const anchor = document.createElement("a");
    anchor.href = url; anchor.download = "fpai-experiment-log.json"; anchor.click(); URL.revokeObjectURL(url);
  }

  const labels = locale === "ar"
    ? ["نص قليل — احتمال صفحة ممسوحة", "نسبة العربية منخفضة", "أشكال عرض Unicode عربية"]
    : ["Low text volume — possibly scanned", "Low Arabic ratio", "Arabic Unicode presentation forms"];

  return (
    <main className="app-shell" dir={locale === "ar" ? "rtl" : "ltr"} lang={locale}>
      <aside className="sidebar">
        <a className="brand" href="#" aria-label="First Principles AI home">
          <span className="brand-mark">FP</span><span><strong>FIRST PRINCIPLES</strong><small>AI RESEARCH LAB</small></span>
        </a>
        <div className="workspace-label">{t("workspace")}</div>
        <nav className="side-nav" aria-label={locale === "ar" ? "التنقل الرئيسي" : "Main navigation"}>
          <button className={"nav-item " + (activeTab === "pdf" ? "active" : "")} type="button" onClick={() => setActiveTab("pdf")}><span>▦</span>{t("dashboard")}</button>
          <button className={"nav-item " + (activeTab === "pdf" ? "selected" : "")} type="button" onClick={() => setActiveTab("pdf")}><span>▤</span>{t("pdf")}</button>
          <button className={"nav-item " + (activeTab === "chunk" ? "selected" : "")} type="button" onClick={() => setActiveTab("chunk")}><span>⌘</span>{t("chunk")}</button>
          <button className={"nav-item " + (activeTab === "retrieval" ? "selected" : "")} type="button" onClick={() => setActiveTab("retrieval")}><span>⌕</span>{t("retrieval")}</button>
          <button className={"nav-item " + (activeTab === "experiments" ? "selected" : "")} type="button" onClick={() => setActiveTab("experiments")}><span>◫</span>{t("experiments")}</button>
        </nav>
        <div className="sidebar-bottom">
          <div className="integrity-card"><span className="integrity-icon">✓</span><div><strong>{t("integrity")}</strong><p>{t("integrityText")}</p></div></div>
          <a className="repo-link" href="https://github.com/alqayadhia123/First-Principles-AI" target="_blank" rel="noreferrer">{t("repo")}</a>
          <span className="version">{t("version")}</span>
        </div>
      </aside>

      <section className="main-area">
        <header className="topbar">
          <div className="breadcrumb">{t("lab")} <span>/</span> <b>{activeTab === "pdf" ? t("pdfTitle") : activeTab === "chunk" ? t("chunkTitle") : activeTab === "retrieval" ? t("retrievalTitle") : t("experimentsTitle")}</b></div>
          <div className="topbar-meta">
            <button className="language-toggle" type="button" onClick={() => setLocale(locale === "ar" ? "en" : "ar")} aria-label={t("language")}>{locale === "ar" ? "EN" : "عربي"}</button>
            <span className={"status-pill " + apiStatus}><i />{apiStatus === "checking" ? t("engineChecking") : apiStatus === "online" ? t("engineOnline") : t("engineOffline")}</span>
            <span className="avatar">FP</span>
          </div>
        </header>

        <div className="content">
          <section className="welcome-row">
            <div><div className="eyebrow"><span className="eyebrow-line" /> RESEARCH WORKSPACE / 01</div><h1>{t("heading")}</h1><p className="subtitle">{t("intro")}</p></div>
            <div className="research-stamp"><span>RESEARCH</span><strong>02</strong><small>FIRST PRINCIPLES</small></div>
          </section>
          <div className="notice-bar"><span>ⓘ</span><p><strong>{t("research")}</strong> {t("notice")}</p></div>

          <div className="tabs" role="tablist" aria-label={t("workspace")}>
            <button role="tab" aria-selected={activeTab === "pdf"} className={activeTab === "pdf" ? "tab active" : "tab"} onClick={() => { setActiveTab("pdf"); setError(""); }} type="button"><span>01</span>{t("tabPdf")}</button>
            <button role="tab" aria-selected={activeTab === "chunk"} className={activeTab === "chunk" ? "tab active" : "tab"} onClick={() => { setActiveTab("chunk"); setError(""); }} type="button"><span>02</span>{t("tabChunk")}</button>
            <button role="tab" aria-selected={activeTab === "retrieval"} className={activeTab === "retrieval" ? "tab active" : "tab"} onClick={() => { setActiveTab("retrieval"); setError(""); }} type="button"><span>03</span>{t("tabRetrieval")}</button>
            <button role="tab" aria-selected={activeTab === "experiments"} className={activeTab === "experiments" ? "tab active" : "tab"} onClick={() => { setActiveTab("experiments"); setError(""); }} type="button"><span>04</span>{t("tabExperiments")}</button>
          </div>
          {error && <div className="error-banner" role="alert">⚠ {error}</div>}

          {activeTab === "pdf" && (
            <>
              <div className="tool-grid">
                <section className="panel upload-panel">
                  <div className="panel-heading"><div><span className="section-index">01 / INPUT</span><h2>{t("uploadTitle")}</h2><p>{t("uploadDesc")}</p></div><span className="panel-icon">↑</span></div>
                  <button className="dropzone" type="button" onClick={() => fileInput.current?.click()} disabled={busy}>
                    <span className="upload-icon">⇧</span><strong>{selectedFile ? selectedFile.name : t("choosePrompt")}</strong>
                    <span>{selectedFile ? t("chooseFile") : t("choosePrompt")}</span><small>{t("maxPdf")}</small>
                  </button>
                  <input ref={fileInput} type="file" accept="application/pdf,.pdf" className="visually-hidden" onChange={(event) => analyzePdf(event.target.files?.[0] ?? null)} />
                  <button className="primary-button" type="button" disabled={!selectedFile || busy} onClick={() => analyzePdf(selectedFile)}>{busy ? <><span className="spinner" />{t("analyzing")}</> : t("analyze")} <span>←</span></button>
                  <div className="privacy-note"><span>⌑</span>{t("privacy")}</div>
                </section>
                <section className="panel methodology-panel">
                  <div className="panel-heading"><div><span className="section-index">02 / DIAGNOSTICS</span><h2>{t("diagnostics")}</h2><p>{t("diagnosticsDesc")}</p></div></div>
                  <div className="diagnostic-list">
                    <div><span className="diag-symbol">ع</span><div><strong>{t("diag1")}</strong><small>{t("diag1d")}</small></div><b>01</b></div>
                    <div><span className="diag-symbol">٪</span><div><strong>{t("diag2")}</strong><small>{t("diag2d")}</small></div><b>02</b></div>
                    <div><span className="diag-symbol">↔</span><div><strong>{t("diag3")}</strong><small>{t("diag3d")}</small></div><b>03</b></div>
                    <div><span className="diag-symbol">▤</span><div><strong>{t("diag4")}</strong><small>{t("diag4d")}</small></div><b>04</b></div>
                  </div>
                </section>
              </div>
              {pdfResult && (
                <section className="results-section">
                  <div className="results-title"><div><span className="section-index">03 / ANALYSIS REPORT</span><h2>{t("report")}</h2><p>{pdfResult.filename} · SHA-256: {pdfResult.sha256.slice(0, 18)}…</p></div><span className={warningCount ? "result-state warn" : "result-state ok"}>{warningCount ? warningCount + " " + t("warned") : t("noFlags")}</span></div>
                  <div className="metric-grid">
                    <div className="metric-card"><small>{t("pages")}</small><strong>{pdfResult.page_count}</strong><span>{t("extractedPages")}</span></div>
                    <div className="metric-card"><small>{t("chars")}</small><strong>{pretty(pdfResult.total_chars, locale)}</strong><span>{t("textLayer")}</span></div>
                    <div className="metric-card"><small>{t("warned")}</small><strong>{warningCount}</strong><span>{t("humanReview")}</span></div>
                    <div className="metric-card"><small>{t("signals")}</small><strong>{pdfResult.warning_types_count}</strong><span>{t("signalTypes")}</span></div>
                  </div>
                  <div className="panel page-table-panel"><div className="table-heading"><h3>{t("pageDetails")}</h3><span>Page-level diagnostics</span></div><div className="table-scroll"><table><thead><tr><th>{t("page")}</th><th>{t("chars")}</th><th>{t("arabicRatio")}</th><th>{t("forms")}</th><th>{t("replacement")}</th><th>{t("controls")}</th><th>{t("bidi")}</th><th>{t("encoding")}</th><th>{t("status")}</th></tr></thead><tbody>{pdfResult.pages.map((page) => <tr key={page.page}><td>{t("page")} {page.page}</td><td>{pretty(page.chars, locale)}</td><td>{formatRatio(page.arabic_letter_ratio)}</td><td>{formatRatio(page.presentation_ratio)}</td><td>{page.replacement_chars}</td><td>{page.control_chars}</td><td>{page.bidi_control_chars}</td><td>{page.mojibake_signals}</td><td><span className={page.status === "warn" ? "table-status warn" : "table-status ok"}>{page.status === "warn" ? t("review") : t("prelimOk")}</span></td></tr>)}</tbody></table></div></div>
                  <div className="results-bottom">
                    <div className="panel"><div className="table-heading"><h3>{t("found")}</h3><span>{pdfResult.warnings.length} {t("types")}</span></div>{pdfResult.warnings.length ? <ul className="warning-list">{pdfResult.warnings.map((flag) => <li key={flag}><span>!</span>{flagLabels[flag]?.[locale] || flag}<small> · {pdfResult.warning_counts[flag] ?? 0}</small></li>)}</ul> : <p className="empty-state">{t("noFlags")}</p>}</div>
                    <div className="panel"><div className="table-heading"><h3>{t("limitations")}</h3><span>{t("readCarefully")}</span></div><ul className="limitations">{pdfResult.limitations.map((item) => <li key={item}>{translateApiText(item, locale)}</li>)}</ul></div>
                  </div>
                  <div className="panel preview-panel"><div className="table-heading"><h3>{t("preview")}</h3><span>{t("firstChars")}</span></div><pre dir="auto">{pdfResult.text_preview || t("noText")}</pre></div>
                </section>
              )}
            </>
          )}

          {activeTab === "chunk" && (
            <section className="panel chunk-panel">
              <div className="panel-heading"><div><span className="section-index">01 / CHUNKING LAB</span><h2>{t("chunkLab")}</h2><p>{t("chunkDesc")}</p></div><span className="panel-icon">⌘</span></div>
              <label className="field-label" htmlFor="chunk-input">{t("docText")}</label>
              <textarea id="chunk-input" className="chunk-input" value={chunkText} onChange={(event) => setChunkText(event.target.value)} maxLength={100000} />
              <div className="chunk-controls">
                <label>{t("maxChunk")} <select value={maxChars} onChange={(event) => setMaxChars(Number(event.target.value))}><option value={500}>500</option><option value={900}>900</option><option value={1200}>1200</option><option value={1600}>1600</option></select></label>
                <span>{pretty(chunkText.length, locale)} / 100,000 {t("charsCount")}</span>
                <button className="primary-button compact" type="button" disabled={busy || !chunkText.trim()} onClick={runChunking}>{busy ? t("chunking") : t("runChunk")} <span>←</span></button>
              </div>
              {chunkResult && <div className="chunk-output"><div className="result-heading"><strong>{t("chunkResult")}</strong><span>{chunkResult.chunk_count} {t("chunkCount")} · {chunkResult.method === "structure-aware" ? t("structureAware") : chunkResult.method}</span></div>{chunkResult.chunks.map((chunk) => <article className="chunk-card" key={chunk.index}><div className="chunk-card-top"><b>CHUNK {String(chunk.index + 1).padStart(2, "0")}</b><span>{chunk.kind} · {chunk.start_char}–{chunk.end_char}</span></div>{chunk.section_path.length > 0 && <small className="section-path">{chunk.section_path.join(" / ")}</small>}<p>{chunk.text}</p></article>)}<p className="method-note">{translateApiText(chunkResult.notice, locale)}</p></div>}
            </section>
          )}

          {activeTab === "retrieval" && (
            <section className="panel retrieval-panel">
              <div className="panel-heading"><div><span className="section-index">03 / RETRIEVAL EVALUATION</span><h2>{t("retrievalLab")}</h2><p>{t("retrievalDesc")}</p></div><span className="panel-icon">⌕</span></div>
              <div className="method-note retrieval-note">{t("lexicalOnly")}</div>
              <div className="retrieval-actions"><button type="button" className="secondary-button" onClick={loadExample}>{t("loadExample")}</button><button type="button" className="secondary-button" onClick={clearRetrievalInputs}>{t("clearInputs")}</button></div>
              {demoMode && <div className="demo-warning">ⓘ {t("demoWarning")}</div>}
              <div className="retrieval-input-grid">
                <div><label className="field-label" htmlFor="documents-json">{t("docsJson")}</label><textarea id="documents-json" className="json-input" spellCheck={false} dir="ltr" value={documentsJson} onChange={(event) => { setDocumentsJson(event.target.value); setDemoMode(false); }} placeholder={'[\n  {"id":"doc-1","text":"Arabic document text"}\n]'} /><small>{t("docsHint")}</small></div>
                <div><label className="field-label" htmlFor="queries-json">{t("queriesJson")}</label><textarea id="queries-json" className="json-input" spellCheck={false} dir="ltr" value={queriesJson} onChange={(event) => { setQueriesJson(event.target.value); setDemoMode(false); }} placeholder={'[\n  {"id":"q-1","text":"search query","relevant_ids":["doc-1"]}\n]'} /><small>{t("queriesHint")}</small></div>
              </div>
              <div className="retrieval-controls"><label>{t("topK")} <select value={topK} onChange={(event) => setTopK(Number(event.target.value))}><option value={1}>1</option><option value={3}>3</option><option value={5}>5</option><option value={10}>10</option><option value={20}>20</option></select></label><button className="primary-button compact" type="button" disabled={busy || !documentsJson.trim() || !queriesJson.trim()} onClick={runRetrieval}>{busy ? t("running") : t("runEval")} <span>←</span></button></div>
              {retrievalResult && <div className="retrieval-output">
                <div className="result-heading"><strong>{t("resultMetrics")} · {retrievalResult.retriever}</strong><span>{retrievalResult.metrics.document_count} {t("documents")} · {retrievalResult.metrics.query_count} {t("queries")}</span></div>
                {demoMode && <div className="demo-warning">{t("demoWarning")}</div>}
                <div className="metric-grid retrieval-metrics">
                  <div className="metric-card"><small>{t("recall")}</small><strong>{(retrievalResult.metrics.recall_at_k * 100).toFixed(1)}%</strong><span>{t("macro")}</span></div>
                  <div className="metric-card"><small>{t("mrr")}</small><strong>{retrievalResult.metrics.mrr.toFixed(3)}</strong><span>{t("meanReciprocalRank")}</span></div>
                  <div className="metric-card"><small>{t("ndcg")}</small><strong>{retrievalResult.metrics.ndcg_at_k.toFixed(3)}</strong><span>{t("normalizedDcg")}</span></div>
                  <div className="metric-card"><small>k</small><strong>{retrievalResult.metrics.k}</strong><span>Evaluation cutoff</span></div>
                </div>
                <div className="panel query-results"><div className="table-heading"><h3>{t("queryResults")}</h3><span>{t("rankedDocs")}</span></div>
                  {retrievalResult.queries.map((query) => <article className="query-card" key={query.query_id}>
                    <div className="query-head"><strong>{query.query_id}: {query.query}</strong><span>Recall {query.recall_at_k.toFixed(2)} · RR {query.reciprocal_rank.toFixed(2)} · nDCG {query.ndcg_at_k.toFixed(2)}</span></div>
                    <div className="query-subline">{t("relevantHits")}: {query.hits.length} / {query.relevant_count} · {t("retrieved")}: {query.retrieved_ids.join(", ") || "—"}</div>
                    <ol className="ranked-list">{query.ranked.map((doc, index) => <li key={doc.id}><b>#{index + 1} · {doc.id}</b><span>{doc.score.toFixed(5)}</span><p>{doc.snippet}</p></li>)}</ol>
                  </article>)}
                </div>
                <div className="panel evaluation-limitations"><div className="table-heading"><h3>{t("evalLimitations")}</h3><span>RESEARCH INTEGRITY</span></div><ul className="limitations">{retrievalResult.limitations.map((item) => <li key={item}>{translateApiText(item, locale)}</li>)}</ul></div>
                <div className="save-experiment-row"><input value={experimentName} onChange={(event) => setExperimentName(event.target.value)} placeholder={t("experimentNamePlaceholder")} aria-label={t("experimentName")} /><button className="primary-button compact" type="button" onClick={saveExperiment}>{t("saveExperiment")}</button></div>
                {savedMessage && <p className="saved-message">✓ {t("saved")}</p>}
                <p className="local-note">{t("localLog")}</p>
              </div>}
            </section>
          )}

          {activeTab === "experiments" && (
            <section className="panel experiments-panel">
              <div className="panel-heading"><div><span className="section-index">04 / EXPERIMENT REGISTRY</span><h2>{t("history")}</h2><p>{t("localLog")}</p></div><span className="panel-icon">◫</span></div>
              <div className="retrieval-actions"><button className="secondary-button" type="button" onClick={exportExperiments} disabled={!experiments.length}>{t("exportLog")}</button><button className="secondary-button danger-button" type="button" onClick={clearExperiments} disabled={!experiments.length}>{t("clearLog")}</button></div>
              {!experiments.length ? <p className="empty-state">{t("noExperiments")}</p> : <div className="experiment-list">{experiments.map((item) => <article className="experiment-card" key={item.id}>
                <div className="experiment-card-head"><div><strong>{item.name}</strong><small>{new Date(item.created_at).toLocaleString(locale === "ar" ? "ar" : "en")}</small></div><button className="text-button" type="button" onClick={() => deleteExperiment(item.id)}>{t("remove")}</button></div>
                <div className="experiment-meta"><span>{t("retriever")}: {item.retriever}</span><span>{t("documents")}: {item.metrics.document_count}</span><span>{t("queries")}: {item.metrics.query_count}</span><span>{item.source === "synthetic-demo" ? "Synthetic demo" : "User corpus"}</span></div>
                <div className="experiment-metrics"><b>Recall@{item.metrics.k}: {(item.metrics.recall_at_k * 100).toFixed(1)}%</b><b>MRR: {item.metrics.mrr.toFixed(3)}</b><b>nDCG@{item.metrics.k}: {item.metrics.ndcg_at_k.toFixed(3)}</b></div>
              </article>)}</div>}
              <p className="local-note">{t("localLog")}</p>
            </section>
          )}

          <footer className="footer"><span>FIRST PRINCIPLES AI · RESEARCH WORKSPACE</span><span>{t("footer")}</span></footer>
        </div>
      </section>
    </main>
  );
}
