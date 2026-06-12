"""
任务调度器
管理发布任务队列，支持批量发布、暂停/继续、失败重试、定时发布。
"""

import time
import random
import threading
from enum import Enum
from datetime import datetime, timedelta
from loguru import logger
from src.core.browser import BrowserManager
from src.core.publisher import VideoPublisher
from src.config import app_config
from src.utils import database as db


class SchedulerState(Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPING = "stopping"


class TaskScheduler:
    """发布任务调度器。"""

    def __init__(self):
        self.state = SchedulerState.IDLE
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._current_task_id: int | None = None
        self._current_browser: BrowserManager | None = None

        # 回调
        self.on_task_start = None
        self.on_task_done = None
        self.on_progress = None
        self.on_all_done = None

        # 定时任务
        self._scheduled_tasks: list[dict] = []
        self._scheduler_thread: threading.Thread | None = None
        self._scheduler_running = False

    @property
    def is_running(self) -> bool:
        return self.state == SchedulerState.RUNNING

    @property
    def is_paused(self) -> bool:
        return self.state == SchedulerState.PAUSED

    def start(self, account_id: int = None):
        """开始执行待处理任务。"""
        if self.state == SchedulerState.RUNNING:
            return
        self._stop_event.clear()
        self._pause_event.set()
        self.state = SchedulerState.RUNNING
        self._thread = threading.Thread(target=self._run_loop, args=(account_id,), daemon=True)
        self._thread.start()
        logger.info("任务调度器已启动")

    def stop(self):
        """停止调度器。"""
        if self.state != SchedulerState.RUNNING:
            return
        self.state = SchedulerState.STOPPING
        self._stop_event.set()
        self._pause_event.set()

    def pause(self):
        if self.state == SchedulerState.RUNNING:
            self.state = SchedulerState.PAUSED
            self._pause_event.clear()

    def resume(self):
        if self.state == SchedulerState.PAUSED:
            self.state = SchedulerState.RUNNING
            self._pause_event.set()

    def add_scheduled_task(self, account_id: int, video_path: str,
                           run_at: datetime, title: str = None,
                           description: str = None, repeat_daily: bool = False):
        """添加定时发布任务。"""
        task = {
            "account_id": account_id,
            "video_path": video_path,
            "title": title,
            "description": description,
            "run_at": run_at,
            "repeat_daily": repeat_daily,
            "enabled": True,
        }
        self._scheduled_tasks.append(task)
        if not self._scheduler_running:
            self._start_scheduler()
        logger.info(f"定时任务已添加: {run_at} - {video_path}")

    def remove_scheduled_task(self, index: int):
        if 0 <= index < len(self._scheduled_tasks):
            self._scheduled_tasks.pop(index)

    def get_scheduled_tasks(self) -> list[dict]:
        return self._scheduled_tasks.copy()

    def _start_scheduler(self):
        self._scheduler_running = True
        self._scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self._scheduler_thread.start()

    def _scheduler_loop(self):
        while self._scheduler_running:
            now = datetime.now()
            for task in self._scheduled_tasks:
                if not task["enabled"]:
                    continue
                if task["run_at"] <= now:
                    logger.info(f"定时任务触发: {task['video_path']}")
                    # 创建持久化任务
                    db.create_task(
                        task["account_id"], task["video_path"],
                        task.get("title"), task.get("description"),
                    )
                    # 如果调度器没在运行，启动它
                    if self.state == SchedulerState.IDLE:
                        self.start(task["account_id"])
                    # 更新下次运行时间
                    if task["repeat_daily"]:
                        task["run_at"] = now + timedelta(days=1)
                    else:
                        task["enabled"] = False
            time.sleep(30)

    def _run_loop(self, account_id: int = None):
        """调度主循环。"""
        try:
            while not self._stop_event.is_set():
                self._pause_event.wait()
                if self._stop_event.is_set():
                    break

                tasks = db.get_pending_tasks(account_id)
                if not tasks:
                    break

                for task in tasks:
                    if self._stop_event.is_set():
                        break
                    self._pause_event.wait()
                    if self._stop_event.is_set():
                        break

                    if self._check_daily_limit(task["account_id"]):
                        continue

                    self._execute_task(task)

                    if not self._stop_event.is_set():
                        interval = random.uniform(
                            app_config.publish_interval_min,
                            app_config.publish_interval_max,
                        )
                        self._stop_event.wait(interval)
        except Exception as e:
            logger.exception(f"调度器异常: {e}")
        finally:
            self.state = SchedulerState.IDLE
            self._current_task_id = None
            if self._current_browser:
                self._current_browser.close()
                self._current_browser = None
            if self.on_all_done:
                self.on_all_done()

    def _execute_task(self, task: dict):
        task_id = task["id"]
        account_id = task["account_id"]
        self._current_task_id = task_id

        logger.info(f"执行任务 {task_id} (账号={account_id})")
        if self.on_task_start:
            self.on_task_start(task_id, account_id)

        try:
            self._current_browser = BrowserManager(account_id)
            self._current_browser.start()
            publisher = VideoPublisher(self._current_browser, account_id)
            result = publisher.publish(
                video_path=task["video_path"],
                title=task.get("title"),
                description=task.get("description"),
                product_id=task.get("product_id"),
                on_progress=lambda s, p, m: self._on_task_progress(task_id, s, p, m),
            )
            success, message = result["success"], result["message"]
        except Exception as e:
            success, message = False, str(e)
        finally:
            if self._current_browser:
                self._current_browser.close()
                self._current_browser = None
            self._current_task_id = None

        if self.on_task_done:
            self.on_task_done(task_id, success, message)

    def _on_task_progress(self, task_id, stage, progress, message):
        if self.on_progress:
            self.on_progress(task_id, stage, progress, message)

    def _check_daily_limit(self, account_id: int) -> bool:
        account = db.get_account(account_id)
        if not account:
            return True
        return account.get("pending_today", 0) >= app_config.daily_limit

    def recover_interrupted_tasks(self):
        """恢复中断的任务。"""
        conn = db.get_connection()
        rows = conn.execute(
            "SELECT * FROM publish_tasks WHERE status IN ('uploading', 'publishing', 'preprocessing')"
        ).fetchall()
        for row in rows:
            task = dict(row)
            logger.info(f"恢复中断任务 {task['id']} (状态={task['status']})")
            # 结果未知的任务不自动重试
            db.update_task_status(task["id"], "pending")
        return len(rows)

    def get_status(self) -> dict:
        return {
            "state": self.state.value,
            "current_task_id": self._current_task_id,
            "scheduled_count": len([t for t in self._scheduled_tasks if t["enabled"]]),
        }


# 全局调度器
scheduler = TaskScheduler()
