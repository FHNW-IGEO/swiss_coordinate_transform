class ReframeError(RuntimeError):
    """Exception raised for REFRAME transformation errors.

    Raised when a requested frame combination is unsupported, input coordinates
    fall outside a required transformation grid, or a PROJ grid file cannot be
    located.

    Inherits from :exc:`RuntimeError` to mirror the ``std::runtime_error``
    thrown by the original REFRAME C++/CLI wrapper.
    """
