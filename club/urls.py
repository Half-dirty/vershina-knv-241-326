from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('health/', views.health, name='health'),
    path('mountains/', views.mountains, name='mountains'),
    path('mountains/new/', views.edit_mountain, name='mountain_new'),
    path('mountains/<int:pk>/edit/', views.edit_mountain, name='mountain_edit'),
    path('climbers/', views.climbers, name='climbers'),
    path('climbers/new/', views.edit_climber, name='climber_new'),
    path('climbers/<int:pk>/edit/', views.edit_climber, name='climber_edit'),
    path('groups/', views.groups, name='groups'),
    path('groups/new/', views.new_group, name='group_new'),
    path('groups/<int:pk>/', views.group_detail, name='group'),
    path('reports/', views.reports, name='reports'),
    path('journal/', views.journal, name='journal'),
]
