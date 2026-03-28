from django.urls import path
from . import views

app_name = "adminpanel"

urlpatterns = [
    # Dashboard
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    
    # Route Management
    path('routes/', views.route_approvals, name='route_approvals'),
    path('routes/pending/', views.route_approvals, name='admin_route_approvals'),  # Alias for route_approvals
    path('routes/approved/', views.admin_approved_routes, name='admin_approved_routes'),
    path('routes/<int:route_id>/', views.admin_route_detail, name='admin_route_detail'),
    path('routes/<int:route_id>/approve/', views.approve_route, name='approve_route'),
    path('routes/<int:route_id>/reject/', views.reject_route, name='reject_route'),
    
    
    # Bus Management
    path('buses/pending/', views.admin_bus_approvals, name='admin_bus_approvals'),
    path('buses/approved/', views.admin_approved_buses, name='admin_approved_buses'),
    path('buses/<int:bus_id>/', views.admin_bus_detail, name='admin_bus_detail'), 
    path('buses/<int:bus_id>/approve/', views.approve_bus, name='approve_bus'),
    path('buses/<int:bus_id>/reject/', views.reject_bus, name='reject_bus'),
    
    # Owner Management
    path('owners/pending/', views.admin_owner_approvals, name='admin_owner_approvals'),
    path('owners/approved/', views.admin_approved_owners, name='admin_approved_owners'),
    path('owners/<int:owner_id>/', views.admin_owner_detail, name='admin_owner_detail'),
    path('owners/<int:operator_id>/approve/', views.approve_owner, name='approve_owner'),
    path('owners/<int:operator_id>/reject/', views.reject_owner, name='reject_owner'),

    path('complaints/', views.admin_complaints, name='admin_complaints'),
    path('complaints/<int:complaint_id>/', views.admin_complaint_detail, name='admin_complaint_detail'),
    path('concessions/', views.admin_concessions, name='admin_concessions'),
    path('concessions/<int:concession_id>/', views.admin_concession_detail, name='admin_concession_detail'),
]