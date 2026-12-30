"""Common scoring. Logical observations stay separate from physical requests."""
from collections import Counter, defaultdict
from itertools import product
import csv
import os

from .data import ARMS, LABELS, FRAMES, TIERS, check


def write(path, text):
    tmp = path.with_suffix(path.suffix+".tmp")
    tmp.write_text(text,encoding="utf8")
    os.replace(tmp,path)


def table(path, rows):
    rows = iter(rows)
    first = next(rows,None)
    if first is None:
        write(path,"")
        return
    temp = path.with_suffix(".csv.tmp")
    with temp.open("w",encoding="utf-8-sig",newline="") as f:
        csvout = csv.DictWriter(f,fieldnames=list(first))
        csvout.writeheader()
        csvout.writerow(first)
        csvout.writerows(rows)
    os.replace(temp,path)


def pct(n,d):
    return round(100*n/d,2) if d else ""


def triggers(book, answers):
    """A wrong main answer triggers every label once per physical reader and variant."""
    by_parent = defaultdict(list)
    for vid,v in book.variants.items():
        by_parent[v["qid"]].append(vid)
    targets = Counter()
    for (m,arm,h,t),a in answers.items():
        if h in by_parent and a["status"]=="ok" and a["answer"]!=book.questions[h]["gold"]:
            for vid in by_parent[h]:
                targets[book.systems[m]["reader"],vid] += 1
    return targets


def diagnostic_report(book, answers, variants, dest):
    targets = triggers(book,answers)
    check(set(targets)==set(variants),"Diagnostic selection does not match main errors")
    details,counts,parents = [],defaultdict(Counter),defaultdict(list)
    for (model,vid),n in sorted(targets.items()):
        v = book.variants[vid]
        a = variants[model,vid]
        ok = a["status"]=="ok"
        wrong = ok and a["answer"]!=v["gold"]
        for label in ["all",v["label"]]:
            counts[model,label].update(planned=1,valid=int(ok),wrong=int(wrong))
        parents[model,v["qid"]].append((v["label"],ok,wrong))
        details.append(dict(reader=model,variant_id=vid,parent=v["qid"],label=v["label"],
            links=n,status=a["status"],gold=v["gold"],answer=a.get("answer",""),
            correct=int(not wrong) if ok else ""))
    if book.variants:
        table(dest/"variant_answers.csv",details)
        table(dest/"variant_scores.csv",(dict(reader=m,label=l,**d,
            error_pct=pct(d["wrong"],d["valid"])) for (m,l),d in counts.items()))
        table(dest/"diagnosis.csv",(dict(reader=m,qid=h,n_labels=len(vals),
                            valid=sum(int(v) for _,v,_ in vals),wrong_labels="|".join(l for l,v,w in vals if w),
            outcome="incomplete" if not all(v for _,v,_ in vals) else
                    "all_correct" if not any(w for _,_,w in vals) else
                    "all_wrong" if all(w for _,_,w in vals) else "partial")
            for (m,h),vals in parents.items()))
    return dict(tasks=len(details),links=sum(targets.values()),valid=sum(r["status"]=="ok" for r in details),
                correct=sum(r["correct"]==1 for r in details))


