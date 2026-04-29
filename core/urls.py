from django.urls import path
from . import views

urlpatterns = [
    # Autenticação e Setup
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('setup/', views.setup_conta, name='setup_conta'),
    path('setup-perfil/', views.setup_perfil, name='setup_perfil'),
    
    path('', views.dashboard, name='dashboard'),
    path('tarefa/<int:id>/', views.detalhe_tarefa, name='detalhe_tarefa'),
    path('tarefa/<int:id>/status/', views.update_task_status, name='update_task_status'),
    path('perfil/update/', views.update_perfil, name='update_perfil'),
    
    # Expansão V4
    path('campanhas/', views.campanhas, name='campanhas'),
    path('campanha/<int:id>/', views.detalhe_campanha, name='detalhe_campanha'),
    path('calendario/', views.calendario, name='calendario'),
    path('indicadores/', views.indicadores, name='indicadores'),
    path('relatorio/', views.relatorio, name='relatorio'),
    
    # Sistema de Backup
    path('api/backup/manual/', views.api_backup_manual, name='api_backup_manual'),
    path('api/backup/status/', views.api_status_backup, name='api_status_backup'),
    path('api/backup/history/', views.api_backup_history, name='api_backup_history'),
    path('api/backup/download/<str:filename>/', views.download_backup, name='download_backup'),
]
