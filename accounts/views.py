# accounts/views.py

from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from .forms import TravellerRegisterForm, OwnerRegisterForm, TravellerProfileForm
from .models import User, BusOperator, Bus, Route
from django.http import HttpResponse
import traceback


# ==================== HOME PAGE ====================

def index(request):
    """Home page with dynamic data"""
    
    # Get statistics
    total_owners = BusOperator.objects.filter(verification_status='approved').count()
    total_buses = Bus.objects.filter(verification_status='approved').count()
    total_routes = Route.objects.filter(verification_status='approved').count()
    total_travellers = User.objects.filter(role='traveller').count()
    
    # Get popular routes
    popular_routes = Route.objects.filter(verification_status='approved').order_by('-created_at')[:10]
    
    context = {
        'total_owners': total_owners if total_owners > 0 else '100+',
        'total_buses': total_buses if total_buses > 0 else '500+',
        'total_routes': total_routes if total_routes > 0 else '50+',
        'total_travellers': total_travellers if total_travellers > 0 else '10k+',
        'popular_routes': popular_routes,
    }
    
    return render(request, 'accounts/index.html', context)


# ==================== REGISTRATION ====================

def register_traveller(request):
    """Register a new traveller and redirect to index page"""
    if request.method == "POST":
        form = TravellerRegisterForm(request.POST)
        if form.is_valid():
            try:
                user = form.save(commit=False)
                user.role = 'traveller'
                user.email_notification = True
                user.save()
                
                # Auto-login the user
                login(request, user)
                
                messages.success(request, f"Welcome {user.username}! Your traveller account has been created successfully.")
                return redirect('index')  # ✅ Redirect to index page
            except Exception as e:
                print(f"Registration error: {e}")
                traceback.print_exc()
                messages.error(request, f"Error creating account: {str(e)}")
    else:
        form = TravellerRegisterForm()
    
    return render(request, 'accounts/register_traveller.html', {'form': form})


def register_owner(request):
    """Register a new bus owner and redirect to index page"""
    if request.method == "POST":
        form = OwnerRegisterForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                # Save User
                user = form.save(commit=False)
                user.role = 'owner'
                user.save()

                # Create BusOperator profile
                BusOperator.objects.create(
                    owner=user,
                    company_name=form.cleaned_data['company_name'],
                    license_number=form.cleaned_data['license_number'],
                    license_document=form.cleaned_data['license_document'],
                    phone_number=form.cleaned_data['phone_number'],
                    office_address=form.cleaned_data['office_address'],
                    verification_status='pending'
                )

                # Auto-login the user
                login(request, user)

                messages.success(request, f"Welcome {user.username}! Your bus owner account has been created. Please wait for admin approval.")
                return redirect('index')  # ✅ Redirect to index page
            except Exception as e:
                print(f"Owner registration error: {e}")
                traceback.print_exc()
                messages.error(request, f"Error creating owner account: {str(e)}")
    else:
        form = OwnerRegisterForm()

    return render(request, 'accounts/register_owner.html', {'form': form})


# ==================== LOGIN ====================

