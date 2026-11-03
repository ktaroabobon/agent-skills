from {{PACKAGE}}.entrypoints.http.generated import models
from {{PACKAGE}}.entrypoints.http.generated.services import HealthService


class Health(HealthService):
    def get_healthz(self) -> models.Health:
        return models.Health(status="ok")
