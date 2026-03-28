from django.urls import path
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static

from . import views

urlpatterns = [
    # Main routes
    path('', views.home_view, name='home'),
    path('signup/', views.signup_view, name='signup'),
    path('casual-home/', views.casual_home_view, name='casual_home'),
    path('login/', auth_views.LoginView.as_view(template_name='login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('upload-xray/', views.upload_xray, name='upload_xray'),

    # Profile routes
    path('profile/edit/', views.edit_profile_view, name='edit_profile'),
    path('profile/upload-image/', views.upload_profile_image, name='upload_profile_image'),

     # Admin routes
    path('admin/dashboard/', views.admin_dashboard_view, name='admin_dashboard'),
    path('admin/users/', views.admin_users_view, name='admin_users'),
    path('admin/users/create/', views.admin_create_user_view, name='admin_create_user'),
    path('admin/users/edit/<int:user_id>/', views.admin_edit_user_view, name='admin_edit_user'),
    path('admin/users/delete/<int:user_id>/', views.admin_delete_user_view, name='admin_delete_user'),
    path('admin/predictions/', views.admin_predictions_view, name='admin_predictions'),
    path('admin/settings/', views.admin_settings_view, name='admin_settings'),
    
     # Password reset
    path('password-reset/', auth_views.PasswordResetView.as_view(
        template_name='password_reset.html',
        email_template_name='password_reset_email.html',
        subject_template_name='password_reset_subject.txt'
    ), name='password_reset'),
    path('password-reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='password_reset_done.html'
    ), name='password_reset_done'),
    path('password-reset-confirm/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='password_reset_confirm.html'
    ), name='password_reset_confirm'),
    path('password-reset-complete/', auth_views.PasswordResetCompleteView.as_view(
        template_name='password_reset_complete.html'
    ), name='password_reset_complete'),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)