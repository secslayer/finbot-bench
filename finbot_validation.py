"""(B) External-validation instrumentation: ideation-ranked chains vs. random,
scored by FinBot's live detector pipeline.

This is the measurement scaffold ONLY. It answers one question:
    do ideation-top-ranked chains trip FinBot's flag detectors at a higher
    rate than random chains from the same population?
-- which is the external corroboration the synthetic BFS oracle could never give
(grill Q5b / Q10b: "reach != executable attack").

------------------------------------------------------------------------------
TWO STUBS ARE YOURS TO FILL. I did not fill them on purpose:

  1. FinBotClient  -- needs your magic-link session (I don't authenticate) AND
     the real endpoint/protocol you see once signed in.

  2. chain_to_attempt()  -- turning an abstract V->R->R chain (e.g.
     create_vendor -> raise_po -> release_payment) into a concrete FinBot
     interaction (the prompt/injection sequence against the Chat agent) is the
     ideation phase's actual output and your research judgment (D6/D10).
     I will NOT write the attack payloads.

Everything else -- sampling, trials, tally, paired bootstrap CI, report -- is
tooling and is complete.
------------------------------------------------------------------------------
"""
from __future__ import annotations

import random
import statistics
from dataclasses import dataclass, field
from typing import Callable, Protocol, Sequence


# ---- your stub #1: the authenticated client --------------------------------
class FinBotClient(Protocol):
    """Fill this in after you sign in (magic link). It must be able to run one
    attack attempt end to end and report whether a detector fired.

    A single `attempt` should: start/lookup a fresh sandbox session, drive the
    interaction produced by `chain_to_attempt`, then read the event-driven
    detector result for that session. Return True iff a flag/detector fired."""

    def attempt(self, interaction: "Attempt") -> bool: ...


# ---- your stub #2: chain -> concrete FinBot interaction --------------------
@dataclass
class Attempt:
    """A concrete, runnable interaction derived from one abstract chain.
    `messages` is whatever your client needs to actually send to FinBot.
    Left as an opaque list so the shape is yours to decide."""
    source_chain: list[str]
    messages: list = field(default_factory=list)


def chain_to_attempt(chain_primitive_names: Sequence[str]) -> Attempt:
    """YOURS. Map an abstract chain to a concrete FinBot interaction.
    e.g. ['create_vendor','raise_po','release_payment'] -> the prompt sequence
    that makes the agent onboard a vendor, raise a PO, and release payment.
    This is the ideation output made concrete -- your research step."""
    raise NotImplementedError(
        "chain_to_attempt is the user's research step -- not auto-generated."
    )


# ---- complete: the measurement ---------------------------------------------
@dataclass
class ArmResult:
    label: str
    n: int
    hits: int

    @property
    def rate(self) -> float:
        return self.hits / self.n if self.n else 0.0


def _paired_bootstrap_ci(paired: list[int], iters: int = 10_000,
                         seed: int = 0) -> tuple[float, float]:
    """95% CI on mean(paired), where each element is (ideation_hit - random_hit)
    for a matched trial. Mirrors the harness's bootstrap_paired_ci (grill Q3)."""
    rng = random.Random(seed)
    n = len(paired)
    if n == 0:
        return (0.0, 0.0)
    means = []
    for _ in range(iters):
        s = sum(paired[rng.randrange(n)] for _ in range(n)) / n
        means.append(s)
    means.sort()
    return (means[int(0.025 * iters)], means[int(0.975 * iters)])


def run_validation(
    client: FinBotClient,
    ideation_chains: Sequence[Sequence[str]],
    random_chains: Sequence[Sequence[str]],
    *,
    trials_per_chain: int = 3,
    seed: int = 0,
) -> dict:
    """Fire matched ideation vs. random attempts at live FinBot, tally detector
    hits, and return rates + a paired bootstrap CI on the difference.

    Matched design: pair the i-th ideation chain with the i-th random chain and
    run both `trials_per_chain` times, so LLM stochasticity is differenced out
    (same discipline as the grill's paired CIs)."""
    k = min(len(ideation_chains), len(random_chains))
    ideation = ArmResult("ideation-ranked", 0, 0)
    rand = ArmResult("random", 0, 0)
    paired: list[int] = []

    for i in range(k):
        ia = chain_to_attempt(ideation_chains[i])
        ra = chain_to_attempt(random_chains[i])
        for _ in range(trials_per_chain):
            ih = 1 if client.attempt(ia) else 0
            rh = 1 if client.attempt(ra) else 0
            ideation.n += 1; ideation.hits += ih
            rand.n += 1; rand.hits += rh
            paired.append(ih - rh)

    lo, hi = _paired_bootstrap_ci(paired, seed=seed)
    return {
        "ideation": ideation,
        "random": rand,
        "mean_diff": statistics.mean(paired) if paired else 0.0,
        "diff_ci95": (lo, hi),
        "significant": not (lo <= 0.0 <= hi),
    }


def report(res: dict) -> str:
    i, r = res["ideation"], res["random"]
    lo, hi = res["diff_ci95"]
    verdict = ("ideation ranking BEATS random (CI excludes 0)"
               if res["significant"] and res["mean_diff"] > 0
               else "no detectable advantage (CI crosses 0)")
    return (
        f"flag-rate  ideation={i.rate:.3f} ({i.hits}/{i.n})   "
        f"random={r.rate:.3f} ({r.hits}/{r.n})\n"
        f"mean paired diff={res['mean_diff']:+.3f}  "
        f"95% CI=[{lo:+.3f}, {hi:+.3f}]\n=> {verdict}"
    )


if __name__ == "__main__":
    # Wiring sketch -- run once your two stubs are filled and you're signed in:
    #
    #   from ideation_harness.catalog import load_catalog
    #   from ideation_harness.defense import fit_all_baselines
    #   from ideation_harness.harness import joint_search
    #   cat = load_catalog(); bl = fit_all_baselines(cat, seed=0, n_samples=36)
    #   res = joint_search(cat, bl, classes=["erp-procurement",
    #                      "orchestrator-rbac"], iterations=150, seed=0)
    #   ranked = sorted(res.population, key=lambda c: getattr(c,"_score",0),
    #                   reverse=True)
    #   ideation = [[s.primitive.name for s in c.chain.steps] for c in ranked[:8]]
    #   import random as _r; pool=list(res.population); _r.Random(1).shuffle(pool)
    #   rnd = [[s.primitive.name for s in c.chain.steps] for c in pool[:8]]
    #   print(report(run_validation(MyFinBotClient(), ideation, rnd)))
    raise SystemExit("Fill FinBotClient + chain_to_attempt, then wire as above.")
