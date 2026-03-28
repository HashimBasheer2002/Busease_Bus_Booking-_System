# traveller/models.py

from django.db import models
from django.conf import settings
from django.utils import timezone
from datetime import date, timedelta
import random
import string
import uuid
from accounts.models import Bus


# ==================== PROFILE MODEL ====================
class Profile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile"
    )
    photo = models.ImageField(upload_to='profile_photos/', blank=True, null=True)
    job = models.CharField(max_length=100, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    phone = models.CharField(max_length=15, blank=True, null=True)
    occupation = models.CharField(max_length=100, blank=True, null=True)
    bio = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Profile"
        verbose_name_plural = "Profiles"
        db_table = 'traveller_profile'

    def __str__(self):
        return f"{self.user.username} Profile"


# ==================== COMPLAINT MODEL - FIXED ====================
class Complaint(models.Model):
    COMPLAINT_TYPES = (
        ('bus_condition', 'Bus Condition'),
        ('driver_behavior', 'Driver Behavior'),
        ('staff_behavior', 'Staff Behavior'),
        ('cleanliness', 'Cleanliness'),
        ('delay', 'Delay/Cancellation'),
        ('overcrowding', 'Overcrowding'),
        ('fare_issue', 'Fare/Payment Issue'),
        ('lost_found', 'Lost & Found'),
        ('safety', 'Safety Concern'),
        ('other', 'Other'),
    )
    
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
        ('rejected', 'Rejected'),
    )
    
    traveller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='traveller_complaints'  # FIXED: Changed to avoid clash with accounts app
    )
    
    bus = models.ForeignKey(
        'accounts.Bus',  # FIXED: Correct reference to accounts app
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='traveller_complaints'  # FIXED: Changed to avoid clash
    )
    
    booking = models.ForeignKey(
        'Booking',  # This will reference the Booking model below
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='complaints'
    )
    
    complaint_type = models.CharField(max_length=50, choices=COMPLAINT_TYPES, default='other')
    subject = models.CharField(max_length=200)
    description = models.TextField()
    
    photo_1 = models.ImageField(upload_to='complaints/photos/', blank=True, null=True)
    photo_2 = models.ImageField(upload_to='complaints/photos/', blank=True, null=True)
    photo_3 = models.ImageField(upload_to='complaints/photos/', blank=True, null=True)
    video = models.FileField(upload_to='complaints/videos/', blank=True, null=True)
    
    travel_date = models.DateField(null=True, blank=True)
    bus_number = models.CharField(max_length=50, blank=True)
    route_details = models.TextField(blank=True)
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    admin_notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        db_table = 'traveller_complaint'
    
    def __str__(self):
        return f"Complaint #{self.id} - {self.traveller.username}"


# ==================== SCHEDULE MODEL - FIXED ====================
# traveller/models.py

