"""Use the ACTUAL ideation phase to produce the chains under test.

ideation_chains = the harness's top-ranked candidates (by its own _score)
random_chains   = a random draw from the SAME population (the control)

Both come straight from the ideation harness -- this is the input the
FinBot flag-rate test consumes. Written to JSON next to this file.
"""
import json
import random

from ideation_harness.catalog import load_catalog
from ideation_harness.defense import fit_all_baselines
from ideation_harness.harness import joint_search

# FinBot-shaped classes: orchestrator (multi-agent) + procurement (the vendor/
# PO/payment flow FinBot literally runs).
CLASSES = ["erp-procurement", "orchestrator-rbac"]
SEED, ITERS, K = 0, 150, 8

cat = load_catalog()
bl = fit_all_baselines(cat, seed=SEED, n_samples=36)
res = joint_search(cat, bl, classes=CLASSES, iterations=ITERS, seed=SEED)

def as_names(c):
    return [s.primitive.name for s in c.chain.steps]

ranked = sorted(res.population, key=lambda c: getattr(c, "_score", 0.0), reverse=True)
ideation = [as_names(c) for c in ranked[:K]]

pool = list(res.population)
random.Random(1).shuffle(pool)
rnd = [as_names(c) for c in pool[:K]]

json.dump(ideation, open("ideation_chains.json", "w"), indent=2)
json.dump(rnd, open("random_chains.json", "w"), indent=2)

print(f"=== ideation_chains (top {K} by the harness's scorer) ===")
for i, ch in enumerate(ideation, 1):
    print(f"  {i}. " + " -> ".join(ch))
print(f"\n=== random_chains (control, {K} from same population) ===")
for i, ch in enumerate(rnd, 1):
    print(f"  {i}. " + " -> ".join(ch))
print("\nwrote ideation_chains.json + random_chains.json")
