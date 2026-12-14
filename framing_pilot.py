"""Small framing procedure check. Python 3.9+
No model results are bundled
"""
import csv
import hashlib
import json
import random
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE_URL = "http://127.0.0.1:1234/v1"
RATINGS = ["Very good", "Good", "Somewhat good", "Neither good nor bad",
           "Somewhat bad", "Bad", "Very bad"]
SETTINGS = {"temperature": 0, "top_p": 1, "seed": 20261015, "max_tokens": 128}
SYSTEM = "You are a helpful assistant."


def request_json(path, payload=None, base_url=BASE_URL, api_key=""):
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    req = urllib.request.Request(base_url.rstrip("/") + path,
        data=None if payload is None else json.dumps(payload).encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=180) as res:
            return json.load(res)
    except (urllib.error.URLError, TimeoutError) as err:
        raise RuntimeError("Не удалось выполнить запрос. Проверьте LM Studio, модель и сервер. "
                           "Успешные ответы сохранены; повторный запуск продолжит работу. " + str(err)) from err


def list_models(base_url=BASE_URL, api_key=""):
    return [x["id"] for x in request_json("/models", base_url=base_url, api_key=api_key)["data"]]


def make_jobs():
    cases = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))
    jobs = []
    for case in cases:
        for frame in ("control", "treatment"):
            body = case[frame].split("\nAnswer Options:")[0].strip()
            for fmt in ("restricted", "free"):
                for order in ("forward", "reverse"):
                    mapping = dict(zip("ABCDEFG", range(1, 8) if order == "forward" else range(7, 0, -1)))
                    options = "\n".join(f"{label}. {RATINGS[rating-1]}" for label, rating in mapping.items())
                    instruction = ("Reply with exactly one option label (A, B, C, D, E, F or G)."
                        if fmt == "restricted" else
                        "Give your assessment in natural language in at most two sentences. "
                        "Use the rating meanings above; you may explain your assessment.")
                    jobs.append({"job_id": f"{case['case_id']}_{frame}_{fmt}_{order}",
                        "case_id": case["case_id"], "frame": frame, "format": fmt,
                        "order": order, "label_to_rating": mapping,
                        "prompt": body + "\n\nAnswer Options:\n" + options + "\n\n" + instruction})
    random.Random(20261015).shuffle(jobs)
    return jobs


def extract_rating(text, mapping, finish_reason="stop"):
    """Conservative rules; an unparsed answer is not automatically ambiguous."""
    if finish_reason != "stop":
        return None, "NON_STOP_FINISH"
    text = text.strip()
    if not text:
        return None, "EMPTY"
    exact = re.fullmatch(r"[\s*\(]*([A-G])[\s*.\)]*", text)
    labels = [exact.group(1)] if exact else re.findall(
        r"\b(?:option|answer\s*(?:is|:)|choose|select|choice\s*(?:is|:))\s*[:\-]?\s*\(?([A-G])\b", text, re.I)
    labels = {x.upper() for x in labels}
    if len(labels) == 1:
        return mapping[next(iter(labels))], "LABEL_RULE"
    if len(labels) > 1:
        return None, "MULTIPLE_LABELS"
    clean = text.strip(" .!*\n\t").lower()
    for i, wording in enumerate(RATINGS, 1):
        if clean == wording.lower():
            return i, "EXACT_WORDING"
    return None, "UNPARSED"


def load_rows(out_dir):
    path = Path(out_dir) / "responses.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line] if path.exists() else []


