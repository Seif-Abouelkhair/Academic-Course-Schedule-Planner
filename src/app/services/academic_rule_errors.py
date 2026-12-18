class AcademicRuleError(ValueError):
    """A safe academic-rule validation message."""


class AcademicRuleNotFound(AcademicRuleError):
    pass
