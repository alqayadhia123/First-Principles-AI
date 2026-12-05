"use client";

import { useEffect, useRef, useState } from "react";

type PageReport = {
  page: number;
  chars: number;
  arabic_letter_ratio: number;
  arabic_letters: number;
  arabic_base_letters: number;
  arabic_presentation_letters: number;
  presentation_chars: number;
  presentation_ratio: number;
  replacement_chars: number;
  control_chars: number;
  bidi_control_chars: number;
  replacement_control_chars: number;
  mojibake_signals: number;
  spaced_letter_runs: number;
  glued_long_tokens: number;
  duplicate_line_ratio: number;
  integrity_verdict: string;
  status: "ok" | "warn";
  flags: string[];
};

type PdfResult = {
  mode: "pdf";
  filename: string;
  sha256: string;
  page_count: number;
  total_chars: number;
  pages: PageReport[];
  warnings: string[];
  warning_counts: Record<string, number>;
  warning_types_count: number;
  text_preview: string;
  limitations: string[];
};

type Chunk = {
  index: number;
  text: string;
  kind: string;
  section_path: string[];
  start_char: number;
  end_char: number;
};

type ChunkResult = {
  mode: "chunk";
  chunk_count: number;
  chunks: Chunk[];
  method: string;
  notice: string;
};

const flagLabels: Record<string, string> = {
  low_text_volume_possible_scan_or_sparse_page: "نص قليل — قد تكون الصفحة مصوّرة أو شبه فارغة",
  low_arabic_letter_ratio: "نسبة الحروف العربية منخفضة",
  replacement_or_control_characters: "محارف استبدال أو تحكم",
  unicode_replacement_character: "محرف Unicode بديل (U+FFFD)",
  disallowed_control_characters: "محارف تحكم غير مسموح بها",
  bidi_format_controls_review: "علامات اتجاه النص — مراجعة السياق",
  possible_mojibake_fragments: "اشتباه تشوّه ترميز",
  encoding_recovery_candidate_available: "يتوفر مرشح لاستعادة الترميز",
  arabic_integrity_heuristic_alert: "تنبيه سلامة النص العربي",
  arabic_presentation_forms: "أشكال عرض Unicode عربية",
  possible_disconnected_arabic_letters: "اشتباه تفكيك الحروف",
  unusually_long_arabic_tokens: "كلمات عربية طويلة بصورة غير معتادة",
  diacritics_at_line_start: "تشكيل في بداية السطر",
  high_duplicate_line_ratio: "تكرار مرتفع للأسطر",
  possible_lam_alef_order_issue: "اشتباه ترتيب لام-ألف",
};

function formatRatio(value: number) {
  if (!Number.isFinite(value) || value < 0 || value > 1) return "—";
  return `${(value * 100).toFixed(1)}%`;
}

