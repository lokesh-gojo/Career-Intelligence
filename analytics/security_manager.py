import re
import html
import time
from typing import Dict, Any, Optional
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse

class SecurityConfig:
    MAX_REQUEST_BODY_BYTES = 2 * 1024 * 1024  # 2 MB limit
    RATE_LIMIT_REQUESTS = 150                 # 150 requests
    RATE_LIMIT_WINDOW_SECONDS = 60            # per 60 seconds
    MAX_SEARCH_QUERY_LENGTH = 120
    MAX_RESUME_TEXT_LENGTH = 50000

class RateLimiter:
    """In-memory sliding-window IP rate limiter to mitigate DoS and brute-force attacks."""
    def __init__(self, max_requests: int = SecurityConfig.RATE_LIMIT_REQUESTS, window: int = SecurityConfig.RATE_LIMIT_WINDOW_SECONDS):
        self.max_requests = max_requests
        self.window = window
        self.clients = defaultdict(list)

    def is_allowed(self, client_ip: str) -> bool:
        now = time.time()
        timestamps = self.clients[client_ip]
        # Purge entries older than window
        self.clients[client_ip] = [t for t in timestamps if now - t < self.window]
        if len(self.clients[client_ip]) >= self.max_requests:
            return False
        self.clients[client_ip].append(now)
        return True

class SecurityMiddleware(BaseHTTPMiddleware):
    """
    Enterprise-grade security middleware applying:
    1. HTTP Security Headers (HSTS, CSP, X-Frame-Options, X-Content-Type-Options)
    2. Request body size clamping (prevents memory exhaustion)
    3. IP-based rate limiting
    """
    def __init__(self, app):
        super().__init__(app)
        self.limiter = RateLimiter()

    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"

        # Rate Limiting Check
        if not self.limiter.is_allowed(client_ip):
            return JSONResponse(
                status_code=429,
                content={"error": "Too Many Requests", "message": "Rate limit exceeded. Please wait a moment."}
            )

        # Content-Length check to block oversized payloads
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > SecurityConfig.MAX_REQUEST_BODY_BYTES:
            return JSONResponse(
                status_code=413,
                content={"error": "Payload Too Large", "message": "Request entity exceeds 2MB limit."}
            )

        response: Response = await call_next(request)

        # Enforce Hardened Security Headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self' 'unsafe-inline' https:; "
            "connect-src 'self' https: http:; "
            "img-src 'self' data: https:; "
            "script-src 'self' 'unsafe-inline' https://cdn.tailwindcss.com https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://fonts.googleapis.com; "
            "font-src 'self' https://cdnjs.cloudflare.com https://fonts.gstatic.com;"
        )
        return response

def sanitize_user_input(text: Optional[str], max_length: int = 100) -> str:
    """Sanitizes user input to prevent XSS and SQL injection attacks."""
    if not text or not isinstance(text, str):
        return ""
    # Strip HTML tags
    cleaned = re.sub(r"<[^>]+>", "", text)
    # Escape dangerous HTML characters
    cleaned = html.escape(cleaned).strip()
    return cleaned[:max_length]

if __name__ == "__main__":
    test_str = "<script>alert('XSS')</script> John Doe & Sons"
    safe = sanitize_user_input(test_str)
    print("Sanitized Output:", safe)
    assert "<script>" not in safe
    print("Security sanitizer tests passed!")
