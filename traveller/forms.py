# forms.py

from django import forms
from .models import ConcessionCard
from django.core.validators import MinValueValidator, MaxValueValidator

class ConcessionApplicationForm(forms.ModelForm):
    # Remove the concession_categories field since we're handling it manually
    # We'll handle categories separately in the view
    
    class Meta:
        model = ConcessionCard
        fields = [
            'full_name', 'date_of_birth', 'gender', 'phone_number', 'email',
            'alternate_phone', 'address', 'source', 'destination', 'preferred_route',
            'institution_name', 'student_id', 'course', 'year_of_study',
            'age_proof_type', 'age_proof_number',
            'disability_type', 'disability_percentage', 'udid_number', 'disability_authority',
            'occupation', 'monthly_income', 'family_members', 'ration_card_type', 'bpl_card_number',
            'photo', 'id_proof', 'student_id_proof', 'age_proof',
            'disability_certificate', 'income_certificate', 'address_proof'
        ]
        widgets = {
            'date_of_birth': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'address': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'institution_name': forms.TextInput(attrs={'class': 'form-control'}),
            'student_id': forms.TextInput(attrs={'class': 'form-control'}),
            'course': forms.TextInput(attrs={'class': 'form-control'}),
            'year_of_study': forms.Select(attrs={'class': 'form-control'}, choices=[
                ('', 'Select Year'),
                ('1', '1st Year'),
                ('2', '2nd Year'),
                ('3', '3rd Year'),
                ('4', '4th Year'),
                ('5', '5th Year'),
            ]),
            'age_proof_type': forms.Select(attrs={'class': 'form-control'}, choices=[
                ('', 'Select Document Type'),
                ('aadhar', 'Aadhar Card'),
                ('voter', 'Voter ID'),
                ('birth', 'Birth Certificate'),
                ('pension', 'Pension Document'),
                ('passport', 'Passport'),
            ]),
            'age_proof_number': forms.TextInput(attrs={'class': 'form-control'}),
            'disability_type': forms.Select(attrs={'class': 'form-control'}, choices=[
                ('', 'Select Type'),
                ('locomotor', 'Locomotor Disability'),
                ('visual', 'Visual Impairment'),
                ('hearing', 'Hearing Impairment'),
                ('speech', 'Speech Disability'),
                ('intellectual', 'Intellectual Disability'),
                ('mental', 'Mental Illness'),
                ('multiple', 'Multiple Disabilities'),
            ]),
            'disability_percentage': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 100}),
            'udid_number': forms.TextInput(attrs={'class': 'form-control'}),
            'disability_authority': forms.TextInput(attrs={'class': 'form-control'}),
            'occupation': forms.TextInput(attrs={'class': 'form-control'}),
            'monthly_income': forms.NumberInput(attrs={'class': 'form-control', 'step': 1000}),
            'family_members': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'ration_card_type': forms.Select(attrs={'class': 'form-control'}, choices=[
                ('', 'Select Type'),
                ('bpl', 'BPL (Below Poverty Line)'),
                ('aay', 'AAY (Antyodaya Anna Yojana)'),
                ('phh', 'PHH (Priority Household)'),
                ('aphl', 'APHL (Above Poverty Line)'),
            ]),
            'bpl_card_number': forms.TextInput(attrs={'class': 'form-control'}),
            'source': forms.TextInput(attrs={'class': 'form-control'}),
            'destination': forms.TextInput(attrs={'class': 'form-control'}),
            'preferred_route': forms.TextInput(attrs={'class': 'form-control'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Make common fields required
        common_required = ['full_name', 'date_of_birth', 'gender', 'phone_number', 
                          'email', 'address', 'source', 'destination']
        for field in common_required:
            self.fields[field].required = True
        
        # Initially make category-specific fields not required
        category_specific = ['institution_name', 'student_id', 'course', 'year_of_study',
                             'age_proof_type', 'age_proof_number', 'disability_type',
                             'disability_percentage', 'udid_number', 'disability_authority',
                             'occupation', 'monthly_income', 'family_members', 'bpl_card_number',
                             'ration_card_type']
        for field in category_specific:
            self.fields[field].required = False
    
    def clean_photo(self):
        photo = self.cleaned_data.get('photo')
        if photo:
            if photo.size > 2 * 1024 * 1024:
                raise forms.ValidationError("Photo size must be less than 2MB")
            if not photo.content_type in ['image/jpeg', 'image/png', 'image/jpg']:
                raise forms.ValidationError("Only JPG and PNG images are allowed")
        return photo
    
    def clean_id_proof(self):
        id_proof = self.cleaned_data.get('id_proof')
        if id_proof:
            if id_proof.size > 5 * 1024 * 1024:
                raise forms.ValidationError("ID proof size must be less than 5MB")
        return id_proof