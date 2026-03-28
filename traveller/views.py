# traveller/views.py

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import models
from django.db.models import Q, Count, Sum
from django.core.paginator import Paginator
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from .models import Bus, Booking, Schedule
from traveller.models import Profile, Complaint, ConcessionCard, ConcessionRenewal, UserLocation
from .forms import ConcessionApplicationForm
from datetime import date, datetime, timedelta
import math
import random
import os
import json
import traceback
import qrcode
import io
from PIL import Image
from accounts.models import Bus , Route,Seat


# ==================== HELPER FUNCTIONS ====================

def calculate_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two coordinates in kilometers using Haversine formula"""
    R = 6371
    lat1_rad = math.radians(lat1)
    lon1_rad = math.radians(lon1)
    lat2_rad = math.radians(lat2)
    lon2_rad = math.radians(lon2)
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    a = math.sin(dlat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c


from datetime import date, timedelta
from .models import Bus, Booking


def get_available_buses_for_date(travel_date=None):
    """Helper function to get all available buses for a specific date"""

    if travel_date is None:
        travel_date = date.today() + timedelta(days=1)  # Default: tomorrow

    # ✅ Get only approved & active buses
    buses = Bus.objects.filter(
        verification_status='approved',
        is_active=True
    ).select_related('route', 'owner')

    available_buses = []

    for bus in buses:
        # ✅ FIX: use correct related_name
        schedules = bus.account_schedules.filter(is_active=True)

        if not schedules.exists():
            continue

        schedule = schedules.first()

        total_seats = bus.total_seats

        # ✅ FIX: correct booking filter (use schedule directly)
        booked_seats = Booking.objects.filter(
            schedule=schedule,
            travel_date=travel_date,
            status='confirmed'
        ).count()

        available_seats = total_seats - booked_seats

        if available_seats > 0:
            # ✅ attach dynamic attributes (safe for template use)
            bus.available_seats = available_seats
            bus.booked_seats = booked_seats
            bus.total_seats = total_seats

            bus.departure_time = schedule.departure_time.strftime('%I:%M %p')
            bus.arrival_time = schedule.arrival_time.strftime('%I:%M %p')
            bus.fare = float(schedule.fare)
            bus.schedule_id = schedule.id

            available_buses.append(bus)

    return available_buses

# ==================== DASHBOARD ====================
@login_required
def dashboard(request):
    """Traveller dashboard with nearby routes and location-based bus suggestions"""
    
    if request.user.role != 'traveller':
        messages.error(request, "Access denied. Traveller only area.")
        return redirect('login')

    profile, created = Profile.objects.get_or_create(user=request.user)

    # 📍 User location
    user_lat = float(request.session.get('user_lat', 10.8505))
    user_lng = float(request.session.get('user_lng', 76.2711))

    # 🛣️ Routes
    all_routes = Route.objects.filter(verification_status='approved')

    # 📍 Nearby routes (within 5km)
    nearby_routes = []
    for route in all_routes:
        if route.source_lat and route.source_lng:
            distance = calculate_distance(user_lat, user_lng, route.source_lat, route.source_lng)
            if distance <= 5:
                route.distance = round(distance, 2)
                nearby_routes.append(route)

    nearby_routes.sort(key=lambda x: x.distance)

    # 📅 Tomorrow
    tomorrow = date.today() + timedelta(days=1)

    # 🚌 Buses
    all_buses = Bus.objects.filter(
        verification_status='approved',
        is_active=True
    ).select_related('route', 'owner')

    available_buses = []

    for bus in all_buses:
        schedules = bus.account_schedules.filter(is_active=True)

        if not schedules.exists():
            continue

        total_seats = bus.total_seats
        booked_seats = Booking.objects.filter(
            schedule__bus=bus,
            travel_date=tomorrow,
            status='confirmed'
        ).count()

        available_seats = total_seats - booked_seats

        if available_seats <= 0:
            continue

        bus.available_seats = available_seats
        bus.booked_seats = booked_seats
        bus.total_seats = total_seats
        bus.tomorrow_schedules = schedules

        first_schedule = schedules.first()
        bus.departure_time = first_schedule.departure_time.strftime('%H:%M') if first_schedule else 'N/A'
        bus.fare = float(first_schedule.fare) if first_schedule else 0

        available_buses.append(bus)

    # 🔥 Popular routes
    thirty_days_ago = date.today() - timedelta(days=30)

    popular_route_ids = Booking.objects.filter(
        travel_date__gte=thirty_days_ago,
        status='confirmed'
    ).values_list('schedule__bus__route', flat=True).distinct()

    popular_routes = Route.objects.filter(
        id__in=popular_route_ids,
        verification_status='approved'
    ).order_by('-created_at')[:6]

    if not popular_routes:
        popular_routes = all_routes.order_by('-created_at')[:6]

    # 📘 Bookings
    upcoming_bookings = Booking.objects.filter(
        traveller=request.user,
        travel_date__gte=date.today(),
        status='confirmed'
    ).select_related('schedule__bus', 'schedule__bus__route', 'seat')[:5]

    total_bookings = Booking.objects.filter(traveller=request.user).count()

    # ✅ FIXED: Use 'fare' instead of 'total_amount'
    total_spent = Booking.objects.filter(
        traveller=request.user,
        status='confirmed'
    ).aggregate(total=Sum('fare'))['total'] or 0

    context = {
        'profile': profile,
        'total_routes': all_routes.count(),
        'total_buses': all_buses.count(),
        'total_bookings': total_bookings,
        'total_spent': total_spent,
        'popular_routes': popular_routes,
        'nearby_routes': nearby_routes[:6],
        'available_buses': available_buses,
        'available_buses_count': len(available_buses),
        'upcoming_bookings': upcoming_bookings,
        'user_lat': user_lat,
        'user_lng': user_lng,
        'today': date.today().isoformat(),
        'tomorrow': tomorrow.isoformat(),
    }

    return render(request, 'traveller/dashboard.html', context)


# ==================== BUS SEARCH ====================

def normalize(text):
    return text.strip().lower().replace(" ", "") if text else ""

# traveller/views.py

# traveller/views.py - Complete fixed search_buses

@login_required
def search_buses(request):
    """Search for buses by source and destination with stop matching"""
    if request.user.role != 'traveller':
        messages.error(request, "Access denied. Traveller only area.")
        return redirect('login')
    
    source = request.GET.get('source', '').strip()
    destination = request.GET.get('destination', '').strip()
    radius = request.GET.get('radius', '10')
    
    # Force to tomorrow only
    tomorrow = date.today() + timedelta(days=1)
    travel_date = tomorrow.isoformat()
    weekday = tomorrow.weekday()
    
    print("\n" + "="*50)
    print("SEARCH BUSES - ENHANCED")
    print("="*50)
    print(f"Searching: {source} → {destination}")
    print(f"Search radius: {radius} km")
    print(f"Travel date: {tomorrow} (Weekday: {weekday})")
    
    # Get all approved routes
    all_routes = Route.objects.filter(verification_status='approved')
    print(f"Total approved routes: {all_routes.count()}")
    
    # Find matching routes
    matched_routes = []
    source_norm = normalize(source)
    dest_norm = normalize(destination)
    
    for route in all_routes:
        match_score = 0
        match_info = {
            'route': route,
            'score': 0,
            'reason': []
        }
        
        # Check source/destination names
        if source_norm and source_norm in normalize(route.source_name):
            match_score += 40
            match_info['reason'].append(f"Source matches: {route.source_name}")
        
        if dest_norm and dest_norm in normalize(route.destination_name):
            match_score += 40
            match_info['reason'].append(f"Destination matches: {route.destination_name}")
        
        # Check stops
        if route.stops:
            for stop in route.stops:
                stop_name = normalize(stop.get('name', ''))
                if source_norm and source_norm in stop_name:
                    match_score += 20
                    match_info['reason'].append(f"Source matches stop: {stop.get('name')}")
                if dest_norm and dest_norm in stop_name:
                    match_score += 20
                    match_info['reason'].append(f"Destination matches stop: {stop.get('name')}")
        
        match_info['score'] = match_score
        
        if match_score >= 20:
            matched_routes.append(match_info)
    
    # Sort by score
    matched_routes.sort(key=lambda x: x['score'], reverse=True)
    print(f"Matched routes: {len(matched_routes)}")
    
    # Get buses from matched routes
    bus_list = []
    
    for match in matched_routes[:10]:
        route = match['route']
        buses = Bus.objects.filter(
            route=route,
            verification_status='approved',
            is_active=True
        ).select_related('route')
        
        for bus in buses:
            # ✅ FIXED: Use correct related_name
            schedules = bus.account_schedules.filter(is_active=True)
            
            if schedules.exists():
                for schedule in schedules:
                    # Check if schedule runs on this weekday
                    if schedule.days_of_week and weekday not in schedule.days_of_week:
                        continue
                    
                    total_seats = bus.total_seats
                    
                    # ✅ CRITICAL FIX: Use schedule object, NOT a string!
                    booked_seats = Booking.objects.filter(
                        schedule=schedule,  # ← This MUST be a Schedule object
                        travel_date=tomorrow,
                        status='confirmed'
                    ).count()
                    
                    available_seats = total_seats - booked_seats
                    
                    if available_seats > 0:
                        bus.available_seats = available_seats
                        bus.booked_seats = booked_seats
                        bus.total_seats = total_seats
                        bus.departure_time = schedule.departure_time.strftime('%I:%M %p')
                        bus.arrival_time = schedule.arrival_time.strftime('%I:%M %p')
                        bus.fare = float(schedule.fare)
                        bus.schedule_id = schedule.id
                        bus.match_score = match['score']
                        bus.match_reason = match['reason']
                        bus.stops_preview = route.stops[:3] if route.stops else []
                        bus_list.append(bus)
    
    print(f"Total buses found: {len(bus_list)}")
    
    # Pagination
    paginator = Paginator(bus_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Get distinct sources and destinations for suggestions
    all_sources = Route.objects.filter(
        verification_status='approved'
    ).values_list('source_name', flat=True).distinct().order_by('source_name')
    
    all_destinations = Route.objects.filter(
        verification_status='approved'
    ).values_list('destination_name', flat=True).distinct().order_by('destination_name')
    
    context = {
        'buses': page_obj,
        'page_obj': page_obj,
        'source': source,
        'destination': destination,
        'radius': radius,
        'travel_date': travel_date,
        'all_sources': list(all_sources),
        'all_destinations': list(all_destinations),
        'total_results': len(bus_list),
        'today': date.today().isoformat(),
        'tomorrow': tomorrow.isoformat(),
    }
    return render(request, 'traveller/search.html', context)

# traveller/views.py

@login_required
def bus_detail(request, bus_id):
    """View detailed information about a specific bus"""
    if request.user.role != 'traveller':
        return redirect('login')
    
    tomorrow = date.today() + timedelta(days=1)
    travel_date = tomorrow.isoformat()
    
    bus = get_object_or_404(
        Bus.objects.select_related('route', 'owner'),
        id=bus_id, verification_status='approved', is_active=True
    )
    
    # ✅ FIXED: Use correct related_name 'account_schedules' instead of 'schedule_set'
    schedules = bus.account_schedules.filter(is_active=True).order_by('departure_time')
    travel_date_obj = tomorrow
    
    for schedule in schedules:
        booked_seats = Booking.objects.filter(
            schedule=schedule, travel_date=travel_date_obj, status='confirmed'
        ).count()
        schedule.available_seats = bus.total_seats - booked_seats
        schedule.is_available = schedule.available_seats > 0
        schedule.fare_display = float(schedule.fare)
    
    context = {
        'bus': bus,
        'schedules': schedules,
        'travel_date': travel_date,
        'today': date.today().isoformat(),
        'tomorrow': tomorrow.isoformat(),
    }
    return render(request, 'traveller/bus_detail.html', context)


@login_required
def select_seats(request, schedule_id):
    """Select seats for a specific bus schedule (theatre-style layout)"""
    
    print(f"\n" + "="*50)
    print(f"SELECT SEATS VIEW CALLED")
    print(f"Schedule ID: {schedule_id}")
    print("="*50)
    
    if request.user.role != 'traveller':
        messages.error(request, "Access denied. Traveller only area.")
        return redirect('login')
    
    # ✅ Better error handling with detailed logging
    try:
        schedule = Schedule.objects.get(id=schedule_id, is_active=True)
        print(f"✅ Schedule found: ID={schedule.id}")
        print(f"   Bus: {schedule.bus.bus_name}")
        print(f"   Departure: {schedule.departure_time}")
        print(f"   Active: {schedule.is_active}")
    except Schedule.DoesNotExist:
        print(f"❌ Schedule with ID {schedule_id} not found or not active")
        
        # Check if schedule exists at all
        schedule_exists = Schedule.objects.filter(id=schedule_id).exists()
        if schedule_exists:
            schedule_obj = Schedule.objects.get(id=schedule_id)
            print(f"   Schedule exists but is_active={schedule_obj.is_active}")
            messages.error(request, f"This schedule is no longer active. Please select another bus.")
        else:
            print(f"   Schedule ID {schedule_id} does not exist in database")
            messages.error(request, f"Schedule not found. Please try searching again.")
        
        return redirect('traveller:search')
    
    tomorrow = date.today() + timedelta(days=1)
    travel_date = tomorrow
    travel_date_str = travel_date.isoformat()
    
    print(f"Travel date: {travel_date_str}")
    
    # Get all seats for this bus
    all_seats = schedule.bus.seats.all().order_by('seat_number')
    print(f"Total seats for bus: {all_seats.count()}")
    
    if not all_seats.exists():
        messages.warning(request, "No seats configured for this bus yet.")
        return redirect('traveller:search')
    
    # Get already booked seats for tomorrow
    booked_seats = Booking.objects.filter(
        schedule=schedule,
        travel_date=travel_date,
        status='confirmed'
    ).values_list('seat_id', flat=True)
    
    print(f"Booked seats for {travel_date}: {len(booked_seats)}")
    
    # Create theatre-style seat layout (4 seats per row, aisle in middle)
    seat_layout = []
    seat_rows = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J']
    seats_per_row = 4
    
    for row in seat_rows:
        row_seats = []
        for i in range(1, seats_per_row + 1):
            seat_num = f"{row}{i}"
            seat = all_seats.filter(seat_number=seat_num).first()
            
            if seat:
                is_booked = seat.id in booked_seats
                seat_data = {
                    'id': seat.id,
                    'number': seat_num,
                    'type': getattr(seat, 'seat_type', 'Standard'),
                    'is_available': not is_booked,
                    'is_booked': is_booked,
                    'row': row,
                    'col': i,
                    'is_aisle': (i == 2 or i == 3),
                }
                row_seats.append(seat_data)
        
        if row_seats:
            seat_layout.append(row_seats)
    
    total_seats = len(all_seats)
    booked_count = len(booked_seats)
    available_count = total_seats - booked_count
    
    print(f"Seat layout created: {len(seat_layout)} rows")
    print(f"Available seats: {available_count}")
    
    context = {
        'schedule': schedule,
        'bus': schedule.bus,
        'seat_layout': seat_layout,
        'travel_date': travel_date_str,
        'fare': float(schedule.fare),
        'total_seats': total_seats,
        'booked_count': booked_count,
        'available_count': available_count,
        'bus_front': True,
    }
    
    return render(request, 'traveller/select_seats.html', context)


@login_required
def book_seats(request, schedule_id):
    """Book selected seats and proceed to payment"""
    
    print(f"\n" + "="*50)
    print(f"BOOK SEATS VIEW CALLED")
    print(f"Schedule ID: {schedule_id}")
    print(f"Method: {request.method}")
    print("="*50)
    
    if request.user.role != 'traveller':
        messages.error(request, "Access denied. Traveller only area.")
        return redirect('login')
    
    if request.method != 'POST':
        messages.error(request, "Invalid request method. Please submit the form.")
        return redirect('traveller:select_seats', schedule_id=schedule_id)
    
    print(f"POST data: {request.POST}")
    
    # Get schedule with error handling
    try:
        schedule = Schedule.objects.get(id=schedule_id, is_active=True)
        print(f"✅ Schedule found: ID={schedule.id}, Bus={schedule.bus.bus_name}")
    except Schedule.DoesNotExist:
        print(f"❌ Schedule with ID {schedule_id} not found or not active")
        messages.error(request, f"Schedule not found or not active. Please try again.")
        return redirect('traveller:search')
    
    # Get selected seat IDs from POST data
    selected_seats_param = request.POST.get('selected_seats', '')
    print(f"Selected seats param: '{selected_seats_param}'")
    
    if not selected_seats_param:
        messages.error(request, "Please select at least one seat.")
        return redirect('traveller:select_seats', schedule_id=schedule_id)
    
    # Parse seat IDs (they come as comma-separated string)
    try:
        selected_seat_ids = [int(id.strip()) for id in selected_seats_param.split(',') if id.strip()]
        print(f"Parsed seat IDs: {selected_seat_ids}")
    except ValueError as e:
        print(f"Error parsing seat IDs: {e}")
        messages.error(request, "Invalid seat selection. Please try again.")
        return redirect('traveller:select_seats', schedule_id=schedule_id)
    
    if not selected_seat_ids:
        messages.error(request, "Please select at least one seat.")
        return redirect('traveller:select_seats', schedule_id=schedule_id)
    
    tomorrow = date.today() + timedelta(days=1)
    travel_date_obj = tomorrow
    
    # Check if seats are still available
    booked_seats = Booking.objects.filter(
        schedule=schedule,
        travel_date=travel_date_obj,
        status='confirmed'
    ).values_list('seat_id', flat=True)
    
    print(f"Booked seats for {travel_date_obj}: {list(booked_seats)}")
    
    unavailable_seats = []
    available_seats = []
    seat_numbers_list = []
    
    for seat_id in selected_seat_ids:
        try:
            seat = Seat.objects.get(id=seat_id)
            print(f"Checking seat {seat.seat_number} (ID: {seat.id})")
            if seat.id in booked_seats:
                unavailable_seats.append(seat.seat_number)
                print(f"❌ Seat {seat.seat_number} is already booked")
            else:
                available_seats.append(seat)
                seat_numbers_list.append(seat.seat_number)
                print(f"✅ Seat {seat.seat_number} is available")
        except Seat.DoesNotExist:
            print(f"⚠️ Seat with ID {seat_id} not found")
            pass
    
    if unavailable_seats:
        messages.error(request, f"Seats {', '.join(unavailable_seats)} are no longer available. Please select again.")
        return redirect('traveller:select_seats', schedule_id=schedule_id)
    
    if not available_seats:
        messages.error(request, "No valid seats selected.")
        return redirect('traveller:select_seats', schedule_id=schedule_id)
    
    # Calculate total amount
    total_amount = float(schedule.fare) * len(available_seats)
    
    # Store selected seats in session for payment
    request.session['booking_data'] = {
        'schedule_id': schedule.id,
        'seat_ids': [seat.id for seat in available_seats],
        'seat_numbers': seat_numbers_list,
        'total_passengers': len(available_seats),
        'total_amount': total_amount,
        'travel_date': travel_date_obj.isoformat(),
        'fare': float(schedule.fare),
    }
    
    print(f"✅ Booking data saved to session")
    print(f"   Seat numbers: {seat_numbers_list}")
    print(f"   Total amount: ₹{total_amount}")
    print(f"   Redirecting to payment page...")
    
    # Redirect to payment page
    return redirect('traveller:payment')


# traveller/views.py




@login_required
def payment(request):
    """Payment page for booking"""
    
    if request.user.role != 'traveller':
        return redirect('login')
    
    # Get booking data from session
    booking_data = request.session.get('booking_data')
    
    if not booking_data:
        messages.error(request, "No booking data found. Please select seats again.")
        return redirect('traveller:search')
    
    schedule = get_object_or_404(Schedule, id=booking_data['schedule_id'])
    bus = schedule.bus
    
    context = {
        'schedule': schedule,
        'bus': bus,
        'seat_numbers': booking_data['seat_numbers'],
        'total_passengers': booking_data['total_passengers'],
        'total_amount': booking_data['total_amount'],
        'travel_date': booking_data['travel_date'],
    }
    
    return render(request, 'traveller/payment.html', context)


@login_required
def process_payment(request):
    """Process payment and create booking"""
    
    if request.user.role != 'traveller':
        return JsonResponse({'error': 'Unauthorized'}, status=401)
    
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request'}, status=400)
    
    booking_data = request.session.get('booking_data')
    
    if not booking_data:
        return JsonResponse({'error': 'No booking data found'}, status=400)
    
    payment_method = request.POST.get('payment_method')
    
    if not payment_method:
        return JsonResponse({'error': 'Please select payment method'}, status=400)
    
    try:
        schedule = Schedule.objects.get(id=booking_data['schedule_id'])
        travel_date = date.fromisoformat(booking_data['travel_date'])
        
        # Create booking
        booking = Booking.objects.create(
            traveller=request.user,
            schedule=schedule,
            travel_date=travel_date,
            seat_numbers=booking_data['seat_numbers'],
            total_passengers=booking_data['total_passengers'],
            fare=schedule.fare,
            total_amount=booking_data['total_amount'],
            payment_status='completed' if payment_method != 'cash' else 'pending',
            status='confirmed' if payment_method != 'cash' else 'pending'
        )
        
        # Clear session data
        del request.session['booking_data']
        
        # Send notification
        from notifications.manager import NotificationManager
        NotificationManager.notify_traveller_booking_confirmed(request.user, booking)
        NotificationManager.notify_owner_booking_received(schedule.bus.owner, booking)
        
        messages.success(request, f"Booking confirmed! Your booking ID is #{booking.id}")
        
        return JsonResponse({
            'success': True,
            'booking_id': booking.id,
            'redirect_url': f'/traveller/booking-confirmation/{booking.id}/'
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def booking_confirmation(request, booking_id):
    """Booking confirmation page"""
    
    if request.user.role != 'traveller':
        return redirect('login')
    
    booking = get_object_or_404(Booking, id=booking_id, traveller=request.user)
    
    return render(request, 'traveller/booking_confirmation.html', {'booking': booking})

# ==================== LOCATION UPDATE ====================

@login_required
def update_location(request):
    """Update user's current location"""
    
    if request.method == 'POST':
        lat = request.POST.get('lat')
        lng = request.POST.get('lng')
        
        if lat and lng:
            lat = float(lat)
            lng = float(lng)
            
            UserLocation.objects.update_or_create(
                user=request.user,
                defaults={
                    'latitude': lat,
                    'longitude': lng
                }
            )
            
            request.session['user_lat'] = lat
            request.session['user_lng'] = lng
            
            nearby_routes = Route.objects.filter(
                source_lat__range=[lat-0.5, lat+0.5],
                source_lng__range=[lng-0.5, lng+0.5],
                verification_status='approved'
            )
            
            nearby_buses = Bus.objects.filter(
                route__in=nearby_routes,
                is_active=True,
                verification_status='approved'
            ).count()
            
            return JsonResponse({
                'status': 'success',
                'nearby_buses': nearby_buses,
                'lat': lat,
                'lng': lng
            })
    
    return JsonResponse({'status': 'error'}, status=400)

