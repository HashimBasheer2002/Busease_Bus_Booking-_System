
from django.shortcuts import get_object_or_404, render, redirect
from django.contrib import messages
from accounts.forms import BusDocumentForm, BusForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.contrib import messages
from accounts.forms import BusForm, BusDocumentForm
from accounts.models import Route


from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
import json
import logging
from math import radians, sin, cos, sqrt, atan2

from accounts.models import Route, Bus, Stop, RouteStop
from accounts.forms import RouteForm, BusForm, BusDocumentForm

logger = logging.getLogger(__name__)


# ==============================
# ADD BUS
# ==============================
@login_required
def add_bus(request):

    approved_routes = Route.objects.filter(
        owner=request.user,
        verification_status='approved'
    )

    if request.method == 'POST':
        bus_form = BusForm(request.POST)
        document_form = BusDocumentForm(request.POST, request.FILES)

        bus_form.fields['route'].queryset = approved_routes

        if bus_form.is_valid() and document_form.is_valid():

            bus = bus_form.save(commit=False)
            bus.owner = request.user
            bus.verification_status = "pending"
            bus.save()

            documents = document_form.save(commit=False)
            documents.bus = bus
            documents.save()

            messages.success(request, "Bus added successfully!")
            return redirect('owner_dashboard')

    else:
        bus_form = BusForm()
        document_form = BusDocumentForm()
        bus_form.fields['route'].queryset = approved_routes

    return render(request, 'owner/add_bus.html', {
        'bus_form': bus_form,
        'document_form': document_form
    })


# ==============================
# ADD ROUTE
# ==============================
@login_required
def add_route(request):

    if request.method == 'POST':
        form = RouteForm(request.POST)

        if form.is_valid():

            route = form.save(commit=False)
            route.owner = request.user
            route.verification_status = 'pending'

            route_path_raw = request.POST.get('route_path', '[]')
            stops_raw = request.POST.get('stops', '[]')

            # Parse JSON safely
            try:
                route.route_path = json.loads(route_path_raw) if route_path_raw else []
                stops_data = json.loads(stops_raw) if stops_raw else []
                route.stops = stops_data  # optional (UI use only)

            except json.JSONDecodeError:
                messages.error(request, "Invalid route data. Please redraw route.")
                return render(request, 'owner/add_route.html', {'form': form})

            # Distance calculation
            if route.route_path and len(route.route_path) >= 2:
                try:
                    distance = 0
                    for i in range(len(route.route_path) - 1):
                        lat1, lon1 = route.route_path[i]
                        lat2, lon2 = route.route_path[i + 1]

                        R = 6371
                        dlat = radians(lat2 - lat1)
                        dlon = radians(lon2 - lon1)

                        a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
                        c = 2 * atan2(sqrt(a), sqrt(1 - a))

                        distance += R * c

                    route.total_distance_km = round(distance, 2)

                except Exception as e:
                    logger.warning(f"Distance calc error: {e}")

            # Save route
            route.save()

            # 🔥 SAVE STOPS PROPERLY (CORE FIX)
            try:
                RouteStop.objects.filter(route=route).delete()

                for index, stop_data in enumerate(stops_data):
                    stop, created = Stop.objects.get_or_create(
                        name=stop_data['name'],
                        latitude=stop_data['lat'],
                        longitude=stop_data['lng']
                    )

                    RouteStop.objects.create(
                        route=route,
                        stop=stop,
                        order=index
                    )

            except Exception as e:
                logger.error(f"Stop saving error: {e}")
                messages.warning(request, "Route saved but stops had an issue.")

            messages.success(request, "Route created successfully! Waiting for approval.")
            return redirect('route_list')

        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field}: {error}")

    else:
        form = RouteForm()

    return render(request, 'owner/add_route.html', {'form': form})


# ==============================
# ROUTE LIST
# ==============================
@login_required
def route_list(request):

    routes = Route.objects.filter(owner=request.user).order_by('-created_at')

    context = {
        'routes': routes,
        'total_routes': routes.count(),
        'pending_count': routes.filter(verification_status='pending').count(),
        'approved_count': routes.filter(verification_status='approved').count(),
        'rejected_count': routes.filter(verification_status='rejected').count(),
    }

    return render(request, 'owner/route_list.html', context)


# ==============================
# ROUTE DETAIL
# ==============================
@login_required
def route_detail(request, route_id):

    route = get_object_or_404(Route, id=route_id, owner=request.user)

    # fetch ordered stops
    route_stops = RouteStop.objects.filter(route=route).order_by('order')

    return render(request, 'owner/route_detail.html', {
        'route': route,
        'route_stops': route_stops
    })