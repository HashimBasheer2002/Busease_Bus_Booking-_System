# accounts/models.py

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.conf import settings


# ==============================
# CUSTOM USER
# ==============================

class User(AbstractUser):
    ROLE_CHOICES = (
        ('traveller', 'Traveller'),
        ('owner', 'Bus Owner'),
        ('admin', 'Admin'),
    )

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='traveller')
    date_registered = models.DateTimeField(auto_now_add=True)
    
    # Profile fields
    photo = models.ImageField(upload_to='profile_photos/', blank=True, null=True)
    job = models.CharField(max_length=150, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    mail_notification = models.BooleanField(default=True)
    
    # Additional fields
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    address = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'accounts_user'
    
    def __str__(self):
        return f"{self.username} ({self.role})"


# ==============================
# BUS OPERATOR (Company Verification)
# ==============================

class BusOperator(models.Model):
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bus_operator_profile'
    )

    company_name = models.CharField(max_length=200)
    license_number = models.CharField(max_length=100)
    license_document = models.FileField(upload_to='licenses/')
    phone_number = models.CharField(max_length=15)
    office_address = models.TextField()
    rejection_reason = models.TextField(blank=True, null=True)

    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )

    verification_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'accounts_busoperator'

    def __str__(self):
        return self.company_name


# ==============================
# ROUTE
# ==============================

class Route(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="account_routes"
    )

    route_name = models.CharField(max_length=150)

    # Starting & Ending Points
    source_name = models.CharField(max_length=150)
    source_lat = models.FloatField()
    source_lng = models.FloatField()

    destination_name = models.CharField(max_length=150)
    destination_lat = models.FloatField()
    destination_lng = models.FloatField()

    # Full polyline path drawn from Leaflet
    route_path = models.JSONField(
        blank=True, null=True,
        help_text="Stores full polyline coordinates from Leaflet"
    )

    # Stops list
    stops = models.JSONField(
        blank=True,
        null=True,
        help_text="Stores intermediate stops with name & coordinates"
    )

    total_distance_km = models.FloatField(
        blank=True,
        null=True
    )

    estimated_duration_minutes = models.IntegerField(
        blank=True,
        null=True,
        help_text="Estimated travel time in minutes"
    )

    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )

    verification_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'accounts_route'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.route_name} ({self.source_name} → {self.destination_name})"


# ==============================
# STOP
# ==============================

class Stop(models.Model):
    name = models.CharField(max_length=150)
    latitude = models.FloatField()
    longitude = models.FloatField()

    class Meta:
        db_table = 'accounts_stop'

    def __str__(self):
        return self.name


# ==============================
# ROUTE STOP
# ==============================

class RouteStop(models.Model):
    route = models.ForeignKey(
        Route,
        on_delete=models.CASCADE,
        related_name='route_stops'
    )
    stop = models.ForeignKey(
        Stop,
        on_delete=models.CASCADE,
        related_name='stop_routes'
    )
    order = models.IntegerField()

    class Meta:
        db_table = 'accounts_route_stop'
        ordering = ['order']
        unique_together = ('route', 'order')

    def __str__(self):
        return f"{self.route.route_name} - {self.stop.name} ({self.order})"


# ==============================
# BUS
# ==============================

class Bus(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='account_buses'
    )
    
    route = models.ForeignKey(
        Route, 
        on_delete=models.CASCADE,
        related_name='account_route_buses'
    )

    bus_name = models.CharField(max_length=100)
    bus_number = models.CharField(max_length=20, unique=True)
    bus_type = models.CharField(max_length=50)
    total_seats = models.IntegerField()
    
    amenities = models.JSONField(
        default=dict,
        blank=True,
        help_text="Store amenities like AC, WiFi, Charging point etc."
    )
    
    is_active = models.BooleanField(default=True)

    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )

    verification_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'accounts_bus'

    def __str__(self):
        return f"{self.bus_name} ({self.bus_number})"


# ==============================
# SEAT
# ==============================

# accounts/models.py

class Seat(models.Model):
    """Seat model for buses"""
    bus = models.ForeignKey(
        'Bus',
        on_delete=models.CASCADE,
        related_name='seats'
    )
    seat_number = models.CharField(max_length=5)
    seat_type = models.CharField(
        max_length=20, 
        default='Standard',
        choices=[
            ('Standard', 'Standard'),
            ('Luxury', 'Luxury'),
            ('Sleeper', 'Sleeper'),
        ]
    )
    is_active = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'accounts_seat'
        unique_together = ['bus', 'seat_number']
    
    def __str__(self):
        return f"{self.bus.bus_number} - Seat {self.seat_number}"
    
# ==============================
# BUS DOCUMENTS
# ==============================

class BusDocuments(models.Model):
    bus = models.OneToOneField(
        Bus, 
        on_delete=models.CASCADE,
        related_name='account_documents'
    )

    rc_book = models.FileField(upload_to='bus_documents/rc/')
    insurance = models.FileField(upload_to='bus_documents/insurance/')
    permit = models.FileField(upload_to='bus_documents/permit/')
    pollution_certificate = models.FileField(upload_to='bus_documents/pollution/')
    
    rc_expiry_date = models.DateField(null=True, blank=True)
    insurance_expiry_date = models.DateField(null=True, blank=True)
    permit_expiry_date = models.DateField(null=True, blank=True)
    pollution_expiry_date = models.DateField(null=True, blank=True)

    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'accounts_busdocuments'

    def __str__(self):
        return f"Documents - {self.bus.bus_name}"


# ==============================
# SCHEDULE
# ==============================
