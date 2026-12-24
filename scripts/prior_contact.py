from solid_contact import *
def check():
    old=get(AS_BUILT/"fit01"/"summary.json")["contacts"]
    new=get(AS_BUILT/"fit02"/"summary.json")["contacts"]
    remaining={frozenset(x[:2]) for x in new}
    pairs=[q[:2] for q in old if frozenset(q[:2]) not in remaining]
    prior={tuple(r["nodes"]):r for r in [json.loads(x) for x in (AS_BUILT/"brep01"/"measurements.jsonl").read_text().splitlines()]}
    rows,d,_=installed()
    lib=Library(rows,d)
    metrics=[]
    for a,b in pairs:
        item=intersection(lib,a,b)
        before=prior[(a,b)]
        if "issue" in before or before["mm3"]<=.00001:raise ValueError((a,b,"no previous contact"))
        if all(d[rows[k][0]]["sha256"]==u for k,u in zip([a,b],before["ids"])):raise ValueError((a,b,"no revision"))
        item.update(nodes=[a,b],initial_mm3=before["mm3"],ids=[d[rows[k][0]]["sha256"] for k in (a,b)])
        metrics.append(item)
        print(a,b,round(before["mm3"],6),round(item["mm3"],7),flush=True)
    categories={"clear02","taps01","gel01"}
    if not categories.issubset({rows[k][0] for r in metrics for k in r["nodes"]}):raise ValueError("changes")
    dump(AS_BUILT/"before_after.json",metrics)
    if max(v["mm3"] for v in metrics)>1.e-5:raise ArithmeticError("remaining contact")
if __name__=="__main__":check()
