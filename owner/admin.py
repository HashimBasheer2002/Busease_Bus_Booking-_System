from django.contrib import admin
from accounts.models import Route
# Register your models here.
@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ('route_name', 'owner', 'source_name', 'destination_name', 'verification_status', 'created_at')
    list_filter = ('verification_status', 'created_at')
    search_fields = ('route_name', 'source_name', 'destination_name', 'owner__username')
    readonly_fields = ('created_at', 'updated_at', 'route_path', 'stops')
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('route_name', 'owner', 'verification_status')
        }),
        ('Route Points', {
            'fields': ('source_name', 'source_lat', 'source_lng', 'destination_name', 'destination_lat', 'destination_lng')
        }),
        ('Route Details', {
            'fields': ('total_distance_km', 'estimated_duration_minutes')
        }),
        ('Advanced Data (JSON)', {
            'fields': ('route_path', 'stops'),
            'classes': ('collapse',),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )
    
    actions = ['approve_routes', 'reject_routes']
    
    def approve_routes(self, request, queryset):
        queryset.update(verification_status='approved')
        self.message_user(request, f"{queryset.count()} routes approved successfully.")
    approve_routes.short_description = "Approve selected routes"
    
    def reject_routes(self, request, queryset):
        queryset.update(verification_status='rejected')
        self.message_user(request, f"{queryset.count()} routes rejected.")
    reject_routes.short_description = "Reject selected routes"
