"""Ultra-Slim Additive champion-role strengths, model weighs 3.5Kb"""
from sol.utils import *
from sol.utils import TeamEnum as TE
from sol.metadata.champion_id import CHAMPION_ID
from sol.dataset import SolDataset, split_games
from sol.preference import color_consistency, preference_score
from functools import partial
from torch import Tensor, nn, optim

dtype = torch.float32
training_params = {
  "optimizer": partial(optim.Adam, lr=1e-3, weight_decay=0.0),
  "device": "cuda" if torch.cuda.is_available() else "cpu"
}
_device = training_params["device"]
inputs = ["champion"]
preference_weights = {
  color_consistency: 1.0
}

class Sol_1(nn.Module):
  # y = b + strength_blue - strength_red
  def __init__(self, side_aware:bool=False):
    super().__init__()
    embedding_dim = 10 if side_aware else 5
    self.strength_emb = nn.Embedding(max(CHAMPION_ID.values()) + 1, embedding_dim)
    nn.init.zeros_(self.strength_emb.weight)
    self.bias = nn.Parameter(torch.zeros(1))

  def forward(self, champ:Tensor) -> dict[str, Tensor]:
    positions = torch.arange(10, device=champ.device)
    roles = positions % self.strength_emb.embedding_dim
    strengths = self.strength_emb(champ)[:, positions, roles]
    return {
      "win_logits": self.bias + strengths[:, :5].sum(dim=1) - strengths[:, 5:].sum(dim=1),
      "preference_score": preference_score(champ, preference_weights)
    }
model = Sol_1().to(_device)
if DEBUG >= 1: print(model, count_params(model))

def calculate_loss(predictions:dict[str, Tensor], batch:dict[str, Tensor]) -> Tensor:
  assert isinstance(predictions, dict); assert isinstance(batch, dict)
  return nn.functional.binary_cross_entropy_with_logits(predictions["win_logits"], batch["result"])

if TRAINING:
  sd = SolDataset()
  try:
    sd = sd.read_disk("./data/dataset_sol_1.pkl")
  except FileNotFoundError:
    sd = sd.extract_base_data(requested_fields=inputs).write_disk("./data/dataset_sol_1.pkl")
  datasets = []
  for indices in split_games(sd.data):
    datasets.append({
      "champion": torch.tensor([[CHAMPION_ID[name] for name in sd.data["champion"][g]] for g in indices], dtype=torch.long, device=_device),
      "result": torch.tensor([float(sd.data["team_result"][g][TE.BLUE]) for g in indices], dtype=dtype, device=_device)
    })
  assert all(input in sd.data for input in inputs)
  del sd

  if DEBUG >= 2:
    for name, dataset in zip(("train", "valid", "test"), datasets):
      print(f"dataset {name}", {field: tuple(tensor.shape) for field, tensor in dataset.items()})
