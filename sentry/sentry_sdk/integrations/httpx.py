from sentry_sdk import Hub
from sentry_sdk.consts import OP, SPANDATA
from sentry_sdk.integrations import Integration, DidNotEnable
from sentry_sdk.tracing_utils import should_propagate_trace
from sentry_sdk.utils import logger, parse_url

from sentry_sdk._types import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any


try:
    from httpx import AsyncClient, Client, Request, Response  # type: ignore
except ImportError:
    raise DidNotEnable("httpx is not installed")

__all__ = ["HttpxIntegration"]


class HttpxIntegration(Integration):
    identifier = "httpx"

    @staticmethod
    def setup_once():
        # type: () -> None
        """
        httpx has its own transport layer and can be customized when needed,
        so patch Client.send and AsyncClient.send to support both synchronous and async interfaces.
        """
        # Patch Client.send
        real_client_send = Client.send

        def client_send(self, request, **kwargs):
            # type: (Client, Request, **Any) -> Response
            hub = Hub.current
            if hub.get_integration(HttpxIntegration) is None:
                return real_client_send(self, request, **kwargs)

            parsed_url = parse_url(str(request.url), sanitize=False)

            with hub.start_span(
                op=OP.HTTP_CLIENT,
                description="%s %s" % (request.method, parsed_url.url),
            ) as span:
                span.set_data(SPANDATA.HTTP_METHOD, request.method)
                span.set_data("url", parsed_url.url)
                span.set_data(SPANDATA.HTTP_QUERY, parsed_url.query)
                span.set_data(SPANDATA.HTTP_FRAGMENT, parsed_url.fragment)

                if should_propagate_trace(hub, str(request.url)):
                    for key, value in hub.iter_trace_propagation_headers():
                        logger.debug(
                            "[Tracing] Adding `{key}` header {value} to outgoing request to {url}.".format(
                                key=key, value=value, url=request.url
                            )
                        )
                        request.headers[key] = value

                rv = real_client_send(self, request, **kwargs)

                # Store HTTP status code using the standard field
                span.set_http_status(rv.status_code)
                span.set_data("reason", rv.reason_phrase)

                return rv

        Client.send = client_send

        # Patch AsyncClient.send
        real_async_send = AsyncClient.send

        async def async_send(self, request, **kwargs):
            # type: (AsyncClient, Request, **Any) -> Response
            hub = Hub.current
            if hub.get_integration(HttpxIntegration) is None:
                return await real_async_send(self, request, **kwargs)

            parsed_url = parse_url(str(request.url), sanitize=False)

            with hub.start_span(
                op=OP.HTTP_CLIENT,
                description="%s %s" % (request.method, parsed_url.url),
            ) as span:
                span.set_data(SPANDATA.HTTP_METHOD, request.method)
                span.set_data("url", parsed_url.url)
                span.set_data(SPANDATA.HTTP_QUERY, parsed_url.query)
                span.set_data(SPANDATA.HTTP_FRAGMENT, parsed_url.fragment)

                if should_propagate_trace(hub, str(request.url)):
                    for key, value in hub.iter_trace_propagation_headers():
                        logger.debug(
                            "[Tracing] Adding `{key}` header {value} to outgoing request to {url}.".format(
                                key=key, value=value, url=request.url
                            )
                        )
                        request.headers[key] = value

                rv = await real_async_send(self, request, **kwargs)

                # Store HTTP status code using the standard field
                span.set_http_status(rv.status_code)
                span.set_data("reason", rv.reason_phrase)

                return rv

        AsyncClient.send = async_send
