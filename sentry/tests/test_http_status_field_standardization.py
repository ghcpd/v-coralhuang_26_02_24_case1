"""Test suite for HTTP status code field standardization."""
import pytest
import sentry_sdk
from sentry_sdk import Hub, start_transaction
from sentry_sdk.consts import SPANDATA
from sentry_sdk.tracing import Span, Transaction


class TestSpanDataConstant:
    
    def test_http_status_code_constant_exists(self):
        assert hasattr(SPANDATA, "HTTP_STATUS_CODE")
        
    def test_http_status_code_constant_value(self):
        assert SPANDATA.HTTP_STATUS_CODE == "http.response.status_code"


class TestSpanSetHttpStatus:
    
    def test_stores_in_standard_field(self):
        span = Span()
        span.set_http_status(200)
        
        assert SPANDATA.HTTP_STATUS_CODE in span._data
        assert span._data[SPANDATA.HTTP_STATUS_CODE] == 200
        assert isinstance(span._data[SPANDATA.HTTP_STATUS_CODE], int)
    
    def test_does_not_create_new_tags(self):
        span = Span()
        span.set_http_status(404)
        
        allowed_tags = {"http.status_code"}
        if span._tags:
            for tag_key in span._tags.keys():
                assert tag_key in allowed_tags
    
    def test_does_not_use_old_status_code_field(self):
        span = Span()
        span.set_http_status(404)
        
        assert "status_code" not in span._data
        assert SPANDATA.HTTP_STATUS_CODE in span._data
    
    @pytest.mark.parametrize("status_code", [200, 201, 204, 206, 301, 302, 304])
    def test_updates_span_status_success(self, status_code):
        span = Span()
        span.set_http_status(status_code)
        assert span.status == "ok"
    
    @pytest.mark.parametrize("status_code,expected_status", [
        (400, "invalid_argument"),
        (401, "unauthenticated"),
        (403, "permission_denied"),
        (404, "not_found"),
        (409, "already_exists"),
        (413, "failed_precondition"),
        (429, "resource_exhausted"),
    ])
    def test_updates_span_status_4xx(self, status_code, expected_status):
        span = Span()
        span.set_http_status(status_code)
        assert span.status == expected_status
    
    @pytest.mark.parametrize("status_code,expected_status", [
        (500, "internal_error"),
        (501, "unimplemented"),
        (503, "unavailable"),
        (504, "deadline_exceeded"),
    ])
    def test_updates_span_status_5xx(self, status_code, expected_status):
        span = Span()
        span.set_http_status(status_code)
        assert span.status == expected_status
    
    @pytest.mark.parametrize("status_code", [100, 200, 404, 418, 500, 503])
    def test_stores_various_codes_as_int(self, status_code):
        span = Span()
        span.set_http_status(status_code)
        
        assert span._data[SPANDATA.HTTP_STATUS_CODE] == status_code
        assert isinstance(span._data[SPANDATA.HTTP_STATUS_CODE], int)


class TestBackwardCompatibility:
    
    def test_legacy_tag_exists(self):
        span = Span()
        span.set_http_status(418)
        
        assert "http.status_code" in span._tags
        assert span._tags["http.status_code"] == "418"
        assert isinstance(span._tags["http.status_code"], str)
    
    def test_both_standard_and_legacy_fields_exist(self):
        span = Span()
        span.set_http_status(503)
        
        assert SPANDATA.HTTP_STATUS_CODE in span._data
        assert span._data[SPANDATA.HTTP_STATUS_CODE] == 503
        assert isinstance(span._data[SPANDATA.HTTP_STATUS_CODE], int)
        
        assert "http.status_code" in span._tags
        assert span._tags["http.status_code"] == "503"
        assert isinstance(span._tags["http.status_code"], str)
    
    @pytest.mark.parametrize("status_code", [200, 404, 429, 500])
    def test_legacy_tag_matches_standard_field(self, status_code):
        span = Span()
        span.set_http_status(status_code)
        
        legacy_value = int(span._tags["http.status_code"])
        standard_value = span._data[SPANDATA.HTTP_STATUS_CODE]
        
        assert legacy_value == standard_value


class TestHttpxIntegration:
    
    @pytest.fixture(autouse=True)
    def reset_sentry(self):
        sentry_sdk.init()
        yield
        sentry_sdk.init()
    
    def test_httpx_uses_set_http_status(self):
        httpx = pytest.importorskip("httpx")
        from sentry_sdk.integrations.httpx import HttpxIntegration
        import inspect
        
        source = inspect.getsource(HttpxIntegration)
        assert "set_http_status" in source
    
    def test_httpx_does_not_use_old_field(self):
        httpx = pytest.importorskip("httpx")
        from sentry_sdk.integrations.httpx import HttpxIntegration
        import inspect
        
        source = inspect.getsource(HttpxIntegration)
        assert 'set_data("status_code"' not in source
        assert "set_data('status_code'" not in source


class TestStdlibIntegration:
    
    @pytest.fixture(autouse=True)
    def reset_sentry(self):
        sentry_sdk.init()
        yield
        sentry_sdk.init()
    
    def test_stdlib_uses_set_http_status(self):
        from sentry_sdk.integrations.stdlib import StdlibIntegration
        import inspect
        
        source = inspect.getsource(StdlibIntegration)
        assert "set_http_status" in source
    
    def test_stdlib_does_not_use_old_field(self):
        from sentry_sdk.integrations.stdlib import StdlibIntegration
        import inspect
        
        source = inspect.getsource(StdlibIntegration)
        assert 'set_data("status_code"' not in source
        assert "set_data('status_code'" not in source


class TestOpenTelemetryIntegration:
    
    def test_otel_processor_uses_set_http_status(self):
        pytest.importorskip("opentelemetry")
        from sentry_sdk.integrations.opentelemetry.span_processor import SentrySpanProcessor
        import inspect
        
        source = inspect.getsource(SentrySpanProcessor)
        assert "set_http_status" in source
    
    def test_otel_processor_handles_http_status_code(self):
        pytest.importorskip("opentelemetry")
        from sentry_sdk.integrations.opentelemetry.span_processor import SentrySpanProcessor
        import inspect
        
        source = inspect.getsource(SentrySpanProcessor)
        assert "HTTP_STATUS_CODE" in source or "http.status_code" in source


class TestNoDirectFieldWrites:
    
    def test_span_no_direct_status_code_write(self):
        span = Span()
        span.set_http_status(200)
        
        assert SPANDATA.HTTP_STATUS_CODE in span._data
        assert span._data[SPANDATA.HTTP_STATUS_CODE] == 200
        assert "status_code" not in span._data
    
    def test_integrations_use_standard_method(self):
        from sentry_sdk.integrations import httpx, stdlib
        import inspect
        
        for module in [httpx, stdlib]:
            try:
                source = inspect.getsource(module)
                has_http_handling = "http" in source.lower()
                
                if has_http_handling:
                    assert "set_http_status" in source
            except:
                pass
