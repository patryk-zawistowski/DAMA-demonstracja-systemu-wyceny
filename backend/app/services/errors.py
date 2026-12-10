class ServiceError(Exception):
    """Błąd biznesowy – komunikat przeznaczony dla użytkownika."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


class NotFound(ServiceError):
    def __init__(self, what: str):
        super().__init__(f"Nie znaleziono: {what}", 404)
