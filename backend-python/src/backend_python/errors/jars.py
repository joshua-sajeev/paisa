class JarError(Exception):
    """Base exception for jar-related errors."""


class JarNotFoundError(JarError):
    def __init__(self, message: str = "Jar not found"):
        super().__init__(message)


class JarHasRemainingBalanceError(JarError):
    def __init__(self, message: str = "Cannot archive a jar with remaining balance"):
        super().__init__(message)


class DuplicateJarNameError(JarError):
    def __init__(self, message: str = "Jar name already exists"):
        super().__init__(message)


class JarNameEmptyError(JarError):
    def __init__(self, message: str = "Jar name cannot be empty"):
        super().__init__(message)


class InvalidJarUpdateError(JarError):
    def __init__(self, message: str = "Invalid jar update"):
        super().__init__(message)


class InvalidAllocationTypeError(JarError):
    def __init__(self, message: str = "Invalid allocation type"):
        super().__init__(message)


class InvalidAllocationValueError(JarError):
    def __init__(self, message: str = "Invalid allocation value"):
        super().__init__(message)


class EmptyAllocationConfigurationError(JarError):
    def __init__(self, message: str = "At least one active jar is required"):
        super().__init__(message)


class MissingRemainderJarError(JarError):
    def __init__(self, message: str = "Exactly one remainder jar is required"):
        super().__init__(message)


class MultipleRemainderJarsError(JarError):
    def __init__(self, message: str = "Only one remainder jar is allowed"):
        super().__init__(message)


class PercentageAllocationExceededError(JarError):
    def __init__(
        self,
        message: str = "Percentage allocations must total less than 100",
    ):
        super().__init__(message)


class InvalidDateRangeError(JarError):
    def __init__(self, message: str = "Invalid date range"):
        super().__init__(message)


class InvalidMonthError(JarError):
    def __init__(self, message: str = "Invalid month"):
        super().__init__(message)
