"""Score local prediction files. Only Python's standard library is needed."""
import argparse
import csv
from pathlib import Path

from .data import GOLDS, check, load
from .scoring import diagnostic_report, score, triggers

EXAMPLE = Path(__file__).resolve().parents[1] / "examples"
MAIN_KEYS = ("system", "arm", "qid", "tier")
PROBE_KEYS = ("reader", "variant_id")


def read_predictions(path, keys):
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        check(reader.fieldnames == [*keys, "status", "answer"], f"Bad header in {path.name}")
        for i, row in enumerate(reader, 2):
            where = f"{path.name} line {i}"
            key = tuple(row[k] for k in keys)
            check(None not in row and all(key) and key not in rows, f"Invalid or duplicate row in {where}")
            status, answer = row["status"], row["answer"]
            if status == "ok":
                check(answer in GOLDS, f"Invalid answer in {where}")
            else:
                check(status in {"skipped", "blocked", "pending"} and answer == "",
                      f"Expected missing status and empty answer in {where}")
            rows[key] = {"status": status, "answer": answer}
    return rows


def run(folder, output):
    book = load(folder)
    answers = read_predictions(folder / "predictions.csv", MAIN_KEYS)
    probes = read_predictions(folder / "probes.csv", PROBE_KEYS)
    check(all(key[0] in book.systems for key in answers), "Unknown system")
    check(set(triggers(book, answers)) == set(probes), "Probe set does not match main errors")
    check(folder.resolve() != output.resolve(), "Use a separate output directory")
    output.mkdir(exist_ok=True, parents=True)
    overall, statuses, _ = score(book, answers, output)
    diagnostics = diagnostic_report(book, answers, probes, output)
    return overall, statuses, diagnostics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=EXAMPLE)
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()
    overall, statuses, diag = run(args.input, args.output)
    print("Offline scoring | bundled examples are synthetic")
    print("system   arm         metric           correct / n    accuracy")
    for row in overall:
        if row["sample"] == "paired" and row["tier"] == "SML" and row["rule"] in ("main", "check_unknown"):
            print(f"{row['system']:<8} {row['arm']:<11} {row['rule']:<16} "
                  f"{row['correct']:>4} / {row['n']:<5} {row['accuracy']:>7.2f}%")
    print(f"Answer slots = {sum(statuses.values())}, valid = {statuses['ok']}")
    print(f"Probe links = {diag['links']}, unique probes = {diag['tasks']}, "
          f"correct = {diag['correct']}/{diag['valid']} valid")
    print(f"Tables written to {args.output}")


if __name__ == "__main__":
    main()
