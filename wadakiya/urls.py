from django.contrib import admin
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.urls import path
from ninja import NinjaAPI

api = NinjaAPI(docs_url=None, openapi_url=None)


@api.get("/health", auth=None)
def health(request):
    return {"status": "ok"}


@staff_member_required
def dashboard(request):
    return HttpResponse("waDakiya dashboard", content_type="text/plain")


urlpatterns = [
    path("api/v1/", api.urls),
    path("dashboard/", dashboard, name="dashboard"),
    path("admin/", admin.site.urls),
]
