from django.contrib import admin
from django.contrib.auth import views
from django.urls import include, path
from club.views import unavailable, not_found

urlpatterns = [
    path('admin/', admin.site.urls),
    path('login/', views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', views.LogoutView.as_view(), name='logout'),
    path('', include('club.urls')),
]
handler404 = not_found
handler500 = unavailable
