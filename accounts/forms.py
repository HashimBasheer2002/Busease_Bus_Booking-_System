# accounts/forms.py

from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User, BusOperator, Bus, BusDocuments
from traveller.models import Profile
from .models import Route

# Traveller Registration Form
class TravellerRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']
    
    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
        return user


# Bus Owner Registration Form
class OwnerRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)
    company_name = forms.CharField(max_length=200)
    license_number = forms.CharField(max_length=100)
    license_document = forms.FileField()
    phone_number = forms.CharField(max_length=15)
    office_address = forms.CharField(widget=forms.Textarea)

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']
    
    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            
            # Create BusOperator profile
            BusOperator.objects.create(
                user=user,
                company_name=self.cleaned_data['company_name'],
                license_number=self.cleaned_data['license_number'],
                license_document=self.cleaned_data['license_document'],
                phone_number=self.cleaned_data['phone_number'],
                office_address=self.cleaned_data['office_address']
            )
        return user


# Traveller Profile Form
class TravellerProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['photo', 'phone', 'occupation', 'bio']
        widgets = {
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter phone number'}),
            'occupation': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter your occupation'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Tell us about yourself'}),
        }


# Bus Form
class BusForm(forms.ModelForm):
    class Meta:
        model = Bus
        fields = ['bus_name', 'bus_number', 'bus_type', 'total_seats', 'route']


# Bus Document Form
class BusDocumentForm(forms.ModelForm):
    class Meta:
        model = BusDocuments
        fields = ['rc_book', 'insurance', 'permit', 'pollution_certificate']


# Route Form
class RouteForm(forms.ModelForm):
    class Meta:
        model = Route
        fields = ['route_name', 'source_name', 'destination_name', 
                 'source_lat', 'source_lng', 'destination_lat', 'destination_lng']
        widgets = {
            'source_lat': forms.HiddenInput(attrs={'id': 'id_source_lat'}),
            'source_lng': forms.HiddenInput(attrs={'id': 'id_source_lng'}),
            'destination_lat': forms.HiddenInput(attrs={'id': 'id_destination_lat'}),
            'destination_lng': forms.HiddenInput(attrs={'id': 'id_destination_lng'}),
            'route_name': forms.TextInput(attrs={
                'class': 'form-control', 
                'placeholder': 'Enter route name',
                'id': 'id_route_name',
                'required': True
            }),
            'source_name': forms.TextInput(attrs={
                'class': 'form-control', 
                'placeholder': 'Enter source city/place',
                'id': 'id_source_name',
                'required': True
            }),
            'destination_name': forms.TextInput(attrs={
                'class': 'form-control', 
                'placeholder': 'Enter destination city/place',
                'id': 'id_destination_name',
                'required': True
            }),
        }

from django import forms
from traveller.models import Schedule

class ScheduleForm(forms.ModelForm):
    class Meta:
        model = Schedule
        fields = ['bus', 'departure_time', 'arrival_time', 'days_of_week', 'fare']

    days_of_week = forms.MultipleChoiceField(
        choices=[
            (0, 'Monday'),
            (1, 'Tuesday'),
            (2, 'Wednesday'),
            (3, 'Thursday'),
            (4, 'Friday'),
            (5, 'Saturday'),
            (6, 'Sunday'),
        ],
        widget=forms.CheckboxSelectMultiple
    )