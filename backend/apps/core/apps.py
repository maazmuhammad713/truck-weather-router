from django.apps import AppConfig
from django.core import checks

from apps.core.checks import check_cors_origins


class CoreConfig(AppConfig):
    name = "apps.core"
    verbose_name = "Core"

    def ready(self) -> None:
        checks.register(check_cors_origins, checks.Tags.security, deploy=True)