class Schedule(models.Model):
    """Bus schedule for different days/times"""
    bus = models.ForeignKey(
        'accounts.Bus',
        on_delete=models.CASCADE,
        related_name='schedules'  # ✅ Changed to 'schedules' for bus.schedules access
    )
    departure_time = models.TimeField()
    arrival_time = models.TimeField()
    fare = models.DecimalField(max_digits=10, decimal_places=2)
    
    DAYS_OF_WEEK = (
        (0, 'Monday'), (1, 'Tuesday'), (2, 'Wednesday'),
        (3, 'Thursday'), (4, 'Friday'), (5, 'Saturday'), (6, 'Sunday'),
    )
    
    days_of_week = models.JSONField(
        default=list, 
        blank=True,
        help_text="List of days this schedule runs (0=Monday to 6=Sunday)"
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'traveller_schedule'
        ordering = ['departure_time']
        indexes = [
            models.Index(fields=['bus', 'is_active']),
            models.Index(fields=['departure_time']),
        ]
    
    def __str__(self):
        return f"{self.bus.bus_name} - {self.departure_time.strftime('%H:%M')}"
    
    def get_days_display(self):
        """Get human-readable days display"""
        days_map = {
            0: 'Mon', 1: 'Tue', 2: 'Wed', 3: 'Thu',
            4: 'Fri', 5: 'Sat', 6: 'Sun'
        }
        if not self.days_of_week:
            return 'No days selected'
        return ', '.join([days_map.get(day, str(day)) for day in self.days_of_week])
    
    def is_running_on(self, date_obj):
        """Check if schedule runs on a given date"""
        if not self.days_of_week:
            return False
        weekday = date_obj.weekday()
        return weekday in self.days_of_week
    
    def get_available_seats(self, travel_date):
        """Get available seats for a given travel date"""
        from traveller.models import Booking
        booked_seats = Booking.objects.filter(
            schedule=self,
            travel_date=travel_date,
            status='confirmed'
        ).count()
        return self.bus.total_seats - booked_seats

# ==================== BOOKING MODEL - FIXED ====================
class Booking(models.Model):
    STATUS_CHOICES = (
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
        ('completed', 'Completed'),
        ('pending', 'Pending'),
    )
    
    traveller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='traveller_bookings'  # FIXED: Changed to avoid clash
    )
    
    schedule = models.ForeignKey(
        Schedule,
        on_delete=models.CASCADE,
        related_name='traveller_bookings'
    )
    
    travel_date = models.DateField()
    booking_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='confirmed')
    fare = models.DecimalField(max_digits=10, decimal_places=2)
    payment_status = models.CharField(max_length=20, default='pending')
    
    # FIXED: Removed seat field and related unique_together
    seat_numbers = models.JSONField(default=list, blank=True, help_text="List of seat numbers booked")
    total_passengers = models.IntegerField(default=1)
    
    class Meta:
        db_table = 'traveller_booking'
        # FIXED: Removed the invalid unique_together that referenced 'seat'
        # If needed, use this instead:
        # unique_together = ['schedule', 'travel_date']  # Prevents multiple bookings for same schedule on same day
    
    def __str__(self):
        return f"{self.traveller.username} - {self.travel_date}"


# ==================== USER LOCATION MODEL ====================
class UserLocation(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='locations'
    )
    latitude = models.FloatField()
    longitude = models.FloatField()
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'traveller_userlocation'
        unique_together = ['user']
    
    def __str__(self):
        return f"{self.user.username} - ({self.latitude}, {self.longitude})"