from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from datetime import date, timedelta
from accounts.models import Route, Bus, RouteStop
from .models import Booking
from math import radians, sin, cos, sqrt, atan2


def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371  # km
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))
    return R * c


@login_required
def get_nearby_buses_api(request):
    """API to get buses near user's location (source + stops)"""

    lat = request.GET.get('lat')
    lng = request.GET.get('lng')

    if not lat or not lng:
        return JsonResponse({'error': 'Location required'}, status=400)

    lat = float(lat)
    lng = float(lng)

    tomorrow = date.today() + timedelta(days=1)

    nearby_routes = set()

    # 1. MATCH ROUTE SOURCE
    routes = Route.objects.filter(verification_status='approved')

    for route in routes:
        distance = calculate_distance(lat, lng, route.source_lat, route.source_lng)

        if distance <= 10:
            nearby_routes.add(route)

    # 2. MATCH ROUTE STOPS
    route_stops = RouteStop.objects.select_related('route', 'stop')

    for rs in route_stops:
        stop = rs.stop
        route = rs.route
        distance = calculate_distance(lat, lng, stop.latitude, stop.longitude)

        if distance <= 10:
            nearby_routes.add(route)

    # 3. GET BUSES
    buses = Bus.objects.filter(
        route__in=nearby_routes,
        verification_status='approved',
        is_active=True
    ).select_related('route')

    bus_data = []

    for bus in buses:
        # ✅ FIXED: Use account_schedules instead of schedule_set
        schedules = bus.account_schedules.filter(is_active=True)

        if not schedules.exists():
            continue

        total_seats = bus.total_seats

        # ✅ FIXED: Use schedule object directly
        booked_seats = 0
        for schedule in schedules:
            booked = Booking.objects.filter(
                schedule=schedule,
                travel_date=tomorrow,
                status='confirmed'
            ).count()
            booked_seats += booked

        available_seats = total_seats - booked_seats

        if available_seats > 0:
            schedule = schedules.first()

            distance = calculate_distance(
                lat, lng,
                bus.route.source_lat,
                bus.route.source_lng
            )

            bus_data.append({
                'id': bus.id,
                'schedule_id': schedule.id,
                'name': bus.bus_name,
                'number': bus.bus_number,
                'type': bus.bus_type,
                'source': bus.route.source_name,
                'destination': bus.route.destination_name,
                'departure': schedule.departure_time.strftime('%I:%M %p'),
                'fare': float(schedule.fare),
                'available_seats': available_seats,
                'total_seats': total_seats,
                'distance': round(distance, 2)
            })

    return JsonResponse({
        'success': True,
        'count': len(bus_data),
        'buses': bus_data
    })

