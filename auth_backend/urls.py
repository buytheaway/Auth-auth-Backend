from django.urls import path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from core import views


urlpatterns = [
    path("", views.root_page),
    path("api/schema", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/auth/register", views.RegisterView.as_view()),
    path("api/auth/login", views.LoginView.as_view()),
    path("api/auth/logout", views.LogoutView.as_view()),
    path("api/auth/me", views.MeView.as_view()),
    path("api/access/roles", views.RoleListView.as_view()),
    path("api/access/elements", views.BusinessElementListView.as_view()),
    path("api/access/rules", views.AccessRuleListCreateView.as_view()),
    path("api/access/rules/<int:rule_id>", views.AccessRuleDetailView.as_view()),
    path("api/mock/items", views.MockItemListView.as_view()),
    path("api/mock/items/<int:item_id>", views.MockItemDetailView.as_view()),
]
