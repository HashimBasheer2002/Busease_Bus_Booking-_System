from django.urls import path
from . import views

app_name = 'traveller'

urlpatterns = [
    path('dashboard/', views.dashboard, name='dashboard'),
    path('search/', views.search_buses, name='search'),
    path('bus/<int:bus_id>/', views.bus_detail, name='bus_detail'),
    path('profile/', views.view_profile, name='view_profile'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path('bookings/', views.my_bookings, name='my_bookings'),
    path('update-location/', views.update_location, name='update_location'),
    path('map-booking/', views.map_booking, name='map_booking'),
    path('find-buses-api/', views.find_buses_api, name='find_buses_api'),
    path('get-nearby-buses/', views.get_nearby_buses_api, name='get_nearby_buses'),
    path('seat-availability/', views.get_seat_availability, name='seat_availability'),

    path('complaints/', views.my_complaints, name='my_complaints'),
    path('complaints/file/', views.file_complaint, name='file_complaint'),
    path('complaints/<int:complaint_id>/', views.complaint_detail, name='complaint_detail'),
    path('complaints/<int:complaint_id>/cancel/', views.cancel_complaint, name='cancel_complaint'),
    
    # Concession Cards
    path('concessions/', views.concession_list, name='concession_list'),
    path('concessions/apply/', views.concession_apply, name='concession_apply'),
    path('concessions/<int:concession_id>/', views.concession_detail, name='concession_detail'),
    path('concessions/download/<int:app_id>/', views.download_card, name='download_card'),
    path('concessions/renew/<int:card_id>/', views.renew_concession, name='renew_concession'),
    path('concessions/history/<int:card_id>/', views.renewal_history, name='renewal_history'),

 # Bus Search and Booking
    path('search-buses/', views.search_buses, name='search_buses'),
    path('select-seats/<int:schedule_id>/', views.select_seats, name='select_seats'),
    path('book-seats/<int:schedule_id>/', views.book_seats, name='book_seats'),
    path('my-bookings/', views.my_bookings, name='my_bookings'),
    path('cancel-booking/<int:booking_id>/', views.cancel_booking, name='cancel_booking'),
    path('update-location/', views.update_location, name='update_location'),
    path('seat-availability/', views.get_seat_availability, name='seat_availability'),


    path('select-seats/<int:schedule_id>/', views.select_seats, name='select_seats'),
    path('book-seats/<int:schedule_id>/', views.book_seats, name='book_seats'),
    path('payment/', views.payment, name='payment'),
    path('process-payment/', views.process_payment, name='process_payment'),
    path('booking-confirmation/<int:booking_id>/', views.booking_confirmation, name='booking_confirmation'),



]