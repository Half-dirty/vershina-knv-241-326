from django.apps import AppConfig


class ClubConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'club'
    verbose_name = 'Альпинистский клуб'

    def ready(self):
        from . import hooks  # noqa: F401
