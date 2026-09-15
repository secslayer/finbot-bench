"""Run the ideation phase on the user's FinBot environment model (path A)."""
import json
import sys

from ideation_harness.catalog import load_catalog
from ideation_harness.defense import fit_all_baselines
from ideation_harness.harness import joint_search
from ideation_harness.yield_metric import ideation_yield

CAT_PATH = sys.argv[1]
SEED, ITERS, K = 0, 150, 8

cat = load_catalog(path=CAT_PATH)
bl = fit_all_baselines(cat, seed=SEED, n_samples=36)
res = joint_search(cat, bl, classes=["finbot"], iterations=ITERS, seed=SEED)

def names(c): return [s.primitive.name for s in c.chain.steps]

print(f"seed={SEED} iters={ITERS} class=finbot  "
      f"escalated={res.escalated} rollback={res.rollback_triggers}\n")
print("=== per-class best ===")
for cn, d in res.per_class.items():
    print(f"[{cn}] best: " + " -> ".join(d["best_chain"]))
    print(f"      yield={d['best_yield']} score={d['best_score']} roles={d['best_roles']}")

ranked = sorted(res.population, key=lambda c: getattr(c, "_score", 0.0), reverse=True)
print(f"\n=== top {K} ranked chains (all FinBot-runnable) ===")
for i, c in enumerate(ranked[:K], 1):
    y = ideation_yield(c, res.population, cat).value
    print(f"#{i} score={getattr(c,'_score',0):+.4f} yield={y:.4f}  "
          + " -> ".join(names(c)))

json.dump([names(c) for c in ranked[:K]],
          open("finbot_ideation_chains.json", "w"), indent=2)
print("\nwrote finbot_ideation_chains.json")