# ==================== MAP BOOKING ====================

# traveller/views.py - Only replace this function

from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from datetime import date, timedelta
from accounts.models import Route, RouteStop
from traveller.models import UserLocation  # adjust if needed


@login_required
def map_booking(request):
    """Map-based bus booking interface"""

    if request.user.role != 'traveller':
        return redirect('login')

    # =========================
    # USER LOCATION
    # =========================
    user_location = UserLocation.objects.filter(user=request.user).first()

    user_lat = request.session.get('user_lat', 10.8505)
    user_lng = request.session.get('user_lng', 76.2711)

    if user_location:
        user_lat = user_location.latitude
        user_lng = user_location.longitude

    # =========================
    # APPROVED ROUTES
    # =========================
    approved_routes = Route.objects.filter(verification_status='approved')

    # =========================
    # SOURCE & DESTINATION
    # =========================
    all_sources = list(
        approved_routes.values_list('source_name', flat=True)
        .distinct()
        .order_by('source_name')
    )

    all_destinations = list(
        approved_routes.values_list('destination_name', flat=True)
        .distinct()
        .order_by('destination_name')
    )

    # =========================
    # 🔥 STOPS (FIXED - FROM RouteStop)
    # =========================
    all_stops = list(
        RouteStop.objects.select_related('stop')
        .values_list('stop__name', flat=True)
        .distinct()
    )

    context = {
        'today': date.today().isoformat(),
        'tomorrow': (date.today() + timedelta(days=1)).isoformat(),
        'user_lat': user_lat,
        'user_lng': user_lng,
        'all_sources': all_sources,
        'all_destinations': all_destinations,
        'all_stops': all_stops,
    }

    return render(request, 'traveller/map_booking.html', context)

