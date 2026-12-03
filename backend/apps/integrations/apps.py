from django.apps import AppConfig
from django.core import checks

from apps.integrations.checks import check_provider_credentials


class IntegrationsConfig(AppConfig):
    name = "apps.integrations"
    verbose_name = "External providers"

    def ready(self) -> None:
        checks.register(check_provider_credentials)