def custom_login(request):
    """Custom login view with role-based redirects"""
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            
            # ✅ SUPERUSER / ADMIN
            if user.is_superuser:
                messages.success(request, f"Welcome back, {user.username}!")
                return redirect('adminpanel:admin_dashboard')
            
            # ✅ ADMIN ROLE
            if user.role == 'admin':
                messages.success(request, f"Welcome back, {user.username}!")
                return redirect('adminpanel:admin_dashboard')
            
            # ✅ OWNER - Check verification status
            if user.role == 'owner':
                try:
                    # Try to get the BusOperator profile
                    operator = BusOperator.objects.get(owner=user)
                    
                    if operator.verification_status == 'approved':
                        messages.success(request, f"Welcome back, {user.username}!")
                        return redirect('owner_dashboard')
                    elif operator.verification_status == 'pending':
                        return render(request, 'accounts/pending_verification.html')
                    elif operator.verification_status == 'rejected':
                        return render(request, 'accounts/rejected.html', {
                            'reason': operator.rejection_reason
                        })
                except BusOperator.DoesNotExist:
                    messages.error(request, "Bus operator profile not found. Please contact support.")
                    return redirect('login')
                except Exception as e:
                    messages.error(request, f"Error: {str(e)}")
                    return redirect('login')
            
            # ✅ TRAVELLER
            if user.role == 'traveller':
                messages.success(request, f"Welcome back, {user.username}!")
                return redirect('traveller:dashboard')
            
            # ✅ FALLBACK
            messages.info(request, f"Welcome {user.username}!")
            return redirect('index')
        
        else:
            messages.error(request, "Invalid username or password.")
    
    return render(request, 'accounts/login.html')


def custom_logout(request):
    """Log out the user and redirect to index page"""
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect('index')


@login_required
def pending_verification(request):
    """Pending verification page for owners"""
    if request.user.role != 'owner':
        return redirect('index')
    return render(request, 'accounts/pending_verification.html')


# ==================== DASHBOARDS ====================

@login_required
def owner_dashboard(request):
    """Owner dashboard showing routes and buses with approval status"""
    
    # Ensure user is owner
    if request.user.role != 'owner':
        messages.error(request, "Access denied. Owner only area.")
        return redirect('login')
    
    try:
        # Check if owner is approved
        operator = BusOperator.objects.filter(owner=request.user).first()
        
        if operator and operator.verification_status != 'approved':
            return render(request, 'accounts/pending_verification.html')
        
        # Get all routes for this owner
        all_routes = Route.objects.filter(owner=request.user).order_by('-created_at')
        approved_routes = all_routes.filter(verification_status='approved')
        pending_routes = all_routes.filter(verification_status='pending')
        rejected_routes = all_routes.filter(verification_status='rejected')
        
        # Get all buses for this owner
        all_buses = Bus.objects.filter(owner=request.user).order_by('-created_at')
        approved_buses = all_buses.filter(verification_status='approved')
        pending_buses = all_buses.filter(verification_status='pending')
        rejected_buses = all_buses.filter(verification_status='rejected')
        
        context = {
            # Routes
            'total_routes': all_routes.count(),
            'approved_routes': approved_routes,
            'approved_routes_count': approved_routes.count(),
            'pending_routes': pending_routes,
            'pending_routes_count': pending_routes.count(),
            'rejected_routes': rejected_routes,
            'rejected_routes_count': rejected_routes.count(),
            
            # Buses
            'total_buses': all_buses.count(),
            'all_buses': all_buses,
            'approved_buses': approved_buses,
            'approved_buses_count': approved_buses.count(),
            'pending_buses': pending_buses,
            'pending_buses_count': pending_buses.count(),
            'rejected_buses': rejected_buses,
            'rejected_buses_count': rejected_buses.count(),
        }
        
        return render(request, 'accounts/owner_dashboard.html', context)
        
    except Exception as e:
        print(f"Owner dashboard error: {e}")
        traceback.print_exc()
        messages.error(request, f"Error loading dashboard: {str(e)}")
        return redirect('index')


# ==================== PROFILE VIEWS ====================

@login_required
def edit_profile(request):
    """Edit traveller profile"""
    if request.user.role != 'traveller':
        return redirect('traveller:dashboard')

    if request.method == 'POST':
        form = TravellerProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully!")
            return redirect('view_profile')
    else:
        form = TravellerProfileForm(instance=request.user)

    return render(request, 'accounts/edit_profile.html', {'form': form})


@login_required
def view_profile(request):
    """View user profile"""
    return render(request, 'accounts/view_profile.html')


# ==================== BUS VIEWS ====================

