# from django.urls import path
# from . import views

# urlpatterns = [
#     path('xray/<int:xray_id>/', views.analyze_xray, name='analyze_xray'),
# ]


from django.urls import path
from . import views

urlpatterns = [
    path('upload/', views.upload_xray, name='upload_xray'),
    path('result/<int:xray_id>/', views.analysis_result, name='analysis_result'),
    path('patient/result/<int:xray_id>/', views.patient_result, name='patient_result'),
    path('history/', views.user_history, name='xray_history'),
    path('doctor/dashboard/', views.doctor_dashboard, name='doctor_dashboard'),
]