# traveller/views.py - Only replace this function



# traveller/views.py - COMPLETE FIXED VERSION

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import models
from django.db.models import Q, Count, Sum
from django.core.paginator import Paginator
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from datetime import date, datetime, timedelta
import math
import random
import os
import json
import traceback
from accounts.models import Bus, Route, Seat,RouteStop
from traveller.models import Profile, Complaint, ConcessionCard, ConcessionRenewal, UserLocation, Booking
from .forms import ConcessionApplicationForm
from .models import Schedule


def normalize(text):
    """Normalize text for comparison"""
    if text is None:
        return ''
    return str(text).strip().lower().replace(" ", "")


# traveller/views.py - Fixed find_buses_api

@login_required
def find_buses_api(request):
    """API to find buses between source and destination"""

    if request.user.role != 'traveller':
        return JsonResponse({'error': 'Unauthorized'}, status=401)

    try:
        source = request.GET.get('source', '').strip()
        destination = request.GET.get('destination', '').strip()

        source_clean = normalize(source)
        destination_clean = normalize(destination)

        print(f"\n" + "="*60)
        print(f"🔍 SEARCH BUSES API")
        print(f"Source: {source} → Destination: {destination}")
        print("="*60)

        tomorrow = date.today() + timedelta(days=1)
        weekday = tomorrow.weekday()
        print(f"Travel date: {tomorrow} (Weekday: {weekday})")

        buses_found = []

        # Get all approved routes
        routes = Route.objects.filter(verification_status='approved').select_related()

        print(f"✅ Approved routes found: {routes.count()}")

        for route in routes:
            source_match = False
            dest_match = False
            match_reasons = []

            route_source = normalize(route.source_name)
            route_dest = normalize(route.destination_name)

            # Direct match
            if source_clean and (source_clean in route_source or route_source in source_clean):
                source_match = True
                match_reasons.append(f"Source matches: {route.source_name}")
                print(f"  ✓ Source match: {route.source_name}")

            if destination_clean and (destination_clean in route_dest or route_dest in destination_clean):
                dest_match = True
                match_reasons.append(f"Destination matches: {route.destination_name}")
                print(f"  ✓ Destination match: {route.destination_name}")

            # DB Stops matching
            stops = RouteStop.objects.filter(route=route).select_related('stop')
            stop_list = []
            
            for rs in stops:
                stop_name = normalize(rs.stop.name)
                stop_list.append({
                    'name': rs.stop.name,
                    'latitude': rs.stop.latitude,
                    'longitude': rs.stop.longitude
                })

                if source_clean and (source_clean in stop_name or stop_name in source_clean):
                    source_match = True
                    reason = f"Source via stop: {rs.stop.name}"
                    if reason not in match_reasons:
                        match_reasons.append(reason)
                    print(f"  ✓ Source via stop: {rs.stop.name}")

                if destination_clean and (destination_clean in stop_name or stop_name in destination_clean):
                    dest_match = True
                    reason = f"Destination via stop: {rs.stop.name}"
                    if reason not in match_reasons:
                        match_reasons.append(reason)
                    print(f"  ✓ Destination via stop: {rs.stop.name}")

            if not (source_match and dest_match):
                continue

            print(f"  🚌 Route matched: {route.source_name} → {route.destination_name}")

            # Get buses for this route
            buses = Bus.objects.filter(
                route=route,
                verification_status='approved',
                is_active=True
            ).select_related('route')

            print(f"     Buses on this route: {buses.count()}")

            for bus in buses:
                # ✅ Use correct related_name
                schedules = bus.account_schedules.filter(is_active=True)
                
                print(f"     Checking bus: {bus.bus_name} (Schedules: {schedules.count()})")

                for schedule in schedules:
                    # Check if schedule runs on this weekday
                    if schedule.days_of_week and weekday not in schedule.days_of_week:
                        continue

                    # ✅ CRITICAL: Get bookings using schedule object
                    # This is where the error was happening - make sure schedule is an object
                    bookings_count = Booking.objects.filter(
                        schedule=schedule,  # ← This MUST be a Schedule object
                        travel_date=tomorrow,
                        status='confirmed'
                    ).count()
                    
                    available_seats = bus.total_seats - bookings_count

                    print(f"       Schedule {schedule.id}: {schedule.departure_time} - Booked: {bookings_count}, Available: {available_seats}")

                    if available_seats <= 0:
                        continue

                    # Build route path
                    route_path = []
                    if route.route_path:
                        route_path = route.route_path
                    elif (route.source_lat and route.source_lng and 
                          route.destination_lat and route.destination_lng):
                        route_path = [
                            [float(route.source_lat), float(route.source_lng)],
                            [float(route.destination_lat), float(route.destination_lng)]
                        ]

                    buses_found.append({
                        'id': bus.id,
                        'schedule_id': schedule.id,  # ← Integer ID
                        'name': bus.bus_name,
                        'number': bus.bus_number,
                        'type': bus.bus_type,
                        'route': f"{route.source_name} → {route.destination_name}",
                        'source': route.source_name,
                        'destination': route.destination_name,
                        'source_lat': float(route.source_lat) if route.source_lat else None,
                        'source_lng': float(route.source_lng) if route.source_lng else None,
                        'dest_lat': float(route.destination_lat) if route.destination_lat else None,
                        'dest_lng': float(route.destination_lng) if route.destination_lng else None,
                        'departure': schedule.departure_time.strftime("%I:%M %p"),
                        'arrival': schedule.arrival_time.strftime("%I:%M %p"),
                        'fare': float(schedule.fare),
                        'available_seats': available_seats,
                        'total_seats': bus.total_seats,
                        'route_path': route_path,
                        'stops': stop_list,
                        'match_reasons': match_reasons,
                        'match_score': len(match_reasons) * 20
                    })
                    print(f"       ✅ Added to results")

        # Sort by match score
        buses_found.sort(key=lambda x: x['match_score'], reverse=True)

        print("\n" + "="*60)
        print(f"📊 SEARCH SUMMARY")
        print(f"   ✅ FOUND: {len(buses_found)} buses")
        print("="*60)

        return JsonResponse({
            'success': True,
            'count': len(buses_found),
            'buses': buses_found
        })

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        
        return JsonResponse({
            'success': False,
            'error': str(e),
            'buses': []
        }, status=500)

