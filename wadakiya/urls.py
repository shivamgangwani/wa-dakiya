from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from ninja import NinjaAPI

from accounts import views

api = NinjaAPI(docs_url=None, openapi_url=None)


@api.get("/health", auth=None)
def health(request):
    return {"status": "ok"}


urlpatterns = [
    path("api/v1/", api.urls),
    path(
        "login/", LoginView.as_view(template_name="accounts/login.html"), name="login"
    ),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/settings/", views.business_settings, name="settings"),
    path("dashboard/roles/", views.roles, name="roles"),
    path("dashboard/credentials/", views.credentials, name="credentials"),
    path("admin/", admin.site.urls),
]
