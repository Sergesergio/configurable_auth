from django.urls import path

from apps.authorization.api.views import AccountRolesView, RoleDetailView, RoleListView

urlpatterns = [
    path("roles", RoleListView.as_view(), name="api-roles"),
    path("roles/<str:name>", RoleDetailView.as_view(), name="api-role"),
    path("accounts/<uuid:account_id>/roles", AccountRolesView.as_view(), name="api-account-roles"),
]
