from ..intelligence import ServiceIssue


class ServiceUnavailable(Exception):
    def __init__(self, code: str, message: str, missing_fields: list[str] | None = None):
        super().__init__(message)
        self.issue = ServiceIssue(code=code, message=message, missing_fields=missing_fields or [])
