import torch
from chatterbox.vc import ChatterboxVC

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

model = ChatterboxVC.from_pretrained(DEVICE)