# traveller/views.py - Fixed select_seats

@login_required
def select_seats(request, schedule_id):
    """Select seats for a specific bus schedule (theatre-style layout)"""
    
    print(f"\n" + "="*50)
    print(f"SELECT SEATS VIEW CALLED")
    print(f"Schedule ID: {schedule_id}")
    print("="*50)
    
    if request.user.role != 'traveller':
        messages.error(request, "Access denied. Traveller only area.")
        return redirect('login')
    
    try:
        # ✅ Convert to integer if string is passed
        schedule_id = int(schedule_id)
        schedule = Schedule.objects.get(id=schedule_id, is_active=True)
        print(f"✅ Schedule found: ID={schedule.id}, Bus={schedule.bus.bus_name}")
    except (ValueError, TypeError):
        print(f"❌ Invalid schedule ID: {schedule_id}")
        messages.error(request, "Invalid schedule ID.")
        return redirect('traveller:search')
    except Schedule.DoesNotExist:
        print(f"❌ Schedule with ID {schedule_id} not found or not active")
        messages.error(request, f"Schedule not found. Please try again.")
        return redirect('traveller:search')
    
    tomorrow = date.today() + timedelta(days=1)
    travel_date = tomorrow
    travel_date_str = travel_date.isoformat()
    
    # Get all seats for this bus
    all_seats = schedule.bus.seats.all().order_by('seat_number')
    print(f"Total seats for bus: {all_seats.count()}")
    
    if not all_seats.exists():
        messages.warning(request, "No seats configured for this bus yet.")
        return redirect('traveller:search')
    
    # Get already booked seats for tomorrow
    booked_seats = Booking.objects.filter(
        schedule=schedule,
        travel_date=travel_date,
        status='confirmed'
    ).values_list('seat_id', flat=True)
    print(f"Booked seats for {travel_date}: {len(booked_seats)}")
    
    # Create theatre-style seat layout (4 seats per row, aisle in middle)
    seat_layout = []
    seat_rows = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J']
    seats_per_row = 4
    
    for row in seat_rows:
        row_seats = []
        for i in range(1, seats_per_row + 1):
            seat_num = f"{row}{i}"
            seat = all_seats.filter(seat_number=seat_num).first()
            
            if seat:
                is_booked = seat.id in booked_seats
                seat_data = {
                    'id': seat.id,
                    'number': seat_num,
                    'type': getattr(seat, 'seat_type', 'Standard'),
                    'is_available': not is_booked,
                    'is_booked': is_booked,
                    'row': row,
                    'col': i,
                    'is_aisle': (i == 2 or i == 3),
                }
                row_seats.append(seat_data)
        
        if row_seats:
            seat_layout.append(row_seats)
    
    total_seats = len(all_seats)
    booked_count = len(booked_seats)
    available_count = total_seats - booked_count
    
    print(f"Seat layout created: {len(seat_layout)} rows")
    print(f"Available seats: {available_count}")
    
    context = {
        'schedule': schedule,
        'bus': schedule.bus,
        'seat_layout': seat_layout,
        'travel_date': travel_date_str,
        'fare': float(schedule.fare),
        'total_seats': total_seats,
        'booked_count': booked_count,
        'available_count': available_count,
        'bus_front': True,
    }
    
    return render(request, 'traveller/select_seats.html', context)

