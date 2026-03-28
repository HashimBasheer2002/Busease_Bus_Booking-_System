# adminpanel/views.py

from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from accounts.models import Route, Bus, BusOperator
from traveller.models import Complaint, ConcessionCard
from django.utils import timezone
import json
from datetime import date, datetime, timedelta
import qrcode
from io import BytesIO
from django.core.files.base import ContentFile

# ==================== DASHBOARD ====================

@login_required
def admin_dashboard(request):
    # Allow only superuser
    if not request.user.is_superuser:
        return redirect('login')

    # ROUTES
    total_routes = Route.objects.count()
    pending_routes = Route.objects.filter(verification_status='pending')
    approved_routes = Route.objects.filter(verification_status='approved')

    # BUSES
    total_buses = Bus.objects.count()
    pending_buses = Bus.objects.filter(verification_status='pending')
    approved_buses = Bus.objects.filter(verification_status='approved')
    
    # OWNERS
    pending_owners = BusOperator.objects.filter(verification_status='pending')
    approved_owners = BusOperator.objects.filter(verification_status='approved')
    
    # COMPLAINTS - EXCLUDE CANCELLED
    active_complaints = Complaint.objects.exclude(status='cancelled')
    total_complaints = active_complaints.count()
    pending_complaints = active_complaints.filter(status='pending')
    in_progress_complaints = active_complaints.filter(status='in_progress')
    resolved_complaints = active_complaints.filter(status='resolved')
    rejected_complaints = active_complaints.filter(status='rejected')
    recent_complaints = active_complaints.order_by('-created_at')[:5]

    # CONCESSIONS
    total_concessions = ConcessionCard.objects.count()
    pending_concessions = ConcessionCard.objects.filter(status='pending')
    approved_concessions = ConcessionCard.objects.filter(status='approved')
    rejected_concessions = ConcessionCard.objects.filter(status='rejected')
    recent_concessions = ConcessionCard.objects.all().order_by('-applied_date')[:5]

    
    context = {
        # Route counts
        'total_routes': total_routes,
        'pending_routes_count': pending_routes.count(),
        'approved_routes_count': approved_routes.count(),

        # Route lists
        'pending_routes': pending_routes,
        'approved_routes': approved_routes,

        # Bus counts
        'total_buses': total_buses,
        'approved_buses_count': approved_buses.count(),
        'pending_buses_count': pending_buses.count(),

        # Bus lists
        'approved_buses': approved_buses,
        'pending_buses': pending_buses,

        # Owner lists
        'pending_owners': pending_owners,
        'pending_owners_count': pending_owners.count(),
        'approved_owners': approved_owners,

        # Complaint stats - EXCLUDE CANCELLED
        'total_complaints': total_complaints,
        'pending_complaints_count': pending_complaints.count(),
        'in_progress_complaints_count': in_progress_complaints.count(),
        'resolved_complaints_count': resolved_complaints.count(),
        'rejected_complaints_count': rejected_complaints.count(),
        'recent_complaints': recent_complaints,
        
        # Concession stats
        'total_concessions': total_concessions,
        'pending_concessions_count': pending_concessions.count(),
        'approved_concessions_count': approved_concessions.count(),
        'rejected_concessions_count': rejected_concessions.count(),
        'recent_concessions': recent_concessions,

        # Active page for sidebar
        'active_page': 'dashboard',
    }
    
    return render(request, 'adminpanel/admin_dashboard.html', context)


# ==================== BUS APPROVALS ====================

@login_required
def approve_bus(request, bus_id):
    if not request.user.is_superuser:
        return redirect('login')

    bus = get_object_or_404(Bus, id=bus_id)
    bus.verification_status = 'approved'
    bus.save()

    messages.success(request, f"Bus '{bus.bus_name}' approved successfully!")
    return redirect('adminpanel:admin_bus_approvals')


@login_required
def reject_bus(request, bus_id):
    if not request.user.is_superuser:
        return redirect('login')

    bus = get_object_or_404(Bus, id=bus_id)
    
    if request.method == "POST":
        reason = request.POST.get("reason", "")
        bus.verification_status = 'rejected'
        bus.rejection_reason = reason
        bus.save()
        messages.error(request, f"Bus '{bus.bus_name}' rejected.")
        return redirect('adminpanel:admin_bus_approvals')
    
    return render(request, 'adminpanel/reject_bus.html', {'bus': bus})


@login_required
def bus_approvals(request):
    if not request.user.is_superuser:
        return redirect('login')

    pending_buses = Bus.objects.filter(verification_status='pending')
    approved_buses = Bus.objects.filter(verification_status='approved')

    return render(request, 'adminpanel/bus_approvals.html', {
        'pending_buses': pending_buses,
        'approved_buses': approved_buses,
    })


