"""Compare Rasa NLU models on the same held-out Vietnamese utterances."""

import argparse
import asyncio
import csv
import hashlib
import json
import logging
import re
import unicodedata
from collections import Counter
from pathlib import Path



ROOT = Path(__file__).resolve().parent
LABELS = ("verify", "refuse", "doubt", "comply", "share_sensitive", "transfer_money", "hang_up", "unknown")
RISK_LABELS = {"share_sensitive", "transfer_money"}


def normalize(text):
    folded = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    plain = "".join(character for character in folded if not unicodedata.combining(character))
    return " ".join(re.findall(r"[a-z0-9]+", plain))


def training_text_keys(additional_training=None):
    from rasa.shared.nlu.training_data.loading import load_data
    sources = [ROOT.parent / "data", ROOT / "training"]
    if additional_training is not None:
        sources.append(additional_training)
    return {normalize(message.get("text"))
            for source in sources for message in load_data(str(source)).intent_examples}


def validate_rows(rows, allowed_styles, additional_training=None):
    if not rows:
        raise SystemExit("Evaluation set is empty.")
    training_keys = training_text_keys(additional_training)
    seen = set()
    for index, row in enumerate(rows, 1):
        key = normalize(row["text"])
        if row["intent"] not in LABELS or not key or row["style"] not in allowed_styles:
            raise SystemExit(f"Invalid evaluation row {index}.")
        if key in seen or key in training_keys:
            raise SystemExit(f"Evaluation row {index} duplicates another example.")
        seen.add(key)


