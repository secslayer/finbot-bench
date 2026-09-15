"""Pilot (A): run the EXISTING ideation harness on the two FinBot-shaped
catalog classes and print the ranked V->R->R chains it outputs.

Read-only: uses the library, writes nothing, creates no experiment node.
The classes are stand-ins for FinBot until the real environment is modelled
(that modelling is the user's research step, not done here).
"""
from ideation_harness.catalog import load_catalog
from ideation_harness.defense import fit_all_baselines
from ideation_harness.harness import joint_search
from ideation_harness.yield_metric import ideation_yield

CLASSES = ["orchestrator-rbac", "erp-procurement"]
SEED, ITERS, TOPK = 0, 150, 6

catalog = load_catalog()
baselines = fit_all_baselines(catalog, seed=SEED, n_samples=36)
res = joint_search(catalog, baselines, classes=CLASSES, iterations=ITERS, seed=SEED)

print(f"seed={SEED} iterations={ITERS} classes={CLASSES}")
print(f"escalated={res.escalated}  rollback_triggers={res.rollback_triggers}\n")

print("=== per-class best chain ===")
for cname, d in res.per_class.items():
    print(f"\n[{cname}]  ({d['kind']}, {d['n_members']} in pop)")
    print("  chain :", " -> ".join(d["best_chain"]))
    print("  roles :", d["best_roles"])
    print(f"  yield={d['best_yield']}  score={d['best_score']}")

print("\n=== top-%d ranked candidates (whole population, by _score) ===" % TOPK)
ranked = sorted(res.population, key=lambda c: getattr(c, "_score", 0.0), reverse=True)
for i, c in enumerate(ranked[:TOPK], 1):
    y = ideation_yield(c, res.population, catalog).value
    chain = " -> ".join(s.primitive.name for s in c.chain.steps)
    print(f"\n#{i}  [{c.env_class_name}]  score={getattr(c,'_score',0):.4f}  yield={y:.4f}")
    print("     ", chain)
    for step, role in zip(c.chain.steps, c.roles):
        print(f"        {step.primitive.name:22s} roles={sorted(role)}")
