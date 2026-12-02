from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot


class Task(QRunnable):
    def __init__(self, dispatcher, key, work):
        super().__init__()
        self.dispatcher, self.key, self.work = dispatcher, key, work

    def run(self):
        try:
            data = self.work()
            self.dispatcher.done.emit(self.key, data, "")
        except Exception as exc:
            self.dispatcher.done.emit(self.key, None, str(exc))


class Dispatcher(QObject):
    done = Signal(int, object, str)

    def __init__(self, parent):
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.calls = {}
        self.next_id = 0
        self.done.connect(self.finish)

    def submit(self, work, success, failure):
        self.next_id += 1
        self.calls[self.next_id] = (success, failure)
        self.pool.start(Task(self, self.next_id, work))

    @Slot(int, object, str)
    def finish(self, key, data, message):
        success, failure = self.calls.pop(key)
        try:
            failure(message) if message else success(data)
        except (ValueError, OSError, KeyError) as exc:
            self.parent().error(str(exc))