@login_required
def my_bookings(request):
    """View all user bookings"""
    
    if request.user.role != 'traveller':
        return redirect('login')
    
    bookings = Booking.objects.filter(
        traveller=request.user
    ).select_related('schedule__bus', 'schedule__bus__route').order_by('-booking_date')
    
    today = date.today()
    upcoming = bookings.filter(travel_date__gte=today, status='confirmed')
    past = bookings.filter(travel_date__lt=today) | bookings.filter(status='cancelled')
    
    # ✅ FIXED: Calculate total spent using fare * total_passengers
    total_spent = 0
    confirmed_bookings = bookings.filter(status='confirmed')
    for booking in confirmed_bookings:
        # Calculate total amount for this booking
        booking_total = float(booking.fare) * booking.total_passengers
        total_spent += booking_total
        
        # Optional: Add a property to booking object for template display
        booking.total_amount_display = booking_total
    
    context = {
        'upcoming_bookings': upcoming,
        'past_bookings': past,
        'total_bookings': bookings.count(),
        'total_spent': total_spent,
    }
    return render(request, 'traveller/my_bookings.html', context)


@login_required
def cancel_booking(request, booking_id):
    """Cancel a booking"""
    
    if request.user.role != 'traveller':
        return redirect('login')
    
    booking = get_object_or_404(Booking, id=booking_id, traveller=request.user)
    
    if booking.travel_date < date.today():
        messages.error(request, "Cannot cancel past bookings")
        return redirect('traveller:my_bookings')
    
    if booking.status == 'cancelled':
        messages.warning(request, "This booking is already cancelled")
        return redirect('traveller:my_bookings')
    
    if request.method == 'POST':
        booking.status = 'cancelled'
        booking.save()
        messages.success(request, f"Booking for seat {booking.seat.seat_number} cancelled successfully")
        return redirect('traveller:my_bookings')
    
    context = {'booking': booking}
    return render(request, 'traveller/cancel_booking.html', context)


