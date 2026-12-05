class NotFound(Exception):
    """The record does not exist, or belongs to someone else. Callers cannot tell which."""


class Conflict(Exception):
    pass


class Invalid(Exception):
    pass
