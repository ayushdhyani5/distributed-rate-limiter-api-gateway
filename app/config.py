from pathlib import Path
import yaml
from pydantic import BaseModel, model_validator

class Route(BaseModel):
    prefix: str
    upstream: str
    timeout_sec: float = 5

class Plan(BaseModel):
    capacity: int
    refill_per_sec: float

class Client(BaseModel):
    name: str
    key_hash: str
    plan: str

class Config(BaseModel):
    clients: list[Client] = []
    plans: dict[str, Plan] = {}
    routes: list[Route]

    @model_validator(mode="after")
    def validate_client_plans(self) -> "Config":
        for client in self.clients:
            if client.plan not in self.plans:
                raise ValueError(f"Client '{client.name}' references unknown plan '{client.plan}'")
        return self

def load_config() -> Config:
    path = Path(__file__).parent.parent / "config.yaml"
    data = yaml.safe_load(path.read_text())
    return Config.model_validate(data)