export default function Home() {
  const fileInput = useRef<HTMLInputElement>(null);
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">("checking");
  const [activeTab, setActiveTab] = useState<"pdf" | "chunk">("pdf");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [pdfResult, setPdfResult] = useState<PdfResult | null>(null);
  const [chunkResult, setChunkResult] = useState<ChunkResult | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [chunkText, setChunkText] = useState("## المقدمة\n\nيهدف هذا البحث إلى دراسة أثر عيوب استخراج النصوص العربية من ملفات PDF على أنظمة الاسترجاع المعزز بالتوليد.\n\n## المنهجية\n\nنقارن بين أساليب التقطيع البنيوي والتقطيع الثابت، مع توثيق مصدر كل مقطع وحدوده.");
  const [maxChars, setMaxChars] = useState(900);

  useEffect(() => {
    fetch("/api/analyze")
      .then((response) => setApiStatus(response.ok ? "online" : "offline"))
      .catch(() => setApiStatus("offline"));
  }, []);

  async function analyzePdf(file: File | null) {
    if (!file) return;
    setError("");
    setPdfResult(null);
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("يرجى اختيار ملف PDF فقط.");
      return;
    }
    if (file.size > 4 * 1024 * 1024) {
      setError("حجم الملف يتجاوز الحد الحالي (4 ميغابايت).");
      return;
    }
    setSelectedFile(file);
    setBusy(true);
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await fetch("/api/analyze", { method: "POST", body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "فشل تحليل الملف.");
      setPdfResult(payload as PdfResult);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "حدث خطأ غير متوقع.");
    } finally {
      setBusy(false);
    }
  }

  async function runChunking() {
    setError("");
    setChunkResult(null);
    setBusy(true);
    try {
      const response = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: "chunk", text: chunkText, max_chars: maxChars, overlap_units: 1 }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "تعذر تقطيع النص.");
      setChunkResult(payload as ChunkResult);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "حدث خطأ غير متوقع.");
    } finally {
      setBusy(false);
    }
  }

  const warningCount = pdfResult?.pages.filter((page) => page.status === "warn").length ?? 0;

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#" aria-label="First Principles AI home">
          <span className="brand-mark">FP</span>
          <span><strong>FIRST PRINCIPLES</strong><small>AI RESEARCH LAB</small></span>
        </a>
        <div className="workspace-label">مساحة العمل</div>
        <nav className="side-nav" aria-label="التنقل الرئيسي">
          <button className="nav-item active" type="button"><span>▦</span> لوحة المختبر</button>
          <button className={`nav-item ${activeTab === "pdf" ? "selected" : ""}`} type="button" onClick={() => setActiveTab("pdf")}><span>▤</span> فحص ملفات PDF</button>
          <button className={`nav-item ${activeTab === "chunk" ? "selected" : ""}`} type="button" onClick={() => setActiveTab("chunk")}><span>⌘</span> مختبر التقطيع</button>
          <div className="nav-item muted" aria-disabled="true"><span>⌕</span> تقييم الاسترجاع <em>لاحقاً</em></div>
          <div className="nav-item muted" aria-disabled="true"><span>◫</span> سجل التجارب <em>لاحقاً</em></div>
        </nav>
        <div className="sidebar-bottom">
          <div className="integrity-card">
            <span className="integrity-icon">✓</span>
            <div><strong>نزاهة بحثية أولاً</strong><p>المؤشرات لا تعادل الحقيقة المرجعية.</p></div>
          </div>
          <a className="repo-link" href="https://github.com/alqayadhia123/First-Principles-AI" target="_blank" rel="noreferrer">مستودع المشروع ↗</a>
          <span className="version">VERSION 0.1.0 · RESEARCH PREVIEW</span>
        </div>
      </aside>

      <section className="main-area">
        <header className="topbar">
          <div className="breadcrumb">المختبر البحثي <span>/</span> <b>{activeTab === "pdf" ? "فحص جودة PDF" : "تقطيع المستندات"}</b></div>
          <div className="topbar-meta">
            <span className={`status-pill ${apiStatus}`}><i />{apiStatus === "checking" ? "جارٍ فحص المحرك" : apiStatus === "online" ? "محرك التحليل متصل" : "المحرك غير متاح"}</span>
            <span className="avatar">FP</span>
          </div>
        </header>

        <div className="content">
          <section className="welcome-row">
            <div>
              <div className="eyebrow"><span className="eyebrow-line" /> RESEARCH WORKSPACE / 01</div>
              <h1>مختبر تحليل المستندات</h1>
              <p className="subtitle">افحص سلامة النص العربي، اكتشف مؤشرات عيوب الاستخراج، واختبر التقطيع البنيوي بشفافية وقابلية للتكرار.</p>
            </div>
            <div className="research-stamp"><span>RESEARCH</span><strong>01</strong><small>FIRST PRINCIPLES</small></div>
          </section>

          <div className="notice-bar"><span>ⓘ</span><p><strong>تنبيه منهجي:</strong> جميع كواشف العيوب الحالية استدلالية. لا تُعامل التنبيهات كتصنيفات مؤكدة، ولا تعتمد نتائج بحثية قبل مراجعة بشرية وبيانات مرجعية موثقة.</p></div>

          <div className="tabs" role="tablist" aria-label="أدوات المختبر">
            <button role="tab" aria-selected={activeTab === "pdf"} className={activeTab === "pdf" ? "tab active" : "tab"} onClick={() => { setActiveTab("pdf"); setError(""); }} type="button"><span>01</span> فحص PDF</button>
            <button role="tab" aria-selected={activeTab === "chunk"} className={activeTab === "chunk" ? "tab active" : "tab"} onClick={() => { setActiveTab("chunk"); setError(""); }} type="button"><span>02</span> تقطيع النص</button>
          </div>

          {error && <div className="error-banner" role="alert">⚠ {error}</div>}

          {activeTab === "pdf" ? (
            <div className="tool-grid">
              <section className="panel upload-panel">
                <div className="panel-heading"><div><span className="section-index">01 / INPUT</span><h2>تحميل مستند PDF</h2><p>ارفع مستنداً يحتوي على نص عربي قابل للاستخراج.</p></div><span className="panel-icon">↑</span></div>
                <button className="dropzone" type="button" onClick={() => fileInput.current?.click()} disabled={busy}>
                  <span className="upload-icon">⇧</span>
                  <strong>{selectedFile ? selectedFile.name : "اسحب ملف PDF إلى هنا"}</strong>
                  <span>{selectedFile ? "انقر لاختيار ملف آخر" : "أو انقر لاستعراض الملفات من جهازك"}</span>
                  <small>PDF · حتى 4 MB · 30 صفحة كحد أقصى</small>
                </button>
                <input ref={fileInput} type="file" accept="application/pdf,.pdf" className="visually-hidden" onChange={(event) => analyzePdf(event.target.files?.[0] ?? null)} />
                <button className="primary-button" type="button" disabled={!selectedFile || busy} onClick={() => analyzePdf(selectedFile)}>{busy ? <><span className="spinner" /> جارٍ التحليل...</> : "بدء فحص المستند"} <span>←</span></button>
                <div className="privacy-note"><span>⌑</span> يعالج الملف مؤقتاً في الطلب ولا يُحفظ في قاعدة بيانات المنصة.</div>
              </section>

              <section className="panel methodology-panel">
                <div className="panel-heading"><div><span className="section-index">02 / DIAGNOSTICS</span><h2>ما الذي نفحصه؟</h2><p>مؤشرات على مستوى الصفحة من محرك PDF الحالي.</p></div></div>
                <div className="diagnostic-list">
                  <div><span className="diag-symbol">ع</span><div><strong>سلامة النص العربي</strong><small>سلامة الترميز ومؤشرات الانعكاس</small></div><b>01</b></div>
                  <div><span className="diag-symbol">٪</span><div><strong>كثافة الحروف العربية</strong><small>نسبة الحروف العربية إلى الأبجدية</small></div><b>02</b></div>
                  <div><span className="diag-symbol">↔</span><div><strong>تفكيك الكلمات والتلاصق</strong><small>مسافات داخل الكلمات ورموز طويلة</small></div><b>03</b></div>
                  <div><span className="diag-symbol">▤</span><div><strong>تكرار الأسطر وحجم النص</strong><small>إشارات الصفحات الفارغة أو المتكررة</small></div><b>04</b></div>
                </div>
              </section>
            </div>
          ) : (
            <section className="panel chunk-panel">
              <div className="panel-heading"><div><span className="section-index">01 / CHUNKING LAB</span><h2>اختبر التقطيع البنيوي</h2><p>أدخل نصاً عربياً أو إنجليزياً لمعاينة المقاطع وبياناتها الوصفية.</p></div><span className="panel-icon">⌘</span></div>
              <label className="field-label" htmlFor="chunk-input">نص المستند</label>
              <textarea id="chunk-input" className="chunk-input" value={chunkText} onChange={(event) => setChunkText(event.target.value)} maxLength={100000} />
              <div className="chunk-controls">
                <label>الحد الأقصى للمقطع <select value={maxChars} onChange={(event) => setMaxChars(Number(event.target.value))}><option value={500}>500 حرف</option><option value={900}>900 حرف</option><option value={1200}>1200 حرف</option><option value={1600}>1600 حرف</option></select></label>
                <span>{chunkText.length.toLocaleString("ar")} / 100,000 حرف</span>
                <button className="primary-button compact" type="button" disabled={busy || !chunkText.trim()} onClick={runChunking}>{busy ? "جارٍ التقطيع..." : "تشغيل التقطيع"} <span>←</span></button>
              </div>
              {chunkResult && <div className="chunk-output"><div className="result-heading"><strong>نتيجة التقطيع</strong><span>{chunkResult.chunk_count} مقطع · {chunkResult.method === "structure-aware" ? "بنيوي" : chunkResult.method}</span></div>{chunkResult.chunks.map((chunk) => <article className="chunk-card" key={chunk.index}><div className="chunk-card-top"><b>CHUNK {String(chunk.index + 1).padStart(2, "0")}</b><span>{chunk.kind} · {chunk.start_char}–{chunk.end_char}</span></div>{chunk.section_path.length > 0 && <small className="section-path">{chunk.section_path.join(" / ")}</small>}<p>{chunk.text}</p></article>)}<p className="method-note">{chunkResult.notice}</p></div>}
            </section>
          )}

          {pdfResult && activeTab === "pdf" && (
            <section className="results-section">
              <div className="results-title"><div><span className="section-index">03 / ANALYSIS REPORT</span><h2>تقرير فحص المستند</h2><p>{pdfResult.filename} · SHA-256: {pdfResult.sha256.slice(0, 18)}…</p></div><span className={warningCount ? "result-state warn" : "result-state ok"}>{warningCount ? `${warningCount} صفحة تتطلب مراجعة` : "لا توجد تنبيهات وفق العتبات الحالية"}</span></div>
              <div className="metric-grid">
                <div className="metric-card"><small>عدد الصفحات</small><strong>{pdfResult.page_count}</strong><span>صفحة مستخرجة</span></div>
                <div className="metric-card"><small>إجمالي المحارف</small><strong>{pdfResult.total_chars.toLocaleString("en")}</strong><span>من طبقة النص</span></div>
                <div className="metric-card"><small>صفحات بتنبيهات</small><strong>{warningCount}</strong><span>تحتاج فحصاً بشرياً</span></div>
                <div className="metric-card"><small>إشارات مختلفة</small><strong>{pdfResult.warning_types_count}</strong><span>أنواع مؤشرات مرصودة</span></div>
              </div>
              <div className="panel page-table-panel"><div className="table-heading"><h3>تفاصيل الصفحات</h3><span>Page-level diagnostics</span></div><div className="table-scroll"><table><thead><tr><th>الصفحة</th><th>المحارف</th><th>نسبة العربية</th><th>أشكال العرض</th><th>الاستبدال</th><th>التحكم</th><th>اتجاه النص</th><th>إشارات الترميز</th><th>الحالة</th></tr></thead><tbody>{pdfResult.pages.map((page) => <tr key={page.page}><td>صفحة {page.page}</td><td>{page.chars.toLocaleString("en")}</td><td>{formatRatio(page.arabic_letter_ratio)}</td><td>{formatRatio(page.presentation_ratio)}</td><td>{page.replacement_chars}</td><td>{page.control_chars}</td><td>{page.bidi_control_chars}</td><td>{page.mojibake_signals}</td><td><span className={page.status === "warn" ? "table-status warn" : "table-status ok"}>{page.status === "warn" ? "مراجعة" : "سليم مبدئياً"}</span></td></tr>)}</tbody></table></div></div>
              <div className="results-bottom">
                <div className="panel"><div className="table-heading"><h3>المؤشرات المكتشفة</h3><span>{pdfResult.warnings.length} نوع</span></div>{pdfResult.warnings.length ? <ul className="warning-list">{pdfResult.warnings.map((flag) => <li key={flag}><span>!</span>{flagLabels[flag] || flag}<small> · {pdfResult.warning_counts[flag] ?? 0} صفحة</small></li>)}</ul> : <p className="empty-state">لم تُسجل مؤشرات وفق العتبات الحالية. هذا لا يثبت خلو المستند من العيوب.</p>}</div>
                <div className="panel"><div className="table-heading"><h3>حدود التقرير</h3><span>READ CAREFULLY</span></div><ul className="limitations">{pdfResult.limitations.map((item) => <li key={item}>{item}</li>)}</ul></div>
              </div>
              <div className="panel preview-panel"><div className="table-heading"><h3>معاينة النص المستخرج</h3><span>أول 6,000 محرف</span></div><pre dir="auto">{pdfResult.text_preview || "لم يتم استخراج نص من طبقة PDF."}</pre></div>
            </section>
          )}

          <footer className="footer"><span>FIRST PRINCIPLES AI · RESEARCH PREVIEW</span><span>بُني للشفافية وقابلية إعادة الإنتاج <b>·</b> لا ادعاءات أداء دون تجارب موثقة</span></footer>
        </div>
      </section>
    </main>
  );
}
