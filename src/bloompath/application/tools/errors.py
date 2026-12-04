class ToolArgsError(ValueError):
    """The model called a tool with arguments that fail validation."""


class UnknownToolError(ValueError):
    """The model called a tool that does not exist."""
