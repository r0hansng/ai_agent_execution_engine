"""Provider-level errors with a retryability flag for the guardrails layer."""

from __future__ import annotations


class LLMProviderError(Exception):
    """Base class for translated provider failures."""

    code: str = "PROVIDER_ERROR"
    retryable: bool = False

    def __init__(
        self,
        message: str,
        *,
        retryable: bool | None = None,
        provider_request_id: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if retryable is not None:
            self.retryable = retryable
        self.provider_request_id = provider_request_id


class ProviderRateLimitError(LLMProviderError):
    code = "PROVIDER_RATE_LIMIT"
    retryable = True


class ProviderTimeoutError(LLMProviderError):
    code = "PROVIDER_TIMEOUT"
    retryable = True


class ProviderConnectionError(LLMProviderError):
    code = "PROVIDER_CONNECTION"
    retryable = True


class ProviderServerError(LLMProviderError):
    code = "PROVIDER_SERVER"
    retryable = True


class ProviderConfigError(LLMProviderError):
    """Authentication/permission/configuration problem — do not retry."""

    code = "PROVIDER_CONFIG"
    retryable = False


class ProviderRequestError(LLMProviderError):
    """The request itself was invalid (other than context overflow)."""

    code = "PROVIDER_REQUEST"
    retryable = False


class MalformedProviderResponseError(LLMProviderError):
    """The provider returned content/arguments that could not be normalized."""

    code = "MALFORMED_PROVIDER_RESPONSE"
    retryable = False
