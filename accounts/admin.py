from django.contrib import admin
from .models import User, BusOperator,Bus

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'role', 'is_staff', 'is_active')
    list_filter = ('role', 'is_staff', 'is_active')
    search_fields = ('username', 'email')

@admin.register(BusOperator)
class BusOperatorAdmin(admin.ModelAdmin):
    list_display = ('company_name', 'owner', 'verification_status', 'phone_number')
    list_filter = ('verification_status',)
    search_fields = ('company_name', 'owner__username')


admin.site.register(Bus)