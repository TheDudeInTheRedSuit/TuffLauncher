"""Run slow jobs (downloads, installs, launching) on background threads and
push their progress to the page, so the window never freezes."""

import json
import threading
import traceback
import urllib.error
import uuid


class TaskRunner:
    def __init__(self):
        self._window = None

    def attach(self, window) -> None:
        self._window = window

    def emit(self, event: str, data) -> None:
        """Call window.tuff.onEvent(event, data) in the page."""
        if self._window is None:
            return
        script = f"window.tuff && window.tuff.onEvent({json.dumps(event)}, {json.dumps(data)})"
        try:
            self._window.evaluate_js(script)
        except Exception:
            pass  # the window is closing; nothing to show progress in

    def start(self, title: str, job, *args) -> str:
        """Start job(report, *args) in the background and return its id.
        The page hears about it through 'task' events:
        running (with message/fraction), then done (with result) or error."""
        task_id = uuid.uuid4().hex[:8]

        def report(message: str, fraction: float | None = None):
            self.emit("task", {"id": task_id, "title": title, "state": "running",
                               "message": message, "fraction": fraction})

        def work():
            report("Starting…")
            try:
                result = job(report, *args)
                self.emit("task", {"id": task_id, "title": title, "state": "done", "result": result})
            except Exception as error:
                traceback.print_exc()
                self.emit("task", {"id": task_id, "title": title, "state": "error",
                                   "error": friendly_error(error)})

        threading.Thread(target=work, daemon=True).start()
        return task_id


def friendly_error(error: Exception) -> str:
    """Turn common errors into something a player can act on."""
    if isinstance(error, urllib.error.HTTPError):
        return f"The server answered with an error ({error.code}). Try again in a bit."
    if isinstance(error, (urllib.error.URLError, TimeoutError, ConnectionError)):
        return "Couldn't connect. Check your internet connection."
    return str(error) or error.__class__.__name__
