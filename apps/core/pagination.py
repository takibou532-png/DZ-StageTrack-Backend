"""
Pagination for DZ-StageTrack API.

Provides a standard pagination class with configurable page size.
"""

from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request


class StandardPagination(PageNumberPagination):
    """
    Standard pagination for API responses.

    Page size: 20 (default), configurable via `page_size` query param
    Maximum page size: 100
    """

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        """
        Return a paginated response with metadata.

        Adds total count, total pages, and next/previous links.
        """
        return super().get_paginated_response(data)

    def get_page_size(self, request: Request) -> int:
        """
        Get page size from request, respecting max_page_size.

        Args:
            request: The incoming request

        Returns:
            Page size to use
        """
        page_size = super().get_page_size(request)
        return min(page_size, self.max_page_size)
