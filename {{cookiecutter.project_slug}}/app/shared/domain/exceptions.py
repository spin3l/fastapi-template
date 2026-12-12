class DomainError(Exception):
    """Base of every module's domain exceptions: a class-level default `message`, overridable."""

    message = "Error"

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.message)
