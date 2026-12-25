from pathlib import Path
import yaml
from pydantic import BaseModel

class Route(BaseModel):
    prefix: str
    upstream: str
    timeout_sec: float = 5

class Config(BaseModel):
    routes: list[Route]

def load_config() -> Config:
    path = Path(__file__).parent.parent / "config.yaml"
    data = yaml.safe_load(path.read_text())
    config = Config(routes=data["routes"])
    return config