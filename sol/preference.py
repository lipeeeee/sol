# collection of "preference" functions to guide sol's personality
from functools import cache
from typing import Callable
import torch
from torch import Tensor
from torch.nn import functional as F
from sol.metadata.champion_identity import CHAMPION_IDENTITY
from sol.utils import TeamEnum as TE

# preference function contract: in: teams(2, 5); out: Tensor(2,)

COLUMN = {name: i for i, name in enumerate(next(iter(CHAMPION_IDENTITY.values())))}
@cache
def champion_identity_cache(device:str|torch.device) -> Tensor:
  # (champ, fields); row 0 is empty
  rows = [[0.0] * len(COLUMN) for _ in range(max(CHAMPION_IDENTITY) + 1)]
  for champ_id, identity in CHAMPION_IDENTITY.items():
    rows[champ_id] = [identity[name] for name in COLUMN]
  return torch.tensor(rows, dtype=torch.float32, device=device)

def color_consistency(teams:Tensor) -> Tensor:
  identity = champion_identity_cache(teams.device)
  colors = ("white", "blue", "red", "green")
  color_table = torch.stack([identity[:, COLUMN[color]] for color in colors], dim=-1)
  champions = F.embedding(teams, F.normalize(color_table, dim=-1))

  # Entry (i, j) is the cosine similarity between two champions on the same team.
  pair_similarity = champions @ champions.mT
  pair_similarity.diagonal(dim1=-2, dim2=-1).zero_()
  teammate_totals = pair_similarity.sum(dim=-1)
  total_similarity = teammate_totals.sum(dim=-1) / 2
  # Removing the champion with the lowest pair total leaves the strongest four-champion core.
  fifth_total = teammate_totals.amin(dim=-1)
  core_similarity = (total_similarity - fifth_total) / 6
  fifth_similarity = fifth_total / 4
  return 100 * (0.8 * core_similarity + 0.2 * fifth_similarity)


# NOTE: can weights be learned? should be a great experiment
DEFAULT_WEIGHTS:dict[Callable, float] = {
  color_consistency: 1.0
}
def preference_score(picks:Tensor, weights:dict[Callable, float]|None=None) -> Tensor:
  assert isinstance(picks, Tensor); assert picks.dtype in (torch.int32, torch.int64), "expected integer champion IDs"
  if picks.shape[-1:] == (10,): picks = picks.unflatten(-1, (2, 5))
  assert picks.shape[-2:] == (2, 5)
  draft_shape = picks.shape[:-2]
  teams = picks.reshape(-1, 2, 5)
  weights = DEFAULT_WEIGHTS if weights is None else weights
  scores = teams.new_zeros((teams.shape[0],), dtype=torch.float32)
  for preference, weight in weights.items():
    if weight == 0: continue
    values = preference(teams)
    assert isinstance(values, Tensor) and values.shape == teams.shape[:2]
    scores.add_(values[:, TE.BLUE] - values[:, TE.RED], alpha=weight)
  return scores.reshape(draft_shape)