def evaluation_rows():
    with (ROOT / "heldout.tsv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file, delimiter="\t"))
    validate_rows(rows, {"conversation", "asr_like"})
    if set(row["intent"] for row in rows) != set(LABELS):
        raise SystemExit("The evaluation must include all eight intents.")
    return rows


def speaker_holdout_rows(path, additional_training=None):
    dataset = json.loads(path.read_text(encoding="utf-8-sig"))
    training_speakers = set(dataset["training_speakers"])
    rows = dataset["rows"]
    validate_rows(rows, {"whisper", "message"}, additional_training)
    speakers = {row["speaker"] for row in rows}
    if "" in speakers or not training_speakers or speakers & training_speakers:
        raise SystemExit("Training and holdout must declare disjoint speaker groups.")
    print(f"Speaker holdout: {len(rows)} rows from {len(speakers)} speaker groups.")
    return rows


async def predict(path, rows):
    from rasa.core.agent import Agent
    if path.is_dir():
        models = sorted(path.glob("*.tar.gz"), key=lambda model: model.stat().st_mtime)
        if not models:
            raise SystemExit(f"No Rasa model in {path}")
        path = models[-1]
    print(f"Model: {path.name}", flush=True)
    agent = Agent.load(str(path))
    predictions = []
    for row in rows:
        result = await agent.parse_message(row["text"])
        intent = result["intent"]
        name = intent.get("name")
        # Rasa's fallback label and low-confidence output both defer to the next stage.
        if name not in LABELS or intent.get("confidence", 0) < 0.65:
            name = "unknown"
        predictions.append(name)
    return predictions


def metrics(rows, predictions):
    if not rows or len(rows) != len(predictions):
        raise ValueError('Evaluation requires one prediction per nonempty row.')
    if any(p not in LABELS for p in predictions) or any(r['intent'] not in LABELS for r in rows):
        raise ValueError('Unknown evaluation label.')
    pairs = Counter((row['intent'], prediction) for row, prediction in zip(rows, predictions))
    classes = {}
    for label in LABELS:
        matches = pairs[label, label]
        actual = sum(pairs[label, item] for item in LABELS)
        predicted = sum(pairs[item, label] for item in LABELS)
        classes[label] = {'correct': matches, 'support': actual,
            'f1': 2*matches/(actual+predicted) if actual+predicted else 0.0}
    return {'rows': len(rows), 'correct': sum(pairs[label, label] for label in LABELS),
        'accuracy': sum(pairs[label, label] for label in LABELS)/len(rows),
        'macro_f1': sum(value['f1'] for value in classes.values())/len(LABELS),
        'false_certain': sum(pairs['unknown', label] for label in LABELS if label != 'unknown'),
        'false_risk': sum(pairs[a, b] for a in LABELS if a not in RISK_LABELS for b in RISK_LABELS),
        'classes': classes, 'confusion': {a: {b: pairs[a, b] for b in LABELS} for a in LABELS}}


def regression_gate(baseline, candidate):
    """Regression evidence only; independent human holdout is still required."""
    return (candidate['rows'] == baseline['rows']
            and all(candidate['classes'][label]['support'] == baseline['classes'][label]['support'] for label in LABELS)
            and candidate['accuracy'] >= baseline['accuracy']
            and candidate['macro_f1'] >= baseline['macro_f1']
            and candidate['false_certain'] <= baseline['false_certain']
            and candidate['false_risk'] <= baseline['false_risk']
            and all(candidate['classes'][label]['correct'] >= baseline['classes'][label]['correct']
                    for label in RISK_LABELS))


def model_identity(path):
    if path.is_dir():
        models = sorted(path.glob('*.tar.gz'), key=lambda model: model.stat().st_mtime)
        if not models:
            raise SystemExit(f'No Rasa model in {path}')
        path = models[-1]
    return {'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def report(rows, predictions, *, class_metrics=True):
    values = metrics(rows, predictions)
    total = len(rows)
    pairs = Counter((row["intent"], prediction) for row, prediction in zip(rows, predictions))
    correct = sum(pairs[label, label] for label in LABELS)
    false_certain = sum(pairs["unknown", label] for label in LABELS if label != "unknown")
    false_risk = sum(pairs[expected, predicted] for expected in LABELS if expected not in RISK_LABELS
                     for predicted in RISK_LABELS)
    print(f"Accuracy: {correct}/{total} ({correct / total:.1%})")
    print(f"Unknown misclassified as a known intent: {false_certain}/{sum(row['intent'] == 'unknown' for row in rows)}")
    print(f"Non-risk answers misclassified as high risk: {false_risk}/{sum(row['intent'] not in RISK_LABELS for row in rows)}")
    if not class_metrics:
        print("Scored label coverage:", ", ".join(sorted({row["intent"] for row in rows})))
    else:
        f1_scores = []
        for label in LABELS:
            matches = pairs[label, label]
            actual = sum(pairs[label, item] for item in LABELS)
            predicted = sum(pairs[item, label] for item in LABELS)
            f1 = values['classes'][label]['f1']
            f1_scores.append(f1)
            print(f"  {label}: recall {matches}/{actual}, F1 {f1:.1%}")
        print(f"Macro F1: {sum(f1_scores) / len(LABELS):.1%}")
    for style in sorted({row["style"] for row in rows}):
        subset = [(row, pred) for row, pred in zip(rows, predictions) if row["style"] == style]
        print(f"  {style}: {sum(row['intent'] == pred for row, pred in subset)}/{len(subset)}")
    mistakes = sorted(((count, expected, predicted) for (expected, predicted), count in pairs.items()
                       if expected != predicted), reverse=True)
    print("Most common errors:", ", ".join(f"{a} -> {b}: {count}" for count, a, b in mistakes[:5]))


async def compare(args, rows, speaker_rows):
    all_rows = rows + speaker_rows
    print("\nBaseline")
    baseline = await predict(args.baseline, all_rows)
    result = {'baseline': {'model': model_identity(args.baseline),
                          'metrics': metrics(rows, baseline[:len(rows)])},
              'promotion': 'independent_holdout_required'}
    report(rows, baseline[:len(rows)])
    if speaker_rows:
        result['baseline']['speaker_holdout'] = metrics(speaker_rows, baseline[len(rows):])
        print("Speaker holdout:")
        report(speaker_rows, baseline[len(rows):], class_metrics=False)
    if args.candidate:
        print("\nCandidate")
        candidate = await predict(args.candidate, all_rows)
        result['candidate'] = {'model': model_identity(args.candidate),
                               'metrics': metrics(rows, candidate[:len(rows)])}
        result['regression_gate_passed'] = regression_gate(result['baseline']['metrics'], result['candidate']['metrics'])
        report(rows, candidate[:len(rows)])
        comparisons = Counter((left == row["intent"], right == row["intent"])
                              for row, left, right in zip(rows, baseline, candidate))
        print(f"Paired comparison: {comparisons[False, True]} improved, {comparisons[True, False]} regressed")
        result['paired'] = {'improved': comparisons[False, True], 'regressed': comparisons[True, False]}
        if speaker_rows:
            result['candidate']['speaker_holdout'] = metrics(speaker_rows, candidate[len(rows):])
            print("Speaker holdout:")
            report(speaker_rows, candidate[len(rows):], class_metrics=False)
    return result


async def main():
    import structlog
    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--speaker-holdout", type=Path)
    parser.add_argument("--candidate-training", type=Path, help="Check additional NLU examples for evaluation overlap.")
    parser.add_argument('--output', type=Path, help='Write model hashes, metrics and regression checks as JSON (no transcripts).')
    args = parser.parse_args()
    rows = evaluation_rows()
    if args.candidate_training:
        validate_rows(rows, {"conversation", "asr_like"}, args.candidate_training)
    digest = hashlib.sha256((ROOT / "heldout.tsv").read_bytes()).hexdigest()
    print(f"Held-out rows: {len(rows)}; SHA-256 {digest}")
    speaker_rows = speaker_holdout_rows(args.speaker_holdout, args.candidate_training) if args.speaker_holdout else []
    result = await compare(args, rows, speaker_rows)
    result['heldout'] = {'rows': len(rows), 'sha256': digest}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == "__main__":
    asyncio.run(main())
