from django.urls import path
from . import views

urlpatterns = [
    # Registration
    path('register/traveller/', views.register_traveller, name='register_traveller'),
    path('register/owner/', views.register_owner, name='register_owner'),
    path("",views.index,name="index"),
    path('traveller/edit-profile/', views.edit_profile, name='edit_profile'),
    path('traveller/view-profile/', views.view_profile, name='view_profile'),
    path('bus/<int:bus_id>/', views.bus_detail, name='bus_detail'),
    
   #login
   
    path('login/', views.custom_login, name='login'),

    # Dashboards
    
    path('dashboard/owner/', views.owner_dashboard, name='owner_dashboard'),
    path('logout/', views.custom_logout, name='logout'),
    path('pending/', views.pending_verification, name='pending'),
    path('add-schedule/', views.add_schedule, name='add_schedule'),
    path('schedule-management/', views.bus_schedule_management, name='bus_schedule_management'),
    path('buses-with-schedules/', views.buses_with_schedules, name='buses_with_schedules'),
    path('delete-schedule/<int:schedule_id>/', views.delete_schedule, name='delete_schedule'),
    path('get-schedule-details/<int:schedule_id>/', views.get_schedule_details, name='get_schedule_details'),
    path('buses-with-schedules/', views.buses_with_schedules, name='buses_with_schedules'),
    


    
    
]
