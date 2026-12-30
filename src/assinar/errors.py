class AssinarError(Exception):
    """An expected failure. Carries a message key, translated only when shown."""

    def __init__(self, key, **values):
        super().__init__(key)
        self.key, self.values = key, values
