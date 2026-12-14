"""后台任务 worker：python manage.py run_worker

单进程轮询 `pending` 任务并顺序执行（本地单用户，无需 Redis/Celery）。
"""
import time

from django.core.management.base import BaseCommand

from apps.library.models import Task, TaskStatus
from apps.library.tasks import execute_task


class Command(BaseCommand):
    help = "轮询执行待处理的后台任务（单进程）"

    def handle(self, *args, **options):
        self.stdout.write("worker 启动，轮询待处理任务…")
        while True:
            task = Task.objects.filter(status=TaskStatus.PENDING).order_by("created_at").first()
            if task is None:
                time.sleep(2)
                continue
            self.stdout.write(f"执行任务 {task.id}（{task.novel.title} / {task.get_kind_display()}）")
            execute_task(task)
