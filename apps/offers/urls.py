"""URL configuration for offers app."""

from django.urls import path

from apps.offers.views import (
    CompanyOfferCloseView,
    CompanyOfferDetailView,
    CompanyOfferListView,
    CompanyOfferPublishView,
    OfferDetailView,
    OfferListCreateView,
)

urlpatterns = [
    # Student endpoints
    path("offers", OfferListCreateView.as_view(), name="offer-list-create"),
    path("offers/<uuid:offer_id>", OfferDetailView.as_view(), name="offer-detail"),
    # Company endpoints
    path(
        "companies/me/offers", CompanyOfferListView.as_view(), name="company-offer-list"
    ),
    path(
        "companies/me/offers/<uuid:offer_id>",
        CompanyOfferDetailView.as_view(),
        name="company-offer-detail",
    ),
    path(
        "companies/me/offers/<uuid:offer_id>/publish",
        CompanyOfferPublishView.as_view(),
        name="company-offer-publish",
    ),
    path(
        "companies/me/offers/<uuid:offer_id>/close",
        CompanyOfferCloseView.as_view(),
        name="company-offer-close",
    ),
]
