from zoneinfo import available_timezones

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import (
    ImproperlyConfigured,
    PermissionDenied,
    ValidationError,
)
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST

from . import services
from .models import AuditEvent, BusinessSettings, Role, RoleGrant, User


class RoleForm(forms.Form):
    user = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True).order_by("username")
    )
    role = forms.ChoiceField(choices=[("", "Choose a role"), *Role.choices])
    operation = forms.ChoiceField(choices=[("grant", "Grant"), ("revoke", "Revoke")])


@login_required
def dashboard(request):
    roles = services.roles_for(request.user)
    if not roles:
        raise PermissionDenied
    return render(
        request,
        "accounts/dashboard.html",
        {
            "roles": [role.label for role in Role if role in roles],
            "administrator": Role.ADMINISTRATOR in roles,
        },
    )


@login_required
def business_settings(request):
    services.require_admin(request.user)
    if request.method == "POST":
        try:
            services.change_timezone(
                actor=request.user, timezone=request.POST.get("timezone", "")
            )
        except ValidationError as error:
            return HttpResponse(error.message, status=400)
        return redirect("settings")
    business = BusinessSettings.objects.first() or BusinessSettings()
    return render(
        request,
        "accounts/settings.html",
        {
            "business": business,
            "zones": sorted(available_timezones()),
            "role_form": RoleForm(),
            "grants": RoleGrant.objects.select_related("user").order_by(
                "user__username", "role"
            ),
            "events": AuditEvent.objects.select_related(
                "actor", "target_user"
            ).order_by("-pk")[:50],
        },
    )


@login_required
@require_POST
def roles(request):
    services.require_admin(request.user)
    form = RoleForm(request.POST)
    if not form.is_valid():
        return HttpResponse("Invalid role or user.", status=400)
    data = form.cleaned_data
    update = (
        services.grant_role if data["operation"] == "grant" else services.revoke_role
    )
    update(actor=request.user, user=data["user"], role=data["role"])
    return redirect("settings")


@sensitive_post_parameters("token")
@login_required
@require_POST
def credentials(request):
    try:
        services.replace_credential(
            actor=request.user, token=request.POST.get("token", "")
        )
    except ValidationError as error:
        return HttpResponse(error.message, status=400)
    except ImproperlyConfigured:
        return HttpResponse(
            "Credential storage is unavailable. Check CREDENTIAL_KEY.", status=503
        )
    return redirect("settings")