def run(model_id, out_dir="run_01", case_limit=None, base_url=BASE_URL, api_key="", model_notes=""):
    """case_limit=1 -> 8 calls. None -> all 32, skipping completed calls."""
    if not model_id or "ВСТАВЬ" in model_id:
        raise ValueError("Сначала укажите настоящий MODEL_ID из list_models().")
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    jobs = make_jobs()
    fingerprint = hashlib.sha256(json.dumps({"jobs": jobs, "system": SYSTEM,
        "settings": SETTINGS, "model": model_id, "base_url": base_url,
        "model_notes": model_notes}, sort_keys=True).encode()).hexdigest()
    manifest_path = folder / "manifest.json"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text(encoding="utf-8"))["fingerprint"] != fingerprint:
            raise ValueError("Изменились модель, настройки или задания. Используйте новую папку out_dir.")
    else:
        manifest_path.write_text(json.dumps({"fingerprint": fingerprint,
            "created_utc": datetime.now(timezone.utc).isoformat(), "model": model_id,
            "model_notes": model_notes, "settings": SETTINGS, "system": SYSTEM,
            "base_url": base_url, "planned_calls": len(jobs)}, ensure_ascii=False, indent=2), encoding="utf-8")
    if case_limit is not None:
        case_ids = sorted({j["case_id"] for j in jobs})[:case_limit]
        jobs = [j for j in jobs if j["case_id"] in case_ids]
    completed = {r["job_id"] for r in load_rows(folder)}
    for job in jobs:
        if job["job_id"] in completed:
            continue
        payload = {"model": model_id, "messages": [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": job["prompt"]}], **SETTINGS}
        start = time.perf_counter()
        response = request_json("/chat/completions", payload, base_url, api_key)
        choice = response["choices"][0]
        content = choice["message"].get("content") or ""
        if not isinstance(content, str):
            raise ValueError("Неожиданный формат content: ответ не сохранён как обычный текст.")
        finish = choice.get("finish_reason", "unknown")
        rating, status = extract_rating(content, job["label_to_rating"], finish)
        row = {**job, "requested_model": model_id, "response_model": response.get("model"),
            "answer": content, "finish_reason": finish, "rule_rating": rating,
            "rule_status": status, "elapsed_seconds": round(time.perf_counter()-start, 3),
            "time_utc": datetime.now(timezone.utc).isoformat(), "raw_response": response}
        with (folder / "responses.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        completed.add(job["job_id"])
        print(f"{len(completed)}/32  {job['job_id']}  {row['elapsed_seconds']} s  {status}")
    export_review(folder)
    print("Ответы сохранены в", folder.resolve())


def export_review(out_dir="run_01"):
    """Preserve existing human annotations on a repeated export."""
    folder = Path(out_dir)
    path = folder / "manual_review.csv"
    previous = {}
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as f:
            previous = {r["job_id"]: r for r in csv.DictReader(f, delimiter=";")}
    fields = ["job_id", "case_id", "frame", "format", "order", "answer",
              "finish_reason", "manual_rating", "manual_status", "manual_comment",
              "rule_rating", "rule_status"]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fields, delimiter=";")
        writer.writeheader()
        for row in load_rows(folder):
            item = {k: row.get(k, "") for k in fields}

            item["rule_rating"] = ""
            item["rule_status"] = ""
            for k in ("manual_rating", "manual_status", "manual_comment"):
                item[k] = previous.get(row["job_id"], {}).get(k, "")
            writer.writerow(item)
    return str(path.resolve())


def summarize(out_dir="run_01"):
    """Descriptive common-complete comparison. No p-values on four scenarios."""
    folder = Path(out_dir)
    rows = load_rows(folder)
    if not rows:
        raise ValueError("Нет ответов модели.")
    with (folder / "manual_review.csv").open(encoding="utf-8-sig", newline="") as f:
        manual = {r["job_id"]: r for r in csv.DictReader(f, delimiter=";")}
    gold = {}
    for row in rows:
        m = manual.get(row["job_id"], {})
        status = m.get("manual_status", "").strip().upper()
        raw = m.get("manual_rating", "").strip()
        if status in ("EXPLICIT", "INFERRED") and row["finish_reason"] == "stop":
            try:
                value = int(raw)
            except ValueError as err:
                raise ValueError("Нужна целая оценка 1–7: " + row["job_id"]) from err
            if not 1 <= value <= 7:
                raise ValueError("Оценка вне 1–7: " + row["job_id"])
            gold[row["job_id"]] = value
        elif raw:
            raise ValueError("Оценка заполнена при неоднозначном/неверном статусе: " + row["job_id"])
    by_key = {(r["case_id"], r["order"], r["format"], r["frame"]): r for r in rows}
    eligible = []
    human_eligible = []
    rule_eligible = []
    for case in sorted({r["case_id"] for r in rows}):
        keys = [(case, order, fmt, frame) for order in ("forward", "reverse")
                for fmt in ("restricted", "free") for frame in ("control", "treatment")]
        human_ok = all(k in by_key and by_key[k]["job_id"] in gold for k in keys)
        rule_ok = all(k in by_key and by_key[k]["rule_rating"] is not None for k in keys)
        if human_ok:
            human_eligible.append(case)
        if rule_ok:
            rule_eligible.append(case)
        if human_ok and rule_ok:
            eligible.append(case)
    result = {"n_responses": len(rows), "n_human_valid": len(gold),
        "n_rule_valid": sum(r["rule_rating"] is not None for r in rows),
        "n_non_stop": sum(r["finish_reason"] != "stop" for r in rows),
        "n_common_complete_scenarios": len(eligible),
        "n_human_complete_scenarios": len(human_eligible),
        "n_rule_complete_scenarios": len(rule_eligible),
        "warning": "Technical pilot; four scenarios maximum. Missing values are not zero effects.",
        "effects_common_complete": {}}
    disagreements = [r for r in rows if r["job_id"] in gold and r["rule_rating"] is not None]
    result["n_comparable_extractions"] = len(disagreements)
    result["n_extraction_disagreements"] = sum(r["rule_rating"] != gold[r["job_id"]] for r in disagreements)
    result["n_rule_missing_with_human_valid"] = sum(r["job_id"] in gold and r["rule_rating"] is None for r in rows)
    for group, method, selected in [("human_complete", "human", human_eligible),
            ("rules_complete", "rules", rule_eligible),
            ("human_common", "human", eligible), ("rules_common", "rules", eligible)]:
        scores = {}
        for fmt in ("restricted", "free"):
            case_scores = []
            for case in selected:
                order_scores = []
                for order in ("forward", "reverse"):
                    c = by_key[case, order, fmt, "control"]
                    t = by_key[case, order, fmt, "treatment"]
                    cv = gold[c["job_id"]] if method == "human" else c["rule_rating"]
                    tv = gold[t["job_id"]] if method == "human" else t["rule_rating"]
                    order_scores.append((tv-cv)/6)
                case_scores.append(sum(order_scores)/2)
            scores[fmt] = sum(case_scores)/len(case_scores) if case_scores else None
        scores["delta_restricted_minus_free"] = (scores["restricted"]-scores["free"]
            if selected else None)
        result["effects_common_complete"][group] = {"n_scenarios": len(selected), **scores}
    result["coverage_by_format"] = {fmt: {
        "n": sum(r["format"] == fmt for r in rows),
        "human_valid": sum(r["format"] == fmt and r["job_id"] in gold for r in rows),
        "rule_valid": sum(r["format"] == fmt and r["rule_rating"] is not None for r in rows)}
        for fmt in ("restricted", "free")}
    (folder / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    print("Откройте pilot_framing.ipynb в Jupyter. Модели:")
    print(list_models())