@login_required
def get_seat_availability(request):
    """API to get real-time seat availability"""

    schedule_id = request.GET.get('schedule_id')

    if not schedule_id:
        return JsonResponse({'success': False, 'error': 'Schedule ID required'}, status=400)

    try:
        schedule = get_object_or_404(Schedule, id=schedule_id)
        tomorrow = date.today() + timedelta(days=1)

        # ✅ Get booked seats
        booked_seats = list(
            Booking.objects.filter(
                schedule=schedule,
                travel_date=tomorrow,
                status='confirmed'
            ).values_list('seat__seat_number', flat=True)
        )

        # ✅ Get total seats (safe handling)
        if hasattr(schedule.bus, 'seats'):
            all_seats = list(
                schedule.bus.seats.values_list('seat_number', flat=True)
            )
        else:
            # fallback if seat model not defined
            all_seats = list(range(1, schedule.bus.total_seats + 1))

        total_seats = len(all_seats)
        available_seats = total_seats - len(booked_seats)

        return JsonResponse({
            'success': True,
            'schedule_id': schedule.id,
            'bus_name': schedule.bus.bus_name,
            'total_seats': total_seats,
            'available_seats': available_seats,
            'booked_seats': booked_seats
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# ==================== PROFILE, COMPLAINTS, CONCESSIONS ====================
# [Keep all your existing profile, complaint, and concession functions here]
# They remain unchanged from your original code
# ==================== PROFILE MANAGEMENT ====================

@login_required
def view_profile(request):
    """View traveller profile"""
    if request.user.role != 'traveller':
        return redirect('login')
    profile, created = Profile.objects.get_or_create(user=request.user)
    return render(request, 'traveller/profile.html', {'user': request.user, 'profile': profile})


@login_required
def edit_profile(request):
    """Edit traveller profile"""
    if request.user.role != 'traveller':
        return redirect('login')
    
    profile, created = Profile.objects.get_or_create(user=request.user)
    
    if request.method == 'POST':
        request.user.first_name = request.POST.get('first_name', request.user.first_name)
        request.user.last_name = request.POST.get('last_name', request.user.last_name)
        request.user.email = request.POST.get('email', request.user.email)
        request.user.save()
        
        profile.phone = request.POST.get('phone', profile.phone)
        profile.occupation = request.POST.get('occupation', profile.occupation)
        profile.bio = request.POST.get('bio', profile.bio)
        
        if 'photo' in request.FILES:
            if profile.photo:
                profile.photo.delete()
            profile.photo = request.FILES['photo']
        
        if request.POST.get('remove_photo') == 'on':
            if profile.photo:
                profile.photo.delete()
                profile.photo = None
        
        profile.save()
        messages.success(request, "Profile updated successfully!")
        return redirect('traveller:view_profile')
    
    return render(request, 'traveller/edit_profile.html', {'user': request.user, 'profile': profile})


# ==================== COMPLAINTS ====================

@login_required
def file_complaint(request):
    """File a new complaint with photo/video evidence"""
    if request.user.role != 'traveller':
        return redirect('login')
    
    bookings = Booking.objects.filter(traveller=request.user).select_related('schedule__bus__route').order_by('-travel_date')
    
    if request.method == 'POST':
        complaint = Complaint()
        complaint.traveller = request.user
        complaint.complaint_type = request.POST.get('complaint_type')
        complaint.subject = request.POST.get('subject')
        complaint.description = request.POST.get('description')
        
        booking_id = request.POST.get('booking')
        if booking_id:
            try:
                booking = Booking.objects.get(id=booking_id, traveller=request.user)
                complaint.booking = booking
                complaint.bus = booking.schedule.bus
                complaint.bus_number = booking.schedule.bus.bus_number
                complaint.travel_date = booking.travel_date
                complaint.route_details = f"{booking.schedule.bus.route.source_name} → {booking.schedule.bus.route.destination_name}"
            except Booking.DoesNotExist:
                messages.error(request, "Selected booking not found.")
                return render(request, 'traveller/file_complaint.html', {
                    'bookings': bookings, 'complaint_types': Complaint.COMPLAINT_TYPES, 'today': date.today(),
                })
        else:
            complaint.bus_number = request.POST.get('bus_number', '')
            travel_date_str = request.POST.get('travel_date')
            if travel_date_str:
                try:
                    complaint.travel_date = datetime.strptime(travel_date_str, '%Y-%m-%d').date()
                except ValueError:
                    pass
            complaint.route_details = request.POST.get('route_details', '')
        
        if 'photo_1' in request.FILES:
            complaint.photo_1 = request.FILES['photo_1']
        if 'photo_2' in request.FILES:
            complaint.photo_2 = request.FILES['photo_2']
        if 'photo_3' in request.FILES:
            complaint.photo_3 = request.FILES['photo_3']
        
        if 'video' in request.FILES:
            video_file = request.FILES['video']
            if video_file.size > 50 * 1024 * 1024:
                messages.error(request, "Video file too large. Maximum size is 50MB.")
                return render(request, 'traveller/file_complaint.html', {
                    'bookings': bookings, 'complaint_types': Complaint.COMPLAINT_TYPES, 'today': date.today(),
                })
            complaint.video = video_file
        
        try:
            complaint.save()
            messages.success(request, "Your complaint has been filed successfully.")
            return redirect('traveller:my_complaints')
        except Exception as e:
            messages.error(request, f"Error filing complaint: {str(e)}")
            return render(request, 'traveller/file_complaint.html', {
                'bookings': bookings, 'complaint_types': Complaint.COMPLAINT_TYPES, 'today': date.today(),
            })
    
    return render(request, 'traveller/file_complaint.html', {
        'bookings': bookings, 'complaint_types': Complaint.COMPLAINT_TYPES, 'today': date.today().isoformat(),
    })


@login_required
def my_complaints(request):
    """View all complaints filed by the traveller"""
    if request.user.role != 'traveller':
        return redirect('login')
    
    complaints = Complaint.objects.filter(traveller=request.user).order_by('-created_at')
    status_filter = request.GET.get('status', '')
    if status_filter:
        complaints = complaints.filter(status=status_filter)
    
    return render(request, 'traveller/my_complaints.html', {
        'complaints': complaints,
        'total': complaints.count(),
        'pending': complaints.filter(status='pending').count(),
        'in_progress': complaints.filter(status='in_progress').count(),
        'resolved': complaints.filter(status='resolved').count(),
        'status_filter': status_filter,
    })


@login_required
def complaint_detail(request, complaint_id):
    """View details of a specific complaint"""
    if request.user.role != 'traveller':
        return redirect('login')
    
    complaint = get_object_or_404(Complaint, id=complaint_id, traveller=request.user)
    return render(request, 'traveller/complaint_detail.html', {'complaint': complaint})


@login_required
def cancel_complaint(request, complaint_id):
    """Cancel a pending complaint"""
    if request.user.role != 'traveller':
        return redirect('login')
    
    complaint = get_object_or_404(Complaint, id=complaint_id, traveller=request.user, status='pending')
    
    if request.method == 'POST':
        complaint.status = 'cancelled'
        complaint.save()
        messages.success(request, "Complaint cancelled successfully.")
        return redirect('traveller:my_complaints')
    
    return render(request, 'traveller/cancel_complaint.html', {'complaint': complaint})


# ==================== CONCESSION CARDS ====================

@login_required
def concession_apply(request):
    """Apply for a concession card"""
    
    if request.user.role != 'traveller':
        messages.error(request, "Access denied. Traveller only area.")
        return redirect('login')
    
    if request.method == 'POST':
        print("\n" + "="*70)
        print("🚀 CONCESSION FORM SUBMITTED")
        print("="*70)
        print(f"POST data: {dict(request.POST)}")
        print(f"FILES: {list(request.FILES.keys())}")
        
        # Get selected categories from POST
        selected_categories = request.POST.getlist('selected_categories')
        print(f"Selected categories: {selected_categories}")
        
        if not selected_categories:
            messages.error(request, "Please select at least one concession category")
            return render(request, 'traveller/concession_apply.html', {'form': ConcessionApplicationForm()})
        
        # Get reason description
        reason_description = request.POST.get('reason_description', '').strip()
        if not reason_description:
            messages.error(request, "Please describe your situation and reason for applying.")
            return render(request, 'traveller/concession_apply.html', {'form': ConcessionApplicationForm()})
        
        if len(reason_description) < 50:
            messages.warning(request, "Please provide more details about your situation (minimum 50 characters).")
            return render(request, 'traveller/concession_apply.html', {'form': ConcessionApplicationForm()})
        
        # Create form instance with POST data
        form = ConcessionApplicationForm(request.POST, request.FILES)
        
        if form.is_valid():
            try:
                concession = form.save(commit=False)
                concession.applicant = request.user
                concession.status = 'pending'
                concession.card_type = selected_categories[0]
                concession.selected_categories = selected_categories
                concession.reason_description = reason_description
                concession.save()
                
                print(f"\n✅ CONCESSION SAVED! ID: {concession.id}")
                print(f"   Name: {concession.full_name}")
                print(f"   Selected Categories: {selected_categories}")
                print(f"   Status: {concession.status}")
                
                messages.success(request, "✅ Application submitted successfully! Our team will review your application.")
                return redirect('traveller:concession_list')
                
            except Exception as e:
                print(f"\n❌ ERROR: {e}")
                traceback.print_exc()
                messages.error(request, f"Error submitting application: {str(e)}")
                return render(request, 'traveller/concession_apply.html', {'form': form})
        else:
            print("❌ Form validation errors:")
            for field, errors in form.errors.items():
                print(f"  {field}: {errors}")
            messages.error(request, "Please correct the errors below.")
            return render(request, 'traveller/concession_apply.html', {'form': form})
    
    else:
        form = ConcessionApplicationForm()
    
    return render(request, 'traveller/concession_apply.html', {'form': form})


@login_required
def concession_list(request):
    """View all concession applications for the logged-in user"""
    
    if request.user.role != 'traveller':
        return redirect('login')
    
    concessions = ConcessionCard.objects.filter(applicant=request.user).order_by('-applied_date')
    
    context = {
        'concessions': concessions,
        'pending_count': concessions.filter(status='pending').count(),
        'approved_count': concessions.filter(status='approved').count(),
        'rejected_count': concessions.filter(status='rejected').count(),
        'active_count': concessions.filter(status='active').count(),
    }
    return render(request, 'traveller/concession_list.html', context)


@login_required
def concession_detail(request, concession_id):
    """View details of a specific concession application"""
    if request.user.role != 'traveller':
        return redirect('login')
    
    concession = get_object_or_404(ConcessionCard, id=concession_id, applicant=request.user)
    
    context = {
        'concession': concession,
        'age': concession.age,
        'discount': concession.get_discount_percentage(),
        'is_valid': concession.is_valid(),
        'days_remaining': concession.days_remaining(),
    }
    return render(request, 'traveller/concession_detail.html', context)


@login_required
def download_card(request, app_id):
    """Download the concession card as PDF e-card with photo and QR code"""
    if request.user.role != 'traveller':
        return redirect('login')
    
    concession = get_object_or_404(ConcessionCard, id=app_id, applicant=request.user)
    
    if concession.status not in ['approved', 'active']:
        messages.error(request, "Your concession card is not approved yet.")
        return redirect('traveller:concession_detail', concession_id=app_id)
    
    # Create PDF response
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="Concession_Card_{concession.card_number}.pdf"'
    
    # Create PDF with reportlab
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import landscape, A4
    from reportlab.lib.utils import ImageReader
    
    p = canvas.Canvas(response, pagesize=landscape(A4))
    width, height = landscape(A4)
    
    # Card border and header
    p.setStrokeColorRGB(0.1, 0.45, 0.91)
    p.setLineWidth(3)
    p.rect(20, 20, width - 40, height - 40)
    
    p.setFillColorRGB(0.1, 0.45, 0.91)
    p.rect(20, height - 90, width - 40, 70, fill=1)
    
    p.setFillColorRGB(1, 1, 1)
    p.setFont("Helvetica-Bold", 24)
    p.drawString(40, height - 55, "BusEase Concession Card")
    
    p.setFillColorRGB(0.95, 0.95, 0.95)
    p.rect(width - 160, height - 80, 130, 45, fill=1)
    p.setFillColorRGB(0.1, 0.45, 0.91)
    p.setFont("Helvetica-Bold", 12)
    p.drawString(width - 150, height - 55, concession.get_card_type_display())
    
    p.setFillColorRGB(0, 0, 0)
    p.setFont("Helvetica", 10)
    p.drawString(40, height - 105, f"Card Number: {concession.card_number}")
    
    # Photo section
    y_position = height - 150
    if concession.photo and hasattr(concession.photo, 'path') and os.path.exists(concession.photo.path):
        try:
            img = Image.open(concession.photo.path)
            size = min(img.size)
            left = (img.width - size) / 2
            top = (img.height - size) / 2
            img = img.crop((left, top, left + size, top + size))
            img.thumbnail((120, 120), Image.Resampling.LANCZOS)
            img_buffer = io.BytesIO()
            img.save(img_buffer, format='PNG')
            img_buffer.seek(0)
            photo_reader = ImageReader(img_buffer)
            p.drawImage(photo_reader, 40, y_position - 110, width=100, height=100)
            p.setStrokeColorRGB(0.1, 0.45, 0.91)
            p.setLineWidth(2)
            p.rect(40, y_position - 110, 100, 100)
            p.setFont("Helvetica", 8)
            p.drawString(40, y_position - 115, "Card Holder")
        except Exception as e:
            print(f"Photo error: {e}")
            p.setFillColorRGB(0.9, 0.9, 0.9)
            p.rect(40, y_position - 110, 100, 100, fill=1)
    
    # Personal Information
    x_position = 160
    p.setFont("Helvetica-Bold", 14)
    p.drawString(x_position, y_position, "Personal Information")
    y_position -= 25
    
    p.setFont("Helvetica", 11)
    p.drawString(x_position, y_position, f"Name: {concession.full_name}")
    y_position -= 20
    p.drawString(x_position, y_position, f"Date of Birth: {concession.date_of_birth} (Age: {concession.age} years)")
    y_position -= 20
    p.drawString(x_position, y_position, f"Gender: {concession.get_gender_display()}")
    y_position -= 20
    p.drawString(x_position, y_position, f"Phone: {concession.phone_number}")
    y_position -= 20
    p.drawString(x_position, y_position, f"Email: {concession.email}")
    y_position -= 30
    
    # Route Information
    p.setFont("Helvetica-Bold", 14)
    p.drawString(40, y_position, "Route Information")
    y_position -= 25
    p.setFont("Helvetica", 11)
    p.drawString(40, y_position, f"From: {concession.source}")
    y_position -= 20
    p.drawString(40, y_position, f"To: {concession.destination}")
    y_position -= 30
    
    # Validity Information
    p.setFont("Helvetica-Bold", 14)
    p.drawString(40, y_position, "Validity Period")
    y_position -= 25
    p.setFont("Helvetica", 11)
    p.drawString(40, y_position, f"Valid From: {concession.valid_from.strftime('%d %B %Y') if concession.valid_from else 'Not set'}")
    y_position -= 20
    p.drawString(40, y_position, f"Valid Until: {concession.valid_until.strftime('%d %B %Y') if concession.valid_until else 'Not set'}")
    y_position -= 40
    
    # QR Code
    try:
        qr_data = f"""
        BusEase Concession Card
        Card Number: {concession.card_number}
        Name: {concession.full_name}
        Type: {concession.get_card_type_display()}
        Valid Until: {concession.valid_until.strftime('%d %B %Y') if concession.valid_until else 'Not set'}
        """
        qr = qrcode.QRCode(version=1, box_size=8, border=4)
        qr.add_data(qr_data)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="black", back_color="white")
        qr_buffer = io.BytesIO()
        qr_img.save(qr_buffer, format='PNG')
        qr_buffer.seek(0)
        qr_reader = ImageReader(qr_buffer)
        p.drawImage(qr_reader, width - 150, y_position - 40, width=100, height=100)
        p.setFont("Helvetica", 8)
        p.drawString(width - 125, y_position - 50, "Scan to verify")
    except Exception as e:
        print(f"QR Code error: {e}")
    
    # Footer
    p.setFont("Helvetica", 9)
    p.setFillColorRGB(0.5, 0.5, 0.5)
    p.drawString(40, 45, "This card is non-transferable. Please present this card while boarding the bus.")
    p.drawString(40, 30, f"Issued on: {concession.applied_date.strftime('%d %B %Y')} | Valid for 1 year")
    
    p.showPage()
    p.save()
    
    return response


@login_required
def renew_concession(request, card_id):
    """Renew an expiring concession card"""
    
    concession = get_object_or_404(ConcessionCard, id=card_id, applicant=request.user)
    
    if request.user.role != 'traveller':
        messages.error(request, "Access denied.")
        return redirect('login')
    
    if not concession.can_renew():
        messages.error(request, "This card cannot be renewed at this time. Cards can only be renewed within 30 days of expiry.")
        return redirect('traveller:concession_detail', concession_id=card_id)
    
    if request.method == 'POST':
        try:
            confirm = request.POST.get('confirm', '')
            if confirm == 'yes':
                concession.renew()
                messages.success(request, f"✅ Your concession card has been renewed successfully!\n\nNew validity: {concession.valid_from.strftime('%d %B %Y')} to {concession.valid_until.strftime('%d %B %Y')}")
                return redirect('traveller:concession_detail', concession_id=card_id)
            else:
                messages.info(request, "Renewal cancelled.")
                return redirect('traveller:concession_detail', concession_id=card_id)
        except Exception as e:
            print(f"Renewal error: {e}")
            traceback.print_exc()
            messages.error(request, f"Error during renewal: {str(e)}")
            return redirect('traveller:concession_detail', concession_id=card_id)
    
    context = {
        'concession': concession,
        'days_left': concession.days_until_expiry,
        'new_valid_from': date.today(),
        'new_valid_until': date.today() + timedelta(days=365),
    }
    return render(request, 'traveller/renew_concession.html', context)


@login_required
def renewal_history(request, card_id):
    """View renewal history of a concession card"""
    
    concession = get_object_or_404(ConcessionCard, id=card_id, applicant=request.user)
    renewals = concession.renewals.all().order_by('-renewed_date')
    
    context = {
        'concession': concession,
        'renewals': renewals,
        'days_left': concession.days_until_expiry,
        'total_renewals': renewals.count(),
        'first_renewal': renewals.last(),
        'last_renewal': renewals.first(),
    }
    return render(request, 'traveller/renewal_history.html', context)


@login_required
def get_seat_availability(request):
    """API to get real-time seat availability"""
    
    schedule_id = request.GET.get('schedule_id')
    
    if not schedule_id:
        return JsonResponse({'error': 'Missing parameters'}, status=400)
    
    schedule = get_object_or_404(Schedule, id=schedule_id)
    tomorrow = date.today() + timedelta(days=1)
    
    booked_seats = Booking.objects.filter(
        schedule=schedule,
        travel_date=tomorrow,
        status='confirmed'
    ).values_list('seat__seat_number', flat=True)
    
    all_seats = schedule.bus.seats.values_list('seat_number', flat=True)
    
    return JsonResponse({
        'total_seats': len(all_seats),
        'booked_seats': list(booked_seats),
        'available_seats': len(all_seats) - len(booked_seats),
        'booked_list': list(booked_seats)
    })


# ==================== PASSES & SUPPORT ====================

@login_required
def pass_list(request):
    """View travel passes"""
    return render(request, 'traveller/passes.html')


@login_required
def buy_pass(request):
    """Buy a travel pass"""
    if request.method == 'POST':
        messages.success(request, "Pass purchased successfully!")
        return redirect('traveller:pass_list')
    return render(request, 'traveller/buy_pass.html')


@login_required
def feedback(request):
    """Submit feedback"""
    if request.method == 'POST':
        messages.success(request, "Feedback submitted successfully!")
        return redirect('traveller:dashboard')
    return render(request, 'traveller/feedback.html')


@login_required
def support(request):
    """Support page"""
    return render(request, 'traveller/support.html')