def bus_list(request):
    """Public bus list"""
    buses = Bus.objects.filter(verification_status='approved')
    return render(request, 'bus_list.html', {'buses': buses})


@login_required
def bus_detail(request, bus_id):
    bus = get_object_or_404(Bus, id=bus_id, owner=request.user)

    schedules = bus.account_schedules.all()

    return render(request, 'accounts/bus_detail.html', {
        'bus': bus,
        'schedules': schedules   # ✅ ADD THIS
    })


# ==================== ROUTE VIEWS ====================

@login_required
def traveller_routes(request):
    """View for travellers to see all approved routes"""
    if request.user.role != 'traveller':
        return redirect('login')

    routes = Route.objects.filter(verification_status='approved').order_by('-created_at')
    
    context = {
        'routes': routes,
        'total_routes': routes.count()
    }
    return render(request, 'traveller/routes.html', context)


@login_required
def route_detail(request, route_id):
    """View details of a specific route (owner only)"""
    route = get_object_or_404(Route, id=route_id, owner=request.user)
    return render(request, 'accounts/route_detail.html', {'route': route})


@login_required
def route_list(request):
    """View all routes for the owner"""
    routes = Route.objects.filter(owner=request.user).order_by('-created_at')
    
    context = {
        'routes': routes,
        'total_routes': routes.count(),
        'pending_count': routes.filter(verification_status='pending').count(),
        'approved_count': routes.filter(verification_status='approved').count(),
        'rejected_count': routes.filter(verification_status='rejected').count(),
    }
    return render(request, 'accounts/route_list.html', context)

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from accounts.models import Bus
from accounts.forms import ScheduleForm
import json

@login_required
def add_schedule(request):

    # Only owner allowed
    if request.user.role != 'owner':
        return redirect('login')

    buses = Bus.objects.filter(owner=request.user, verification_status='approved')

    if request.method == 'POST':
        form = ScheduleForm(request.POST)
# accounts/views.py

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from datetime import datetime, time
from .models import Bus, Route
from .forms import ScheduleForm
from traveller.models import Booking
from traveller.models import Schedule


@login_required
def add_schedule(request):
    """Add a new schedule for a bus (Owner only)"""
    
    # Only owner allowed
    if request.user.role != 'owner':
        messages.error(request, "Access denied. Owner only area.")
        return redirect('login')

    buses = Bus.objects.filter(owner=request.user, verification_status='approved')

    if request.method == 'POST':
        form = ScheduleForm(request.POST)
        
        # Limit buses to owner
        form.fields['bus'].queryset = buses

        if form.is_valid():
            schedule = form.save(commit=False)
            
            # Get days of week from POST and convert to integers
            days_of_week = request.POST.getlist('days_of_week')
            schedule.days_of_week = [int(day) for day in days_of_week if day]
            
            schedule.save()
            messages.success(request, f"Schedule added successfully for {schedule.bus.bus_name}!")
            return redirect('owner_dashboard')
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = ScheduleForm()
        form.fields['bus'].queryset = buses

    return render(request, 'accounts/add_schedule.html', {'form': form, 'buses': buses})