@login_required
def admin_bus_approvals(request):
    if not request.user.is_superuser:
        return redirect('login')
    
    pending_buses = Bus.objects.filter(verification_status='pending').order_by('-created_at')
    
    context = {
        'pending_buses': pending_buses,
        'active_page': 'buses',
        'pending_routes_count': Route.objects.filter(verification_status='pending').count(),
        'pending_buses_count': pending_buses.count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/bus_approvals.html', context)


@login_required
def admin_approved_buses(request):
    if not request.user.is_superuser:
        return redirect('login')
    
    # FIXED: Use select_related with correct related_name 'bus_operator_profile'
    approved_buses = Bus.objects.filter(
        verification_status='approved'
    ).select_related(
        'route',
        'owner',
        'owner__bus_operator_profile'  # ← Correct related_name
    ).order_by('-created_at')
    
    context = {
        'approved_buses': approved_buses,
        'active_page': 'approved_buses',
        'pending_routes_count': Route.objects.filter(verification_status='pending').count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/approved_buses.html', context)


# ==================== BUS DETAIL - FULLY FIXED ====================

@login_required
def admin_bus_detail(request, bus_id):
    """View detailed information about a specific bus (admin view)"""
    
    # Check if user is superuser
    if not request.user.is_superuser:
        messages.error(request, "Access denied. Admin only area.")
        return redirect('login')
    
    # FIXED: Use correct related names
    # - 'owner__bus_operator_profile' for BusOperator (not 'bus_operator')
    # - 'account_documents' for BusDocuments (not 'documents')
    try:
        bus = get_object_or_404(
            Bus.objects.select_related(
                'route', 
                'owner',
                'owner__bus_operator_profile'  # ← Correct related_name for BusOperator
            ).prefetch_related(
                'account_documents'  # ← Correct related_name for BusDocuments
            ),
            id=bus_id
        )
    except Exception as e:
        # Fallback if prefetch fails - just get the bus without prefetch
        bus = get_object_or_404(Bus.objects.select_related('route', 'owner'), id=bus_id)
        messages.warning(request, "Could not load all document data.")
    
    # Get counts for sidebar badges
    pending_routes_count = Route.objects.filter(verification_status='pending').count()
    pending_buses_count = Bus.objects.filter(verification_status='pending').count()
    pending_owners_count = BusOperator.objects.filter(verification_status='pending').count()
    
    context = {
        'bus': bus,
        'active_page': 'buses',
        'pending_routes_count': pending_routes_count,
        'pending_buses_count': pending_buses_count,
        'pending_owners_count': pending_owners_count,
    }
    
    return render(request, 'adminpanel/bus_detail.html', context)


# ==================== ROUTE APPROVALS ====================

@login_required
def approve_route(request, route_id):
    if not request.user.is_superuser:
        return redirect('login')

    route = get_object_or_404(Route, id=route_id)
    route.verification_status = 'approved'
    route.save()

    messages.success(request, f"Route '{route.route_name}' approved successfully!")
    return redirect('adminpanel:admin_route_approvals')


@login_required
def reject_route(request, route_id):
    if not request.user.is_superuser:
        return redirect('login')

    route = get_object_or_404(Route, id=route_id)
    
    if request.method == "POST":
        reason = request.POST.get("reason", "")
        route.verification_status = 'rejected'
        route.rejection_reason = reason
        route.save()
        messages.error(request, f"Route '{route.route_name}' rejected.")
        return redirect('adminpanel:admin_route_approvals')
    
    return render(request, 'adminpanel/reject_route.html', {'route': route})


@login_required
def route_approvals(request):
    if not request.user.is_superuser:
        return redirect('login')

    route_id = request.GET.get('route_id')
    pending_routes = Route.objects.filter(verification_status='pending').order_by('-created_at')
    selected_route = None
    
    if route_id:
        selected_route = get_object_or_404(Route, id=route_id)

    context = {
        'pending_routes': pending_routes,
        'selected_route': selected_route,
        'active_page': 'routes',
        'pending_routes_count': pending_routes.count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/route_approvals.html', context)


@login_required
def admin_route_approvals(request):
    if not request.user.is_superuser:
        return redirect('login')

    route_id = request.GET.get('route_id')
    pending_routes = Route.objects.filter(verification_status='pending').order_by('-created_at')
    selected_route = None
    
    if route_id:
        selected_route = get_object_or_404(Route, id=route_id)

    context = {
        'pending_routes': pending_routes,
        'selected_route': selected_route,
        'active_page': 'routes',
        'pending_routes_count': pending_routes.count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/route_approvals.html', context)


@login_required
def admin_approved_routes(request):
    if not request.user.is_superuser:
        return redirect('login')
    
    approved_routes = Route.objects.filter(verification_status='approved').order_by('-created_at')
    
    context = {
        'approved_routes': approved_routes,
        'active_page': 'approved_routes',
        'pending_routes_count': Route.objects.filter(verification_status='pending').count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/approved_routes.html', context)


@login_required
def admin_route_detail(request, route_id):
    if not request.user.is_superuser:
        return redirect('login')
    
    route = get_object_or_404(Route, id=route_id)
    
    context = {
        'route': route,
        'active_page': 'routes',
        'pending_routes_count': Route.objects.filter(verification_status='pending').count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/route_detail.html', context)


# ==================== OWNER APPROVALS ====================

@login_required
def approve_owner(request, operator_id):
    if not request.user.is_superuser:
        return redirect('login')

    operator = get_object_or_404(BusOperator, id=operator_id)
    operator.verification_status = 'approved'
    operator.save()

    messages.success(request, f"Owner '{operator.company_name}' approved successfully!")
    return redirect('adminpanel:admin_owner_approvals')


@login_required
def reject_owner(request, operator_id):
    if not request.user.is_superuser:
        return redirect('login')

    operator = get_object_or_404(BusOperator, id=operator_id)

    if request.method == "POST":
        reason = request.POST.get("reason", "")
        operator.verification_status = 'rejected'
        operator.rejection_reason = reason
        operator.save()
        messages.error(request, f"Owner '{operator.company_name}' rejected.")
        return redirect('adminpanel:admin_owner_approvals')

    return render(request, 'adminpanel/reject_owner.html', {'operator': operator})


@login_required
def admin_owner_approvals(request):
    if not request.user.is_superuser:
        return redirect('login')
    
    pending_owners = BusOperator.objects.filter(verification_status='pending').order_by('-created_at')
    
    # Get related data for each owner
    for owner in pending_owners:
        owner.routes_count = Route.objects.filter(owner=owner.owner).count()
        owner.buses_count = Bus.objects.filter(owner=owner.owner).count()
    
    context = {
        'pending_owners': pending_owners,
        'active_page': 'owners',
        'pending_routes_count': Route.objects.filter(verification_status='pending').count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': pending_owners.count(),
    }
    return render(request, 'adminpanel/owner_approvals.html', context)


@login_required
def admin_approved_owners(request):
    if not request.user.is_superuser:
        return redirect('login')
    
    approved_owners = BusOperator.objects.filter(verification_status='approved').order_by('-created_at')
    
    # Get related data for each owner
    for owner in approved_owners:
        owner.routes_count = Route.objects.filter(owner=owner.owner).count()
        owner.buses_count = Bus.objects.filter(owner=owner.owner).count()
    
    context = {
        'approved_owners': approved_owners,
        'active_page': 'approved_owners',
        'pending_routes_count': Route.objects.filter(verification_status='pending').count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/approved_owners.html', context)


@login_required
def admin_owner_detail(request, owner_id):
    if not request.user.is_superuser:
        return redirect('login')
    
    # FIXED: Use correct field name (BusOperator model)
    owner = get_object_or_404(BusOperator, id=owner_id)
    
    # Get all routes and buses by this owner
    owner_routes = Route.objects.filter(owner=owner.owner).order_by('-created_at')
    owner_buses = Bus.objects.filter(owner=owner.owner).order_by('-created_at')
    
    context = {
        'owner': owner,
        'owner_routes': owner_routes,
        'owner_buses': owner_buses,
        'active_page': 'owners',
        'pending_routes_count': Route.objects.filter(verification_status='pending').count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/owner_detail.html', context)


# ==================== COMPLAINTS ====================

@login_required
def admin_complaints(request):
    """Admin view to manage all complaints (excluding cancelled)"""
    
    if not request.user.is_superuser:
        return redirect('login')
    
    # Filter by status - EXCLUDE CANCELLED
    status_filter = request.GET.get('status', 'pending')
    
    # Base queryset - EXCLUDE cancelled complaints
    complaints = Complaint.objects.select_related(
        'traveller', 'bus', 'booking'
    ).exclude(status='cancelled').order_by('-created_at')
    
    # Apply status filter if not 'all'
    if status_filter != 'all':
        complaints = complaints.filter(status=status_filter)
    
    # Statistics - EXCLUDE CANCELLED from all counts
    total_pending = Complaint.objects.exclude(status='cancelled').filter(status='pending').count()
    total_in_progress = Complaint.objects.exclude(status='cancelled').filter(status='in_progress').count()
    total_resolved = Complaint.objects.exclude(status='cancelled').filter(status='resolved').count()
    total_rejected = Complaint.objects.exclude(status='cancelled').filter(status='rejected').count()
    
    context = {
        'complaints': complaints,
        'status_filter': status_filter,
        'total_pending': total_pending,
        'total_in_progress': total_in_progress,
        'total_resolved': total_resolved,
        'total_rejected': total_rejected,
        'active_page': 'complaints',
        'pending_routes_count': Route.objects.filter(verification_status='pending').count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/complaints.html', context)


@login_required
def admin_complaint_detail(request, complaint_id):
    """Admin view to handle a specific complaint"""
    
    if not request.user.is_superuser:
        return redirect('login')
    
    complaint = get_object_or_404(
        Complaint.objects.select_related('traveller', 'bus', 'booking__schedule'),
        id=complaint_id
    )
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'update_status':
            complaint.status = request.POST.get('status')
            complaint.admin_notes = request.POST.get('admin_notes', complaint.admin_notes)
            
            if complaint.status == 'resolved':
                complaint.resolved_at = timezone.now()
            
            complaint.save()
            messages.success(request, f"Complaint status updated to {complaint.get_status_display()}")
            
        elif action == 'assign':
            # Future: assign to specific admin
            pass
            
        return redirect('adminpanel:admin_complaint_detail', complaint_id=complaint.id)
    
    context = {
        'complaint': complaint,
        'active_page': 'complaints',
        'pending_routes_count': Route.objects.filter(verification_status='pending').count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/complaint_detail.html', context)


# ==================== CONCESSIONS ====================

def generate_concession_qr(concession):
    """Generate QR code for concession card"""
    
    qr_data = f"""
    BUSEASE CONCESSION CARD
    ========================
    Card No: {concession.card_number}
    Name: {concession.full_name}
    Type: {concession.get_card_type_display()}
    DOB: {concession.date_of_birth}
    Valid From: {concession.valid_from}
    Valid Until: {concession.valid_until}
    """
    
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(qr_data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    
    filename = f"concession_{concession.id}_{concession.full_name.replace(' ', '_')}.png"
    concession.qr_code.save(filename, ContentFile(buffer.getvalue()), save=False)
    return concession.qr_code


@login_required
def admin_concessions(request):
    """Admin view to manage concession applications"""
    
    if not request.user.is_superuser:
        return redirect('login')
    
    # Filter by status
    status_filter = request.GET.get('status', 'pending')
    concessions = ConcessionCard.objects.all().order_by('-applied_date')
    
    if status_filter != 'all':
        concessions = concessions.filter(status=status_filter)
    
    # Statistics
    total_pending = ConcessionCard.objects.filter(status='pending').count()
    total_approved = ConcessionCard.objects.filter(status='approved').count()
    total_rejected = ConcessionCard.objects.filter(status='rejected').count()
    
    context = {
        'concessions': concessions,
        'status_filter': status_filter,
        'total_pending': total_pending,
        'total_approved': total_approved,
        'total_rejected': total_rejected,
        'active_page': 'concessions',
        'pending_routes_count': Route.objects.filter(verification_status='pending').count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/concessions.html', context)


@login_required
def admin_concession_detail(request, concession_id):
    """Admin view to review and verify concession application"""
    
    if not request.user.is_superuser:
        return redirect('login')
    
    concession = get_object_or_404(ConcessionCard, id=concession_id)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'approve':
            # Update status
            concession.status = 'approved'
            concession.reviewed_by = request.user
            concession.reviewed_date = timezone.now()
            
            # Generate card number
            concession.card_number = concession.generate_card_number()
            
            # Set validity (1 year from approval)
            concession.valid_from = date.today()
            concession.valid_until = date.today() + timedelta(days=365)
            
            # Add admin notes
            concession.admin_notes = request.POST.get('admin_notes', '')
            
            # Generate QR code
            generate_concession_qr(concession)
            
            concession.save()
            messages.success(request, f"Concession approved for {concession.full_name}")
            
        elif action == 'reject':
            concession.status = 'rejected'
            concession.reviewed_by = request.user
            concession.reviewed_date = timezone.now()
            concession.rejection_reason = request.POST.get('rejection_reason')
            concession.admin_notes = request.POST.get('admin_notes', '')
            concession.save()
            messages.warning(request, f"Concession rejected for {concession.full_name}")
        
        return redirect('adminpanel:admin_concessions')
    
    context = {
        'concession': concession,
        'active_page': 'concessions',
        'pending_routes_count': Route.objects.filter(verification_status='pending').count(),
        'pending_buses_count': Bus.objects.filter(verification_status='pending').count(),
        'pending_owners_count': BusOperator.objects.filter(verification_status='pending').count(),
    }
    return render(request, 'adminpanel/concession_detail.html', context)