from django.apps import AppConfig


class FinetuneConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.finetune"
    label = "finetune"
    verbose_name = "微调数据"