@login_required
def delete_schedule(request, schedule_id):
    """Delete a schedule with validation"""
    
    if request.user.role != 'owner':
        return JsonResponse({'error': 'Unauthorized'}, status=401)
    
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method'}, status=400)
    
    try:
        schedule = get_object_or_404(Schedule, id=schedule_id, bus__owner=request.user)
        
        # Check if there are any future bookings for this schedule
        future_bookings = Booking.objects.filter(
            schedule=schedule,
            travel_date__gte=timezone.now().date(),
            status='confirmed'
        )
        
        if future_bookings.exists():
            return JsonResponse({
                'success': False,
                'error': 'Cannot delete schedule with existing future bookings',
                'bookings_count': future_bookings.count(),
                'bookings': [f"Booking #{b.id} on {b.travel_date}" for b in future_bookings[:5]]
            }, status=400)
        
        # Delete the schedule
        schedule.delete()
        
        return JsonResponse({
            'success': True,
            'message': 'Schedule deleted successfully'
        })
        
    except Schedule.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Schedule not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def get_schedule_details(request, schedule_id):
    """Get schedule details for editing"""
    
    if request.user.role != 'owner':
        return JsonResponse({'error': 'Unauthorized'}, status=401)
    
    try:
        schedule = get_object_or_404(Schedule, id=schedule_id, bus__owner=request.user)
        
        # Get future bookings for this schedule
        future_bookings = Booking.objects.filter(
            schedule=schedule,
            travel_date__gte=timezone.now().date(),
            status='confirmed'
        ).count()
        
        day_names = {
            0: 'Monday', 1: 'Tuesday', 2: 'Wednesday', 3: 'Thursday',
            4: 'Friday', 5: 'Saturday', 6: 'Sunday'
        }
        
        days = [day_names[day] for day in schedule.days_of_week] if schedule.days_of_week else []
        
        return JsonResponse({
            'success': True,
            'schedule': {
                'id': schedule.id,
                'bus_id': schedule.bus.id,
                'bus_name': schedule.bus.bus_name,
                'departure_time': schedule.departure_time.strftime('%H:%M'),
                'arrival_time': schedule.arrival_time.strftime('%H:%M'),
                'days': days,
                'fare': float(schedule.fare),
                'is_active': schedule.is_active,
                'future_bookings': future_bookings
            }
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def buses_with_schedules(request):
    """Get all buses with their schedules for the current owner"""
    
    if request.user.role != 'owner':
        return JsonResponse({'error': 'Unauthorized'}, status=401)
    
    try:
        buses = Bus.objects.filter(
            owner=request.user,
            verification_status='approved'
        ).select_related('route')
        
        day_names = {
            0: 'Mon', 1: 'Tue', 2: 'Wed', 3: 'Thu',
            4: 'Fri', 5: 'Sat', 6: 'Sun'
        }
        
        bus_list = []
        for bus in buses:
            schedules = Schedule.objects.filter(bus=bus).order_by('departure_time')
            
            schedule_list = []
            for schedule in schedules:
                # Check for future bookings
                future_bookings = Booking.objects.filter(
                    schedule=schedule,
                    travel_date__gte=timezone.now().date(),
                    status='confirmed'
                ).exists()
                
                days = [day_names[day] for day in schedule.days_of_week] if schedule.days_of_week else []
                
                schedule_list.append({
                    'id': schedule.id,
                    'departure_time': schedule.departure_time.strftime('%I:%M %p'),
                    'arrival_time': schedule.arrival_time.strftime('%I:%M %p'),
                    'days': days,
                    'fare': float(schedule.fare),
                    'route': f"{bus.route.source_name} → {bus.route.destination_name}",
                    'is_active': schedule.is_active,
                    'has_future_bookings': future_bookings
                })
            
            bus_list.append({
                'id': bus.id,
                'name': bus.bus_name,
                'number': bus.bus_number,
                'type': bus.bus_type,
                'route': f"{bus.route.source_name} → {bus.route.destination_name}",
                'schedules': schedule_list
            })
        
        return JsonResponse({
            'success': True,
            'buses': bus_list
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def bus_schedule_management(request):
    """Display bus schedule management page for owners"""
    if request.user.role != 'owner':
        messages.error(request, "Access denied. Owner only area.")
        return redirect('login')
    
    return render(request, 'accounts/bus_schedule_management.html')

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from accounts.models import Bus

def owner_bus_detail(request, bus_id):
    bus = get_object_or_404(Bus, id=bus_id, owner=request.user)

    schedules = bus.account_schedules.all()

    print("BUS:", bus.id)
    print("SCHEDULES:", schedules)

    context = {
        'bus': bus,
        'schedules': schedules
    }

    return render(request, 'accounts/bus_detail.html', context)
