"""Reproducible BM25 benchmark for Arabic text corruption and retrieval robustness."""
from __future__ import annotations
import argparse, csv, json, math, random, re, statistics, unicodedata
from collections import Counter
from pathlib import Path
from typing import Iterable

ARABIC_TOKEN = re.compile(r"[\u0621-\u064A\u066E-\u06D3\u06FA-\u06FC\u0750-\u077F]+")
LATIN_TOKEN = re.compile(r"[A-Za-z0-9_]+")
TASHKEEL = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED]")
BIDI = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]")
CONDITIONS = ("C0", "C1", "C2", "C3", "C4", "C5")
RATIOS = {"C1": 0.10, "C2": 0.30, "C3": 0.60, "C4": 0.30, "C5": 0.30}

def normalize_for_retrieval(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("text must be str")
    value = unicodedata.normalize("NFKC", text)
    value = BIDI.sub("", value).replace("\u0640", "")
    return TASHKEEL.sub("", value).lower()

def tokenize(text: str) -> list[str]:
    value = normalize_for_retrieval(text)
    return ARABIC_TOKEN.findall(value) + LATIN_TOKEN.findall(value)

def _presentation_form_map() -> dict[str, str]:
    mapping = {}
    for codepoint in range(0xFB50, 0xFF00):
        char = chr(codepoint)
        decomposition = unicodedata.decomposition(char)
        if not decomposition or not decomposition.startswith("<"):
            continue
        parts = decomposition.split()
        if len(parts) == 2:
            try:
                base = chr(int(parts[1], 16))
            except ValueError:
                continue
            if "\u0600" <= base <= "\u06ff":
                mapping.setdefault(base, char)
    return mapping

def corrupt_lines(lines: list[str], condition: str, seed: int) -> tuple[list[str], list[int]]:
    if condition not in CONDITIONS:
        raise ValueError(f"unknown condition: {condition}")
    if condition == "C0":
        return list(lines), []
    rng = random.Random(seed)
    count = min(len(lines), max(1, int(round(len(lines) * RATIOS[condition])))) if lines else 0
    selected = set(rng.sample(range(len(lines)), count)) if count else set()
    presentation_map = _presentation_form_map() if condition == "C5" else {}
    output = []
    for index, line in enumerate(lines):
        if index not in selected:
            output.append(line)
        elif condition in ("C1", "C2", "C3"):
            output.append(line[::-1])
        elif condition == "C4":
            words = line.split()
            rng.shuffle(words)
            output.append(" ".join(words))
        else:
            output.append("".join(presentation_map.get(ch, ch) for ch in line))
    return output, sorted(selected)

def chunk_lines(document_id: str, lines: list[str], max_chars: int = 500,
                overlap_lines: int = 1) -> list[dict]:
    if max_chars < 1 or overlap_lines < 0:
        raise ValueError("max_chars must be >= 1 and overlap_lines >= 0")
    chunks, current, start, current_length = [], [], 0, 0
    for index, line in enumerate(lines):
        separator = 1 if current else 0
        if current and current_length + separator + len(line) > max_chars:
            chunks.append({"doc_id": document_id, "start_line": start,
                           "end_line": index - 1, "text": " ".join(current)})
            keep = min(overlap_lines, len(current))
            current = current[-keep:] if keep else []
            start = index - keep
            current_length = len(" ".join(current))
        current.append(line)
        current_length += (1 if len(current) > 1 else 0) + len(line)
    if current:
        chunks.append({"doc_id": document_id, "start_line": start,
                       "end_line": start + len(current) - 1, "text": " ".join(current)})
    return chunks

class BM25:
    def __init__(self, texts: list[str], k1: float = 1.5, b: float = 0.75):
        if not texts:
            raise ValueError("BM25 requires at least one document")
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("invalid BM25 parameters")
        self.k1, self.b = k1, b
        self.documents = [Counter(tokenize(text)) for text in texts]
        self.lengths = [sum(doc.values()) for doc in self.documents]
        self.average_length = statistics.mean(self.lengths) or 1.0
        df = Counter()
        for document in self.documents:
            df.update(document.keys())
        total = len(texts)
        self.idf = {term: math.log(1 + (total - freq + 0.5) / (freq + 0.5))
                    for term, freq in df.items()}

    def scores(self, query: str) -> list[float]:
        scores = [0.0] * len(self.documents)
        for term in set(tokenize(query)):
            inverse_frequency = self.idf.get(term)
            if inverse_frequency is None:
                continue
            for index, document in enumerate(self.documents):
                frequency = document.get(term, 0)
                if frequency:
                    length_norm = 1 - self.b + self.b * self.lengths[index] / self.average_length
                    scores[index] += inverse_frequency * (
                        frequency * (self.k1 + 1) / (frequency + self.k1 * length_norm))
        return scores

def hit_rate_at_k(relevance: list[int], k: int) -> float:
    if k < 1:
        raise ValueError("k must be >= 1")
    return float(any(relevance[:k]))

def recall_at_k(relevance: list[int], total_relevant: int, k: int) -> float:
    if k < 1 or total_relevant < 0:
        raise ValueError("invalid k or total_relevant")
    return sum(relevance[:k]) / total_relevant if total_relevant else 0.0

def reciprocal_rank(relevance: list[int]) -> float:
    return next((1.0 / rank for rank, rel in enumerate(relevance, 1) if rel), 0.0)

def ndcg_at_k(relevance: list[int], total_relevant: int, k: int) -> float:
    if k < 1 or total_relevant < 0:
        raise ValueError("invalid k or total_relevant")
    dcg = sum(rel / math.log2(rank + 2) for rank, rel in enumerate(relevance[:k]))
    ideal_count = min(total_relevant, k)
    idcg = sum(1 / math.log2(rank + 2) for rank in range(ideal_count))
    return dcg / idcg if idcg else 0.0

def paired_bootstrap(a: list[float], b: list[float], *, iterations: int = 5000,
                     seed: int = 0) -> tuple[float, float, float]:
    if len(a) != len(b) or not a:
        raise ValueError("paired samples must be non-empty and equal length")
    if iterations < 100:
        raise ValueError("iterations must be >= 100")
    differences = [x - y for x, y in zip(a, b)]
    rng = random.Random(seed)
    means = [statistics.mean(differences[rng.randrange(len(differences))]
                             for _ in differences) for _ in range(iterations)]
    ordered = sorted(means)
    return statistics.mean(differences), ordered[int(.025 * (iterations - 1))], ordered[int(.975 * (iterations - 1))]

def paired_permutation_p(a: list[float], b: list[float], *, iterations: int = 10000,
                         seed: int = 0) -> float:
    if len(a) != len(b) or not a:
        raise ValueError("paired samples must be non-empty and equal length")
    differences = [x - y for x, y in zip(a, b)]
    observed = abs(statistics.mean(differences))
    rng, extreme = random.Random(seed), 0
    for _ in range(iterations):
        permuted = [v if rng.random() < .5 else -v for v in differences]
        if abs(statistics.mean(permuted)) >= observed:
            extreme += 1
    return (extreme + 1) / (iterations + 1)

def holm_adjust(p_values: list[float]) -> list[float]:
    if any(not 0 <= value <= 1 for value in p_values):
        raise ValueError("p-values must be in [0, 1]")
    ordered = sorted(enumerate(p_values), key=lambda item: item[1])
    adjusted, running, count = [0.0] * len(p_values), 0.0, len(p_values)
    for rank, (index, value) in enumerate(ordered):
        running = max(running, min(1.0, (count - rank) * value))
        adjusted[index] = running
    return adjusted

def _load_inputs(docs_dir: Path, questions_path: Path):
    if not docs_dir.is_dir():
        raise ValueError(f"documents directory does not exist: {docs_dir}")
    documents = {p.name: p.read_text(encoding="utf-8").splitlines()
                 for p in sorted(docs_dir.glob("*.txt"))}
    if not documents:
        raise ValueError("no .txt documents found")
    questions = json.loads(questions_path.read_text(encoding="utf-8"))
    if not isinstance(questions, list):
        raise ValueError("questions JSON must be a list")
    for index, question in enumerate(questions):
        if not isinstance(question, dict) or not all(
            isinstance(question.get(key), str) and question[key].strip()
            for key in ("q", "doc", "evidence")):
            raise ValueError(f"question {index} must contain non-empty q, doc, evidence")
        if question["doc"] not in documents:
            raise ValueError(f"question {index} references unknown document {question['doc']}")
    return documents, questions

def demo_data(n_docs: int = 8, lines_per_doc: int = 24, seed: int = 7):
    rng = random.Random(seed)
    topics = ["التعلم العميق", "معالجة اللغة", "قواعد البيانات", "الشبكات العصبية",
              "الرؤية الحاسوبية", "أمن المعلومات", "الحوسبة السحابية", "الذكاء الاصطناعي"]
    verbs = ["يدرس", "يحلل", "يقارن", "يطور", "يختبر", "يقيس"]
    objects = ["أداء النماذج", "جودة البيانات", "كفاءة الخوارزميات",
               "دقة التصنيف", "سرعة الاستجابة", "تكلفة التنفيذ"]
    documents, questions = {}, []
    for doc_index in range(n_docs):
        lines = []
        for line_index in range(lines_per_doc):
            marker = f"مرجع{doc_index}_{line_index}"
            lines.append(f"يتناول هذا القسم {rng.choice(topics)}، حيث {rng.choice(verbs)} "
                         f"{rng.choice(objects)} في الجامعات العربية. رمز الدليل {marker}.")
        name = f"doc{doc_index}.txt"
        documents[name] = lines
        for line_index in rng.sample(range(lines_per_doc), min(3, lines_per_doc)):
            marker = f"مرجع{doc_index}_{line_index}"
            questions.append({"q": f"ما القسم الذي يتضمن رمز الدليل {marker}؟",
                              "doc": name, "evidence": marker})
    return documents, questions

def run_condition(documents: dict[str, list[str]], questions: list[dict],
                  condition: str, k: int, seed: int, max_chars: int):
    chunks, affected = [], {}
    seed_rng = random.Random(seed)
    for doc_id, lines in sorted(documents.items()):
        document_seed = seed_rng.randrange(0, 2**32)
        transformed, affected_lines = corrupt_lines(lines, condition, document_seed)
        affected[doc_id] = affected_lines
        chunks.extend(chunk_lines(doc_id, transformed, max_chars=max_chars))
    retriever = BM25([chunk["text"] for chunk in chunks])
    per_query = []
    for qi, question in enumerate(questions):
        evidence = normalize_for_retrieval(question["evidence"])
        gold_lines = {i for i, line in enumerate(documents[question["doc"]])
                      if evidence in normalize_for_retrieval(line)}
        relevant_ids = {i for i, chunk in enumerate(chunks)
                        if chunk["doc_id"] == question["doc"] and
                        any(chunk["start_line"] <= line <= chunk["end_line"] for line in gold_lines)}
        if not relevant_ids:
            raise ValueError(f"question {qi} has no gold chunk")
        scores = retriever.scores(question["q"])
        order = sorted(range(len(chunks)), key=lambda idx: (-scores[idx], idx))
        relevance = [int(index in relevant_ids) for index in order]
        per_query.append({"question_index": qi,
                          "hit_rate": hit_rate_at_k(relevance, k),
                          "recall": recall_at_k(relevance, len(relevant_ids), k),
                          "mrr": reciprocal_rank(relevance),
                          "ndcg": ndcg_at_k(relevance, len(relevant_ids), k),
                          "top1_doc": chunks[order[0]]["doc_id"] if order else ""})
    return per_query, affected

def _mean(values: Iterable[float]) -> float:
    values = list(values)
    return statistics.mean(values) if values else 0.0

def run_experiment(documents: dict[str, list[str]], questions: list[dict], *,
                   k: int = 5, seeds: int = 3, max_chars: int = 500,
                   out_dir: Path = Path("output")) -> dict:
    if not documents:
        raise ValueError("at least one document is required")
    if not questions:
        raise ValueError("at least one question is required")
    if k < 1 or seeds < 1 or max_chars < 1:
        raise ValueError("k, seeds, and max_chars must be positive")
    for qi, question in enumerate(questions):
        if question["doc"] not in documents:
            raise ValueError(f"question {qi} references unknown document")
        evidence = normalize_for_retrieval(question["evidence"])
        if not any(evidence in normalize_for_retrieval(line)
                   for line in documents[question["doc"]]):
            raise ValueError(f"question {qi} evidence not found in source document")
    out_dir.mkdir(parents=True, exist_ok=True)
    aggregate, provenance = {}, {"seeds": list(range(seeds)), "k": k,
        "max_chars": max_chars, "conditions": list(CONDITIONS), "affected_lines": {}}
    for condition in CONDITIONS:
        runs = []
        for seed in range(seeds):
            per_query, affected = run_condition(documents, questions, condition, k, seed, max_chars)
            runs.append(per_query)
            provenance["affected_lines"][f"{condition}:{seed}"] = affected
        rows = []
        for qi in range(len(questions)):
            row = {"question_index": qi}
            for metric in ("hit_rate", "recall", "mrr", "ndcg"):
                row[metric] = _mean(run[qi][metric] for run in runs)
            row["top1_doc"] = runs[0][qi]["top1_doc"]
            rows.append(row)
        aggregate[condition] = rows
    metrics = ("hit_rate", "recall", "mrr", "ndcg")
    with (out_dir / "per_query.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["condition", "question_index", *metrics, "top1_doc"])
        writer.writeheader()
        for condition, rows in aggregate.items():
            for row in rows:
                writer.writerow({"condition": condition, **row})
    with (out_dir / "aggregate_metrics.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["condition", *metrics])
        for condition, rows in aggregate.items():
            writer.writerow([condition] + [round(_mean(row[m] for row in rows), 6) for m in metrics])
    comparisons = []
    for left, right in [("C0", c) for c in CONDITIONS[1:]]:
        for metric in metrics:
            a = [row[metric] for row in aggregate[left]]
            b = [row[metric] for row in aggregate[right]]
            mean_diff, low, high = paired_bootstrap(a, b)
            comparisons.append({"comparison": f"{left}-{right}", "metric": metric,
                "mean_diff": mean_diff, "ci_low": low, "ci_high": high,
                "p_raw": paired_permutation_p(a, b)})
    adjusted = holm_adjust([row["p_raw"] for row in comparisons])
    for row, value in zip(comparisons, adjusted):
        row["p_holm"] = value
    with (out_dir / "statistical_tests.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["comparison", "metric", "mean_diff",
            "ci_low", "ci_high", "p_raw", "p_holm"])
        writer.writeheader()
        writer.writerows(comparisons)
    provenance["dataset_class"] = "synthetic_demo_or_user_supplied_unverified_corpus"
    provenance["demo_warning"] = ("Built-in demo questions quote exact synthetic evidence markers; "
        "this is a pipeline smoke test, not a representative retrieval benchmark.")
    provenance["repair_status"] = "C6 omitted: no validated reversal-repair algorithm is implemented."
    provenance["normalization"] = "NFKC, tashkeel/tatweel/BiDi cleanup; no reversal or guessed decoding."
    (out_dir / "provenance.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2),
                                               encoding="utf-8")
    return {"aggregate": aggregate, "comparisons": comparisons, "provenance": provenance}

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--docs", type=Path)
    parser.add_argument("--questions", type=Path)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--max-chars", type=int, default=500)
    parser.add_argument("--out", type=Path, default=Path("output"))
    args = parser.parse_args(argv)
    if args.demo:
        documents, questions = demo_data()
    elif args.docs and args.questions:
        documents, questions = _load_inputs(args.docs, args.questions)
    else:
        parser.error("provide --demo or both --docs and --questions")
    result = run_experiment(documents, questions, k=args.k, seeds=args.seeds,
                            max_chars=args.max_chars, out_dir=args.out)
    print(f"Questions evaluated: {len(questions)}")
    for condition, rows in result["aggregate"].items():
        print(condition, {m: round(_mean(row[m] for row in rows), 4)
                          for m in ("hit_rate", "recall", "mrr", "ndcg")})
    print(f"Results written to: {args.out}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
