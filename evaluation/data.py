"""Input checks for the offline evaluation."""
import json
from dataclasses import dataclass

TIERS = "SML"
ARMS = ("original", "plain", "eight")
GOLDS = ("yes", "no", "possibly", "unknown")
LABELS = {s: s for s in "REF VIEW COMMIT TIME STATE SPACE CAUSE RULE CALC COMP DIRECT OTHER".split()}
FRAMES = {f"F{i:02}": f"F{i:02}" for i in range(1, 13)}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def lines(path):
    with path.open(encoding="utf-8-sig") as f:
        return [json.loads(line) for line in f if line.strip()]


def unique(rows, field):
    result = {}
    for x in rows:
        key = x[field]
        check(isinstance(key,str) and key.strip() and key not in result, f"Invalid or duplicate {field}: {key}")
        result[key] = x
    return result


def validate_item(x, ref):
    check(isinstance(x["question"],str) and x["question"].strip(), f"Empty question {ref}")
    check(x["gold"] in GOLDS, f"Bad gold {ref}")


@dataclass
class Book:
    systems: dict
    windows: dict
    questions: dict
    companions: dict
    variants: dict

    @property
    def items(self):
        return self.questions | self.companions

    def slots(self):
        for qid, q in self.items.items():
            for t in TIERS:
                yield qid, t, q["window_"+t]

    def validate(self):
        check(self.windows and self.questions, "Missing windows or main questions")
        check(not self.questions.keys() & self.companions.keys(),"Companion ID collides with main ID")
        texts = {}
        for wid, entries in self.windows.items():
            check(isinstance(entries,list) and entries and all(isinstance(v,str) and v.strip() for v in entries), f"Invalid window {wid}")
            texts[wid] = "\n\n".join(entries)
        links = {h: [] for h in self.questions}
        for cid, c in self.companions.items():
            parent = self.questions[c["parent"]]
            links[c["parent"]].append(cid)
            check(all(c["window_"+t] == parent["window_"+t] for t in TIERS), f"Wrong companion window {cid}")
            check(c.get("framework",parent["framework"])==parent["framework"], f"Wrong companion framework {cid}")
        for h,q in self.items.items():
            validate_item(q,h)
            if h in self.questions:
                check(q["framework"] in FRAMES, f"Bad framework {h}")
                labs = q["labels"]
                check(isinstance(labs,list) and labs and len(labs)==len(set(labs)) and set(labs)<=LABELS.keys()
                      and ("DIRECT" not in labs or len(labs)==1), f"Invalid labels {h}")
                check(sorted(q.get("companion_ids",links[h]))==sorted(links[h]),f"Wrong links {h}")
                q["companion_ids"] = links[h]
            check(q["evidence"], f"Missing evidence {h}")
            for t in TIERS:
                text = texts[q["window_"+t]]
                for z in q["evidence"]:
                    check(z["quote"].strip() and z["quote"] in text,f"Evidence missing for {h} {t}")
        seen = set()
        for vid,v in self.variants.items():
            validate_item(v,vid)
            h,l = v["qid"],v["label"]
            q = self.questions[h]
            check(l in q["labels"] and (h,l) not in seen and v["evidence"].strip(),f"Invalid variant {vid}")
            check(v.get("parent_gold",q["gold"])==q["gold"] and v.get("parent_question",q["question"])==q["question"],f"Stale parent {vid}")
            seen.add((h,l))
        if self.variants:
            check(seen=={(h,l) for h,q in self.questions.items() for l in q["labels"]},"Need one variant per main label")


def load(folder):
    systems = json.loads((folder / "systems.json").read_text(encoding="utf-8-sig"))
    check(systems and all(isinstance(k, str) and k.strip() and isinstance(v.get("reader"), str)
                          and v["reader"].strip() for k, v in systems.items()), "Invalid system map")
    windows = unique(lines(folder / "windows.jsonl"), "window")
    book = Book(
        systems=systems,
        windows={k: row["entries"] for k, row in windows.items()},
        questions=unique(lines(folder / "questions.jsonl"), "qid"),
        companions=unique(lines(folder / "companions.jsonl"), "qid"),
        variants=unique(lines(folder / "diagnostics.jsonl"), "variant_id"),
    )
    book.validate()
    return book
