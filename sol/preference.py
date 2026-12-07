# collection of "preference" functions to guide sol's personality
from itertools import combinations
from math import comb, sqrt
from typing import Callable
from sol.metadata.champion_identity import CHAMPION_IDENTITY
from sol.metadata.champion_id import CHAMPION_ID

def color_consistency(picks:list[int]) -> float:
  # pairwise cosine similarity with a 4-core rule
  # NOTE: black isn't taken into account because its just "means to an end"
  colors = ("white", "blue", "red", "green")
  champions = [CHAMPION_IDENTITY[pick] for pick in picks]
  total_similarity = 0.0
  teammate_totals = [0.0] * len(picks)
  for i, j in combinations(range(len(picks)), 2):
    first, second = champions[i], champions[j]
    dot_product = 0
    first_length_squared = 0
    second_length_squared = 0
    for color in colors:
      dot_product += first[color] * second[color]
      first_length_squared += first[color] ** 2
      second_length_squared += second[color] ** 2
    length_product = sqrt(first_length_squared * second_length_squared)
    cosine_similarity = dot_product / length_product
    total_similarity += cosine_similarity
    teammate_totals[i] += cosine_similarity
    teammate_totals[j] += cosine_similarity

  if len(picks) != 5: return 100 * (total_similarity / comb(len(picks), 2))
  # Removing the champion with the lowest pair total leaves the strongest four-champion core.
  fifth_total = min(teammate_totals)
  core_similarity = (total_similarity - fifth_total) / 6
  fifth_similarity = fifth_total / 4
  return 100 * (0.8 * core_similarity + 0.2 * fifth_similarity)


# NOTE: can weights be learned? should be a great experiment
WEIGHTS:dict[Callable, float] = {
  color_consistency: 1.0
}
def preference_score(picks:list[int], extra=None) -> float:
  # NOTE: we probably should support multiple modes of input
  assert len(picks) == 5
  return sum((weight * preference(picks) for preference, weight in WEIGHTS.items() if weight), 0.0)

if __name__ == "__main__":
  drafts = {
    "blue/white": ("Ornn", "Sejuani", "Orianna", "Ashe", "Braum"),
    "same draft with draven": ("Ornn", "Sejuani", "Orianna", "Draven", "Braum"),
    "red draft": ("Renekton", "Lee Sin", "Pantheon", "Draven", "Leona"),
    "mixed draft": ("Kayle", "Evelynn", "Ziggs", "Draven", "Leona"),
    "test": ("Renekton", "Sion", "Galio", "Sivir", "Karma"),
  }
  for label, draft in drafts.items():
    score = color_consistency([CHAMPION_ID[name] for name in draft])
    print(f"{label} ({', '.join(draft)}): {score:.3f}")
