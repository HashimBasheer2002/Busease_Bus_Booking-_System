from django.urls import path
from . import views

urlpatterns = [
  
    # Registration
    path('add-route/', views.add_route, name='add_route'),
    path('routes/', views.route_list, name='route_list'),
    path('add-bus/', views.add_bus, name='add_bus'),
    path('route/<int:route_id>/', views.route_detail, name='route_detail'),
    
]
