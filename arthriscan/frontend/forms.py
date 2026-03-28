from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import UserProfile


class SignUpForm(UserCreationForm):
    USER_TYPES = (
        ('doctor', 'Doctor/Healthcare Professional'),
        ('patient', 'Patient'),
    )
    
    email = forms.EmailField(max_length=254, required=True)
    user_type = forms.ChoiceField(choices=USER_TYPES, required=True)
    
    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2', 'user_type')

class UserProfileForm(forms.ModelForm):
    first_name = forms.CharField(max_length=30, required=False)
    last_name = forms.CharField(max_length=30, required=False)
    email = forms.EmailField(max_length=254, required=True)
    
    class Meta:
        model = UserProfile
        fields = ['phone', 'address']
    
    def __init__(self, *args, **kwargs):
        super(UserProfileForm, self).__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            user = self.instance.user
            self.fields['first_name'].initial = user.first_name
            self.fields['last_name'].initial = user.last_name
            self.fields['email'].initial = user.email

class DoctorProfileForm(UserProfileForm):
    specialization = forms.CharField(max_length=100, required=False)
    license_number = forms.CharField(max_length=50, required=False)
    
    class Meta(UserProfileForm.Meta):
        fields = UserProfileForm.Meta.fields + ['specialization', 'license_number']

class PatientProfileForm(UserProfileForm):
    date_of_birth = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    medical_history = forms.CharField(widget=forms.Textarea, required=False)
    
    class Meta(UserProfileForm.Meta):
        fields = UserProfileForm.Meta.fields + ['date_of_birth', 'medical_history']

class ProfileImageForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['profile_image']
        widgets = {
            'profile_image': forms.FileInput(attrs={'accept': 'image/*'})
        }