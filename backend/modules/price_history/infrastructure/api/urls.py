"""REST routes of the Price History module, mounted at /api/price-history/."""

from django.urls import path

from .views import (
    ImportDetailView,
    ImportSamplesView,
    ImportsView,
    SampleConfirmView,
    SampleDiscardView,
    SampleView,
)

urlpatterns = [
    path("imports/", ImportsView.as_view(), name="price-imports"),
    path("imports/<uuid:batch_id>/", ImportDetailView.as_view(), name="price-import"),
    path("imports/<uuid:batch_id>/samples/", ImportSamplesView.as_view(), name="price-samples"),
    path("samples/<uuid:sample_id>/", SampleView.as_view(), name="price-sample"),
    path("samples/<uuid:sample_id>/confirm/", SampleConfirmView.as_view(), name="price-confirm"),
    path("samples/<uuid:sample_id>/discard/", SampleDiscardView.as_view(), name="price-discard"),
]