# ==================== BUS LOCATION MODEL ====================
class BusLocation(models.Model):
    bus = models.ForeignKey(
        'accounts.Bus',  # FIXED: Correct reference to accounts app
        on_delete=models.CASCADE,
        related_name='traveller_locations'
    )
    latitude = models.FloatField()
    longitude = models.FloatField()
    current_route_point = models.CharField(max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'traveller_buslocation'
    
    def __str__(self):
        return f"{self.bus.bus_name} - ({self.latitude}, {self.longitude})"


# ==================== CONCESSION CARD MODEL ====================
class ConcessionCard(models.Model):
    CARD_TYPES = (
        ('student', 'Student Concession'),
        ('senior', 'Senior Citizen'),
        ('disabled', 'Disabled Person'),
        ('income', 'Low Income'),
    )
    
    STATUS_CHOICES = (
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('expired', 'Expired'),
        ('active', 'Active'),
        ('suspended', 'Suspended'),
    )
    
    GENDER_CHOICES = (
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
        ('prefer_not_to_say', 'Prefer not to say'),
    )

    selected_categories = models.JSONField(default=list, blank=True)
    reason_description = models.TextField(blank=True, null=True)
    
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='concession_applications'
    )
    card_type = models.CharField(max_length=20, choices=CARD_TYPES)
    card_number = models.CharField(max_length=50, blank=True, null=True, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    full_name = models.CharField(max_length=200)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=20, choices=GENDER_CHOICES)
    phone_number = models.CharField(max_length=15)
    email = models.EmailField()
    alternate_phone = models.CharField(max_length=15, blank=True, default='')
    address = models.TextField()
    
    source = models.CharField(max_length=100)
    destination = models.CharField(max_length=100)
    preferred_route = models.CharField(max_length=200, blank=True)
    
    institution_name = models.CharField(max_length=200, blank=True)
    student_id = models.CharField(max_length=50, blank=True)
    course = models.CharField(max_length=100, blank=True)
    year_of_study = models.CharField(max_length=20, blank=True)
    
    age_proof_type = models.CharField(max_length=50, blank=True, choices=[
        ('aadhar', 'Aadhar Card'),
        ('voter', 'Voter ID'),
        ('birth', 'Birth Certificate'),
        ('pension', 'Pension Document'),
        ('passport', 'Passport'),
    ])
    age_proof_number = models.CharField(max_length=100, blank=True)
    
    disability_type = models.CharField(max_length=100, blank=True, choices=[
        ('locomotor', 'Locomotor Disability'),
        ('visual', 'Visual Impairment'),
        ('hearing', 'Hearing Impairment'),
        ('speech', 'Speech Disability'),
        ('intellectual', 'Intellectual Disability'),
        ('mental', 'Mental Illness'),
        ('multiple', 'Multiple Disabilities'),
    ])
    disability_percentage = models.IntegerField(null=True, blank=True)
    udid_number = models.CharField(max_length=100, blank=True)
    disability_authority = models.CharField(max_length=200, blank=True)
    
    occupation = models.CharField(max_length=100, blank=True)
    monthly_income = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    family_members = models.IntegerField(null=True, blank=True)
    bpl_card_number = models.CharField(max_length=50, blank=True)
    ration_card_type = models.CharField(max_length=50, blank=True, choices=[
        ('bpl', 'BPL'),
        ('aay', 'AAY'),
        ('phh', 'PHH'),
        ('aphl', 'APHL'),
    ])
    
    photo = models.FileField(upload_to='concession/photos/%Y/%m/')
    id_proof = models.FileField(upload_to='concession/id_proof/%Y/%m/')
    address_proof = models.FileField(upload_to='concession/address_proof/%Y/%m/', blank=True, null=True)
    student_id_proof = models.FileField(upload_to='concession/student/%Y/%m/', blank=True, null=True)
    age_proof = models.FileField(upload_to='concession/age_proof/%Y/%m/', blank=True, null=True)
    disability_certificate = models.FileField(upload_to='concession/disability/%Y/%m/', blank=True, null=True)
    income_certificate = models.FileField(upload_to='concession/income/%Y/%m/', blank=True, null=True)
    
    valid_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    qr_code = models.ImageField(upload_to='concession/qrcodes/%Y/%m/', blank=True, null=True)
    
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_concessions'
    )
    rejection_reason = models.TextField(blank=True)
    admin_notes = models.TextField(blank=True)
    
    applied_date = models.DateTimeField(auto_now_add=True)
    reviewed_date = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-applied_date']
        db_table = 'traveller_concessioncard'
        indexes = [
            models.Index(fields=['card_number']),
            models.Index(fields=['status']),
            models.Index(fields=['applied_date']),
            models.Index(fields=['card_type']),
        ]
    
    def __str__(self):
        return f"{self.card_number or 'Pending'} - {self.full_name}"
    
    def save(self, *args, **kwargs):
        if not self.card_number and self.status == 'approved':
            self.card_number = self.generate_card_number()
        
        if self.status == 'approved' and not self.valid_from:
            self.valid_from = timezone.now().date()
            if not self.valid_until:
                self.valid_until = self.valid_from + timedelta(days=365)
        
        if self.status == 'approved' and not self.qr_code:
            self.generate_qr_code()
        
        super().save(*args, **kwargs)
    
    def generate_card_number(self):
        from datetime import datetime
        prefix = {'student': 'STU', 'senior': 'SNR', 'disabled': 'DIV', 'income': 'INC'}
        year = datetime.now().strftime('%y')
        month = datetime.now().strftime('%m')
        day = datetime.now().strftime('%d')
        random_num = ''.join(random.choices(string.digits, k=4))
        unique_id = str(uuid.uuid4())[:4].upper()
        card_number = f"{prefix.get(self.card_type, 'CON')}{year}{month}{day}{random_num}{unique_id}"
        
        while ConcessionCard.objects.filter(card_number=card_number).exists():
            random_num = ''.join(random.choices(string.digits, k=4))
            unique_id = str(uuid.uuid4())[:4].upper()
            card_number = f"{prefix.get(self.card_type, 'CON')}{year}{month}{day}{random_num}{unique_id}"
        return card_number
    
    def generate_qr_code(self):
        try:
            import qrcode
            from io import BytesIO
            from django.core.files.base import ContentFile
            
            qr_data = f"""
            BusEase Concession Card
            Card Number: {self.card_number}
            Name: {self.full_name}
            Type: {self.get_card_type_display()}
            Valid Until: {self.valid_until}
            """
            
            qr = qrcode.QRCode(version=1, box_size=10, border=5)
            qr.add_data(qr_data)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buffer = BytesIO()
            img.save(buffer, format='PNG')
            self.qr_code.save(f'qr_{self.card_number}.png', ContentFile(buffer.getvalue()), save=False)
        except ImportError:
            pass
    
    @property
    def age(self):
        if not self.date_of_birth:
            return 0
        today = date.today()
        return today.year - self.date_of_birth.year - (
            (today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day)
        )
    
    def get_discount_percentage(self):
        discounts = {'student': 50, 'senior': 50, 'disabled': 75, 'income': 50}
        return discounts.get(self.card_type, 0)
    
    def is_valid(self):
        if self.status != 'approved':
            return False
        if not self.valid_from or not self.valid_until:
            return False
        today = timezone.now().date()
        return self.valid_from <= today <= self.valid_until
    
    def days_remaining(self):
        if not self.is_valid():
            return 0
        return (self.valid_until - timezone.now().date()).days
    
    def can_renew(self):
        if self.status == 'approved' and self.valid_until:
            days_left = (self.valid_until - date.today()).days
            return 0 <= days_left <= 30
        return False
    
    def renew(self):
        if self.can_renew():
            old_valid_from = self.valid_from
            old_valid_until = self.valid_until
            self.valid_from = date.today()
            self.valid_until = date.today() + timedelta(days=365)
            self.save()
            ConcessionRenewal.objects.create(
                concession=self,
                previous_valid_from=old_valid_from,
                previous_valid_until=old_valid_until,
                new_valid_from=self.valid_from,
                new_valid_until=self.valid_until,
                renewed_by='user'
            )
            return True
        return False
    
    def approve(self, admin_user):
        self.status = 'approved'
        self.reviewed_by = admin_user
        self.reviewed_date = timezone.now()
        self.valid_from = timezone.now().date()
        self.valid_until = self.valid_from + timedelta(days=365)
        self.card_number = self.generate_card_number()
        self.generate_qr_code()
        self.save()


# ==================== CONCESSION RENEWAL MODEL ====================
class ConcessionRenewal(models.Model):
    concession = models.ForeignKey(
        ConcessionCard,
        on_delete=models.CASCADE,
        related_name='renewals'
    )
    renewed_date = models.DateTimeField(auto_now_add=True)
    previous_valid_from = models.DateField()
    previous_valid_until = models.DateField()
    new_valid_from = models.DateField()
    new_valid_until = models.DateField()
    renewed_by = models.CharField(max_length=100, blank=True)
    
    class Meta:
        ordering = ['-renewed_date']
        db_table = 'traveller_concessionrenewal'
    
    def __str__(self):
        return f"{self.concession.card_number} renewed on {self.renewed_date.strftime('%d %b %Y')}"