def score(book, answers, dest):
    items = book.items
    conditions = list(product(book.systems,ARMS))
    expected = {(m,a,h,t) for h,t,w in book.slots() for m,a in conditions}
    check(set(answers)==expected,"Missing or unexpected answer slots")
    # Individual correctness, independent of group aggregation.
    correct = {k:(r["answer"]==items[k[2]]["gold"] if r["status"]=="ok" else None) for k,r in answers.items()}
    trials = []
    for h,t,w in book.slots():
        q = items[h]
        parent = q.get("parent",h)
        main = book.questions[parent]
        for m,a in conditions:
            k = (m,a,h,t)
            r = answers[k]
            trials.append(dict(system=m,arm=a,qid=h,tier=t,window=w,kind="main" if h==parent else "companion",
                  parent=parent,framework=main["framework"],labels="|".join(q["labels"]) if h==parent else "",
                  gold=q["gold"],status=r["status"],answer=r.get("answer",""),
                  correct="" if correct[k] is None else int(correct[k]),
                  question=q["question"]))
    table(dest/"answers.csv",trials)
    table(dest/"errors.csv",(z for z in trials if z["correct"]==0))
    counts = defaultdict(lambda: Counter(unique=set(),bad=set()))
    summaries = []
    # The comparison cohort must include every required fact in every condition.
    rules = {
        "main": [(h,[]) for h in book.questions],
        "check_unknown": [(h,q["companion_ids"] if q["gold"]=="unknown" else []) for h,q in book.questions.items()],
        "check_all": [(h,q["companion_ids"]) for h,q in book.questions.items()],
        "unknown_group": [(h,q["companion_ids"]) for h,q in book.questions.items() if q["gold"]=="unknown" and q["companion_ids"]],
        "fact_group": [(h,q["companion_ids"]) for h,q in book.questions.items() if q["companion_ids"]],
        "unknown_fact": [(h,[]) for h,q in book.companions.items() if book.questions[q["parent"]]["gold"]=="unknown"],
        "companion": [(h,[]) for h in book.companions],
    }
    if not book.companions:
        rules = {"main":rules["main"]}
    if any(q["gold"]=="unknown" and not q["companion_ids"] for q in book.questions.values()):
        rules.pop("check_unknown",None)
    for rule,groups in rules.items():
        for h,facts in groups:
            q = items[h]
            f = book.questions[q.get("parent",h)]["framework"]
            paired = {t:all(correct[m,a,c,t] is not None for m,a in conditions for c in [h,*facts]) for t in TIERS}
            for t in TIERS:
                for m,a in conditions:
                    main = correct[m,a,h,t]
                    fc = [correct[m,a,c,t] for c in facts]
                    complete = main is not None and None not in fc
                    if rule=="fact_group":
                        summaries.append(dict(qid=h,system=m,arm=a,tier=t,gold=q["gold"],
                            paired=int(paired[t]),n_facts=len(facts),main_correct=int(main) if main is not None else "",
                            all_facts_correct=int(all(fc)) if None not in fc else "",
                            joint=int(main and all(fc)) if complete else "",
                            failed_facts="|".join(cid for cid,ok in zip(facts,fc) if ok is False),
                            missing_facts="|".join(cid for cid,ok in zip(facts,fc) if ok is None)))
                    if not complete:
                        continue
                    win = main and all(fc)
                    baseline = [correct[m,"original",c,t] for c in [h,*facts]]
                    original = None if None in baseline else all(baseline)
                    dims = [("total","all"),("frame",f)]
                    if rule=="main":
                        dims += [("gold",q["gold"])]
                        for l in q["labels"]:
                            dims.extend([("label",l),("frame_label",f+"+"+l)])
                    for sample,include in (("available",True),("paired",paired[t]),("balanced",all(paired.values()))):
                        if not include:
                            continue
                        for tier in (t,"SML"):
                            for dim,key in dims:
                                d = counts[rule,sample,m,a,tier,dim,key]
                                d["n"] += 1
                                d["correct"] += int(win)
                                d["main_correct"] += int(main)
                                d["checked"] += int(bool(facts))
                                d["facts_pass"] += int(bool(facts) and all(fc))
                                d["wrong_unknown"] += int(not main and answers[m,a,h,t]["answer"]=="unknown")
                                if a!="original" and original is not None:
                                    d["both_valid"] += 1
                                    d["baseline_right"] += int(original)
                                    d["lost"] += int(original and not win)
                                    d["regained"] += int(not original and win)
                                d["unique"].add(h)
                                if not win:
                                    d["bad"].add(h)
    table(dest/"fact_checks.csv",summaries)
    overall = []
    rows = []
    for (rule,sample,m,a,t,dim,k),d in sorted(counts.items()):
        n = d["n"]
        tot = counts[rule,sample,m,a,t,"total","all"]
        wrong = n-d["correct"]
        r = dict(rule=rule,sample=sample,system=m,arm=a,tier=t,dimension=dim,group=k,
                 name=" × ".join(FRAMES.get(v,LABELS.get(v,v)) for v in k.split("+")),
                 distinct=len(d["unique"]),n=n,correct=d["correct"],accuracy=pct(d["correct"],n),
                 wrong=wrong,distinct_wrong=len(d["bad"]),error_pct=pct(wrong,n),
                 share_of_errors_pct=pct(wrong,tot["n"]-tot["correct"]),wrong_unknown=d["wrong_unknown"],
                 before=d["main_correct"],checked=d["checked"],facts_pass=d["facts_pass"],
                 lost_to_fact_check=d["main_correct"]-d["correct"],
                 matched_original=d["both_valid"],original_right=d["baseline_right"],
                 lost=d["lost"],loss_pct=pct(d["lost"],d["baseline_right"]),regained=d["regained"])
        rows.append(r)
        if dim=="total":
            overall.append(r)
    table(dest/"scores.csv",rows)
    table(dest/"overview.csv",overall)
    table(dest/"label_errors.csv",(r for r in rows if r["dimension"]=="label" and r["sample"]=="available"))
    table(dest/"frame_label.csv",(r for r in rows if r["dimension"]=="frame_label" and r["sample"]=="paired"))
    return overall,Counter(r["status"] for r in trials),rows
