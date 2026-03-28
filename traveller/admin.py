# traveller/admin.py

from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from .models import ConcessionCard, ConcessionRenewal


@admin.register(ConcessionRenewal)
class ConcessionRenewalAdmin(admin.ModelAdmin):
    list_display = ['concession_display', 'renewed_date', 'previous_valid_until', 'new_valid_until']
    list_filter = ['renewed_date']
    search_fields = ['concession__card_number', 'concession__full_name']
    date_hierarchy = 'renewed_date'
    
    def concession_display(self, obj):
        """Display concession without hash"""
        if obj.concession.card_number:
            return f"{obj.concession.card_number} - {obj.concession.full_name}"
        return f"Application {obj.concession.id} - {obj.concession.full_name}"
    concession_display.short_description = 'Concession Card'
    
    fieldsets = (
        ('Card Information', {
            'fields': ('concession',)
        }),
        ('Validity Period', {
            'fields': ('previous_valid_from', 'previous_valid_until', 'new_valid_from', 'new_valid_until')
        }),
        ('Renewal Details', {
            'fields': ('renewed_date', 'renewed_by')
        }),
    )


@admin.register(ConcessionCard)
class ConcessionCardAdmin(admin.ModelAdmin):
    # Remove 'id' from list_display to avoid hash
    list_display = ['application_number', 'card_number', 'full_name', 'card_type', 'status_badge', 'applied_date']
    list_filter = ['status', 'card_type', 'applied_date']
    search_fields = ['card_number', 'full_name', 'email', 'phone_number']
    readonly_fields = ['applied_date', 'id']
    
    # Customize how application number displays
    def application_number(self, obj):
        """Display application number without hash - using formatted ID"""
        return f"APP-{obj.id:06d}"
    application_number.short_description = 'Application ID'
    application_number.admin_order_field = 'id'
    
    # Customize card number display
    def card_number_display(self, obj):
        """Display card number without hash"""
        if obj.card_number:
            return obj.card_number
        return 'Not Generated'
    card_number_display.short_description = 'Card Number'
    
    # Status with colored badge
    def status_badge(self, obj):
        """Status with colored badge"""
        colors = {
            'pending': 'warning',
            'approved': 'success',
            'rejected': 'danger',
            'active': 'info',
            'expired': 'secondary',
            'suspended': 'dark',
        }
        color = colors.get(obj.status, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color,
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    status_badge.admin_order_field = 'status'
    
    # Custom fieldsets without hash
    fieldsets = (
        ('Application Information', {
            'fields': ('id', 'full_name', 'email', 'phone_number', 'date_of_birth', 'gender', 'address')
        }),
        ('Concession Details', {
            'fields': ('card_type', 'selected_categories', 'reason_description', 'status')
        }),
        ('Card Details', {
            'fields': ('card_number', 'valid_from', 'valid_until', 'qr_code'),
            'classes': ('collapse',)
        }),
        ('Route Information', {
            'fields': ('source', 'destination', 'preferred_route'),
            'classes': ('collapse',)
        }),
        ('Category Specific Details', {
            'fields': (
                'institution_name', 'student_id', 'course', 'year_of_study',
                'age_proof_type', 'age_proof_number',
                'disability_type', 'disability_percentage', 'udid_number', 'disability_authority',
                'occupation', 'monthly_income', 'family_members', 'ration_card_type', 'bpl_card_number'
            ),
            'classes': ('collapse',)
        }),
        ('Documents', {
            'fields': ('photo', 'id_proof', 'student_id_proof', 'age_proof',
                      'disability_certificate', 'income_certificate', 'address_proof'),
            'classes': ('collapse',)
        }),
        ('Admin Review', {
            'fields': ('admin_notes', 'rejection_reason', 'reviewed_by', 'reviewed_date'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('applied_date',),
            'classes': ('collapse',)
        }),
    )
    
    # Custom actions
    actions = ['approve_applications', 'reject_applications', 'generate_card_numbers']
    
    def approve_applications(self, request, queryset):
        """Approve selected applications"""
        count = 0
        for app in queryset.filter(status='pending'):
            try:
                app.approve(request.user)
                count += 1
            except Exception as e:
                self.message_user(request, f"Error approving {app.id}: {e}", level='ERROR')
        self.message_user(request, f'{count} applications approved successfully.')
    approve_applications.short_description = 'Approve selected applications'
    
    def reject_applications(self, request, queryset):
        """Reject selected applications"""
        count = 0
        for app in queryset:
            if app.status == 'pending':
                app.status = 'rejected'
                app.reviewed_by = request.user
                app.reviewed_date = timezone.now()
                app.save()
                count += 1
        self.message_user(request, f'{count} applications rejected.')
    reject_applications.short_description = 'Reject selected applications'
    
    def generate_card_numbers(self, request, queryset):
        """Generate card numbers for approved applications"""
        count = 0
        for app in queryset.filter(status='approved', card_number__isnull=True):
            app.card_number = app.generate_card_number()
            app.save()
            count += 1
        self.message_user(request, f'Card numbers generated for {count} applications.')
    generate_card_numbers.short_description = 'Generate card numbers'
    
    # Customize list display with better formatting
    def get_list_display(self, request):
        """Customize list display based on user"""
        return ['application_number', 'card_number', 'full_name', 'card_type', 'status_badge', 'applied_date']
    
    # Add custom search
    def get_search_results(self, request, queryset, search_term):
        """Custom search to include application number"""
        queryset, use_distinct = super().get_search_results(request, queryset, search_term)
        
        # Search by application ID (without APP- prefix)
        if search_term and search_term.startswith('APP-'):
            try:
                app_id = int(search_term.replace('APP-', ''))
                queryset |= self.model.objects.filter(id=app_id)
            except ValueError:
                pass
        
        return queryset, use_distinct