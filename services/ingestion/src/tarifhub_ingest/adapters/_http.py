"""Redirect-refusing HTTP opener shared by the source-fetch adapters.

The adapters validate scheme + host on the URL they are *handed* (SSRF guard). But
``urllib``'s default opener silently follows 30x redirects to ANY host, so a hostile
or compromised endpoint could 302 a pinned-host request off to an internal address —
the validation would only ever have covered the initial URL. BAG static files have no
business redirecting, so we fail closed: any 30x response raises ``ValueError`` naming
the rejected ``Location``. This is the only network seam and it is never used by tests.
"""

from __future__ import annotations

import http.client
import urllib.request
from typing import Any


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
    """An ``HTTPRedirectHandler`` that refuses every redirect instead of following it.

    Raising here (rather than returning ``None``) gives a clear, host-naming error and
    guarantees the pinned-host check can never be bypassed by a 30x to another host.
    """

    def redirect_request(  # noqa: PLR0913 — urllib's fixed redirect-hook signature
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        """Refuse the redirect with a host-naming error (urllib override hook)."""

        raise ValueError(
            f"fetch refused a {code} redirect to {newurl!r}; the scheme/host pin only "
            "covers the initial URL, so redirects are not followed (fail closed)"
        )


class _KeptOpen(http.client.HTTPSConnection):
    """An HTTPS connection that does not ask the server to close it after its answer.

    ``urllib`` puts ``Connection: close`` on every request. Asked that way for a large file, the
    BAG's server often closes before the last part of it is out: on 29 December 2026 six of ten
    downloads of the 12.9 MB list of July 2026 ended up to 1 MB short, and none of ten without
    the header, in pairs side by side. It answers a request for the missing range with the whole
    file, so a cut download cannot be continued. ``urllib`` lets go of the connection once the
    head of the answer is there, so it still closes with the response.
    """

    def request(
        self, method: str, url: str, body: Any = None, headers: Any = None, **more: Any
    ) -> None:
        """Send the request without the header (``http.client`` override)."""

        kept = {name: v for name, v in (headers or {}).items() if name.lower() != "connection"}
        super().request(method, url, body, kept, **more)


class _KeptOpenHandler(urllib.request.HTTPSHandler):
    """``urllib``'s own HTTPS handler, on :class:`_KeptOpen`."""

    def https_open(self, req: urllib.request.Request) -> Any:
        """Open ``req`` as the parent does, certificate check included (urllib override hook)."""

        return self.do_open(_KeptOpen, req, context=self._context)


_OPENER = urllib.request.build_opener(_RefuseRedirects(), _KeptOpenHandler())


def open_no_redirect(request: urllib.request.Request, *, timeout: float) -> Any:
    """Open ``request`` with the shared redirect-refusing opener.

    Any 30x response raises ``ValueError`` (via :class:`_RefuseRedirects`) before a
    single byte is read from an unpinned host. Returns the same context-manager
    response object as :func:`urllib.request.urlopen`.
    """

    return _OPENER.open(request, timeout=timeout)
