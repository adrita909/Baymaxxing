class AQIProviderError(Exception):
    pass


class AQITimeoutError(AQIProviderError):
    pass


class AQIRateLimitError(AQIProviderError):
    pass


class AQIInvalidResponseError(AQIProviderError):
    pass


class AQINoDataError(AQIProviderError):
    pass
