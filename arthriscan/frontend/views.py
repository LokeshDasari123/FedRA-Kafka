from django.contrib.auth import update_session_auth_hash,login, authenticate
from django.contrib.auth.forms import PasswordChangeForm
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from .forms import SignUpForm
from .models import UserProfile

def is_admin(user):
    """Check if the user is an admin or superuser"""
    # Check if the user is a superuser
    if user.is_superuser:
        return True
    
    # Check if the user has an admin profile
    try:
        return user.profile.user_type == 'admin'
    except:
        return False


def signup_view(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserProfile.objects.create(
                user=user,
                user_type=form.cleaned_data.get('user_type')
            )
            username = form.cleaned_data.get('username')
            raw_password = form.cleaned_data.get('password1')
            user = authenticate(username=username, password=raw_password)
            login(request, user)
            messages.success(request, f'Account created successfully. Welcome, {username}!')
            return redirect('home')
        else:
            for error in form.errors.values():
                messages.error(request, error)
    else:
        form = SignUpForm()
    return render(request, 'signup.html', {'form': form})

@login_required
def upload_xray(request):
    if request.method == 'POST' and request.FILES.get('xray_image'):
        # Handle file upload logic
        # For now, just redirect with a success message
        messages.success(request, 'X-ray uploaded successfully! Analysis pending.')
        return redirect('home')
    return redirect('home')


@login_required
def home_view(request):
    # Check user type to determine which view to show
    if request.user.is_superuser or request.user.is_staff:
        return redirect('admin_dashboard')
    
    elif hasattr(request.user, 'profile') and request.user.profile.user_type == 'doctor':
        return render(request, 'home.html')
    else:
        return redirect('casual_home')  # Redirect to casual_home view instead of rendering directly

@login_required
def casual_home_view(request):
    return render(request, 'casual_home.html')


@login_required
def edit_profile_view(request):
    """View function for editing user profile"""
    if request.method == 'POST':
        # Get the current user and profile
        user = request.user
        profile, created = UserProfile.objects.get_or_create(user=user)
        
        # Update user model fields
        user.username = request.POST.get('username')
        user.email = request.POST.get('email')
        user.first_name = request.POST.get('first_name')
        user.last_name = request.POST.get('last_name')
        
        # Update profile model fields
        profile.phone = request.POST.get('phone')
        profile.address = request.POST.get('address')
        
        # Update type-specific fields
        if profile.user_type == 'doctor':
            profile.specialization = request.POST.get('specialization')
            profile.license_number = request.POST.get('license_number')
        else:
            # Handle date formatting for date_of_birth
            date_of_birth = request.POST.get('date_of_birth')
            if date_of_birth:
                profile.date_of_birth = date_of_birth
            profile.medical_history = request.POST.get('medical_history')
        
        # Handle password change
        current_password = request.POST.get('current_password')
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        
        if current_password and new_password and confirm_password:
            if user.check_password(current_password):
                if new_password == confirm_password:
                    user.set_password(new_password)
                    # Update session to prevent logout
                    update_session_auth_hash(request, user)
                    messages.success(request, 'Your password was successfully updated!')
                else:
                    messages.error(request, 'New passwords do not match.')
                    return render(request, 'edit_profile.html')
            else:
                messages.error(request, 'Current password is incorrect.')
                return render(request, 'edit_profile.html')
        
        # Save changes
        user.save()
        profile.save()
        
        messages.success(request, 'Your profile was successfully updated!')
        return redirect('edit_profile')
    
    return render(request, 'edit_profile.html')

@login_required
def upload_profile_image(request):
    """Handler for profile image uploads"""
    if request.method == 'POST' and request.FILES.get('profile_image'):
        user = request.user
        profile, created = UserProfile.objects.get_or_create(user=user)
        
        # Delete previous image if it exists (optional)
        if profile.profile_image:
            profile.profile_image.delete()
        
        # Save new image
        profile.profile_image = request.FILES['profile_image']
        profile.save()
        
        messages.success(request, 'Profile picture updated successfully!')
    
    return redirect('edit_profile')


# @login_required
# @user_passes_test(is_admin)
# def admin_dashboard_view(request):
#     """View function for admin dashboard"""
#     # Get counts for dashboard stats
#     total_users = User.objects.count()
#     doctors_count = UserProfile.objects.filter(user_type='doctor').count()
#     patients_count = UserProfile.objects.filter(user_type='patient').count()
#     admin_count = UserProfile.objects.filter(user_type='admin').count()
    
#     # Get recent users (limited to 5)
#     recent_users = UserProfile.objects.all().order_by('-user__date_joined')[:5]
    
#     # Placeholder for activities (would be populated from a real activity model)
#     recent_activities = [
#         {
#             'type': 'user_signup',
#             'message': 'New user "john_doe" registered as a patient.',
#             'time_ago': '2 hours ago'
#         },
#         {
#             'type': 'xray_upload',
#             'message': 'Dr. Smith uploaded a new X-ray for patient "patient123".',
#             'time_ago': '5 hours ago'
#         },
#         {
#             'type': 'prediction',
#             'message': 'AI model analyzed X-ray for patient "jane_doe" with moderate indication.',
#             'time_ago': '1 day ago'
#         }
#     ]
    
#     context = {
#         'total_users': total_users,
#         'doctors_count': doctors_count,
#         'patients_count': patients_count,
#         'admin_count': admin_count,
#         'recent_users': recent_users,
#         'recent_activities': recent_activities,
#         'total_xrays': 0,  # Placeholder for now
#         'total_predictions': 0,  # Placeholder for now
#         'high_severity_count': 0  # Placeholder for now
#     }
    
#     return render(request, 'admin_dashboard.html', context)

# @login_required
# @user_passes_test(is_admin)
# def admin_users_view(request):
#     """View function for admin user management page"""
#     # Get all user profiles
#     user_list = UserProfile.objects.all().order_by('-user__date_joined')
    
#     # Set up pagination - 10 users per page
#     paginator = Paginator(user_list, 10)
#     page = request.GET.get('page', 1)
#     users = paginator.get_page(page)
    
#     context = {
#         'user_list': users,
#         'is_paginated': users.has_other_pages(),
#         'page_obj': users
#     }
    
#     return render(request, 'admin_users.html', context)
@login_required
@user_passes_test(is_admin)
def admin_dashboard_view(request):
    """View function for admin dashboard"""
    from django.db.models import Count
    from xray_analyzer.models import XrayImage, AnalysisResult  # Using your model names
    
    # Get counts for dashboard stats
    total_users = User.objects.count()
    doctors_count = UserProfile.objects.filter(user_type='doctor').count()
    patients_count = UserProfile.objects.filter(user_type='patient').count()
    admin_count = UserProfile.objects.filter(user_type='admin').count()
    
    # Get recent users (limited to 5)
    recent_users = UserProfile.objects.all().order_by('-user__date_joined')[:5]
    
    # Get X-ray and prediction statistics from the database
    total_xrays = XrayImage.objects.count()
    total_predictions = AnalysisResult.objects.count()
    high_severity_count = AnalysisResult.objects.filter(severity='high').count()
    
    # Get recent predictions - using the correct related fields
    recent_predictions = AnalysisResult.objects.select_related('xray', 'xray__user').order_by('-analyzed_at')[:5]
    
    # Create activities based on available data
    recent_activities = []
    
    # Add recent user registrations
    for profile in recent_users:
        recent_activities.append({
            'type': 'user_signup',
            'message': f'New user "{profile.user.username}" registered as {profile.user_type}.',
            'time_ago': get_time_ago(profile.user.date_joined),
            'timestamp': profile.user.date_joined
        })
    
    # Add recent prediction activities
    for prediction in recent_predictions:
        user_name = prediction.xray.user.username if hasattr(prediction.xray, 'user') else "a patient"
        recent_activities.append({
            'type': 'prediction',
            'message': f'AI analysis complete with {prediction.severity.lower()} indication for {user_name}.',
            'time_ago': get_time_ago(prediction.analyzed_at),
            'timestamp': prediction.analyzed_at
        })
    
    # Sort activities by timestamp, most recent first
    recent_activities.sort(key=lambda x: x['timestamp'], reverse=True)
    
    # Take only the 5 most recent activities
    recent_activities = recent_activities[:5]
    
    # Remove timestamp field as it's not needed for display
    for activity in recent_activities:
        del activity['timestamp']
    
    context = {
        'total_users': total_users,
        'doctors_count': doctors_count,
        'patients_count': patients_count,
        'admin_count': admin_count,
        'recent_users': recent_users,
        'recent_activities': recent_activities,
        'total_xrays': total_xrays,
        'total_predictions': total_predictions,
        'high_severity_count': high_severity_count,
        'recent_predictions': recent_predictions
    }
    
    return render(request, 'admin_dashboard.html', context)# Helper function to format time elapsed
def get_time_ago(timestamp):
    """Returns a human-readable string representing time elapsed since timestamp"""
    from django.utils import timezone
    
    now = timezone.now()
    diff = now - timestamp
    
    seconds = diff.total_seconds()
    
    if seconds < 60:
        return "just now"
    elif seconds < 3600:
        minutes = int(seconds / 60)
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    elif seconds < 86400:
        hours = int(seconds / 3600)
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    elif seconds < 604800:
        days = int(seconds / 86400)
        return f"{days} day{'s' if days != 1 else ''} ago"
    elif seconds < 2592000:
        weeks = int(seconds / 604800)
        return f"{weeks} week{'s' if weeks != 1 else ''} ago"
    else:
        months = int(seconds / 2592000)
        return f"{months} month{'s' if months != 1 else ''} ago"

@login_required
@user_passes_test(is_admin)
def admin_users_view(request):
    """View function for admin user management page"""
    # Get filter parameters
    user_type = request.GET.get('type', None)
    search_query = request.GET.get('search', None)
    sort_by = request.GET.get('sort', '-user__date_joined')  # Default: newest first
    
    # Start with all users
    user_list = UserProfile.objects.all()
    
    # Apply filters
    if user_type and user_type != 'all':
        user_list = user_list.filter(user_type=user_type)
    
    if search_query:
        user_list = user_list.filter(
            Q(user__username__icontains=search_query) |
            Q(user__email__icontains=search_query) |
            Q(user__first_name__icontains=search_query) |
            Q(user__last_name__icontains=search_query)
        )
    
    # Apply sorting
    valid_sort_fields = [
        'user__username', '-user__username',
        'user__date_joined', '-user__date_joined',
        'user__email', '-user__email',
        'user_type', '-user_type'
    ]
    
    if sort_by in valid_sort_fields:
        user_list = user_list.order_by(sort_by)
    else:
        user_list = user_list.order_by('-user__date_joined')  # Default fallback
    
    # Get count by user type for the filter dropdown
    user_type_counts = {
        'all': user_list.count(),
        'patient': UserProfile.objects.filter(user_type='patient').count(),
        'doctor': UserProfile.objects.filter(user_type='doctor').count(),
        'admin': UserProfile.objects.filter(user_type='admin').count()
    }
    
    # Set up pagination - 10 users per page
    paginator = Paginator(user_list, 10)
    page = request.GET.get('page', 1)
    
    try:
        users = paginator.get_page(page)
    except (ValueError, TypeError):
        users = paginator.get_page(1)  # Default to first page for invalid input
    
    context = {
        'user_list': users,
        'is_paginated': users.has_other_pages(),
        'page_obj': users,
        'total_users': user_list.count(),
        'current_type': user_type or 'all',
        'current_search': search_query or '',
        'current_sort': sort_by,
        'user_type_counts': user_type_counts
    }
    
    return render(request, 'admin_users.html', context)


@login_required
@user_passes_test(is_admin)
def admin_create_user_view(request):
    """View function for admin user creation"""
    if request.method == 'POST':
        # Get form data
        username = request.POST.get('username')
        email = request.POST.get('email')
        password1 = request.POST.get('password1')
        password2 = request.POST.get('password2')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        user_type = request.POST.get('user_type')
        is_active = request.POST.get('is_active') == 'on'
        is_staff = request.POST.get('is_staff') == 'on'
        is_superuser = request.POST.get('is_superuser') == 'on'
        
        # Create a form instance for validation
        form_data = {
            'username': username,
            'email': email,
            'password1': password1,
            'password2': password2,
            'user_type': user_type
        }
        form = SignUpForm(form_data)
        
        if form.is_valid():
            # Create user but don't save the form directly
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password1,
                first_name=first_name,
                last_name=last_name
            )
            
            # Set permissions
            user.is_active = is_active
            user.is_staff = is_staff
            user.is_superuser = is_superuser
            user.save()
            
            # Create user profile
            profile = UserProfile.objects.create(
                user=user,
                user_type=user_type,
                phone=request.POST.get('phone', ''),
                address=request.POST.get('address', '')
            )
            
            # Add type-specific fields
            if user_type == 'doctor':
                profile.specialization = request.POST.get('specialization', '')
                profile.license_number = request.POST.get('license_number', '')
            elif user_type == 'patient':
                # Handle date_of_birth (would need better handling)
                date_of_birth = request.POST.get('date_of_birth', '')
                if date_of_birth:
                    profile.date_of_birth = date_of_birth
                profile.medical_history = request.POST.get('medical_history', '')
            
            profile.save()
            
            messages.success(request, f'User "{username}" was created successfully!')
            return redirect('admin_users')
        else:
            # If form is invalid, show errors
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field}: {error}")
            
    return render(request, 'admin_create_user.html')

@login_required
@user_passes_test(is_admin)
def admin_edit_user_view(request, user_id):
    """View function for editing a user"""
    # Get the user or return 404
    user_instance = get_object_or_404(User, id=user_id)
    profile, created = UserProfile.objects.get_or_create(user=user_instance)
    
    if request.method == 'POST':
        # Process form data
        username = request.POST.get('username')
        email = request.POST.get('email')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        is_active = request.POST.get('is_active') == 'on'
        is_staff = request.POST.get('is_staff') == 'on'
        is_superuser = request.POST.get('is_superuser') == 'on'
        user_type = request.POST.get('user_type')
        
        # Check if username exists and is not this user
        if User.objects.filter(username=username).exclude(id=user_id).exists():
            messages.error(request, 'Username already exists.')
            return redirect('admin_edit_user', user_id=user_id)
        
        # Check if email exists and is not this user
        if User.objects.filter(email=email).exclude(id=user_id).exists():
            messages.error(request, 'Email already exists.')
            return redirect('admin_edit_user', user_id=user_id)
        
        # Update user instance
        user_instance.username = username
        user_instance.email = email
        user_instance.first_name = first_name
        user_instance.last_name = last_name
        user_instance.is_active = is_active
        user_instance.is_staff = is_staff
        user_instance.is_superuser = is_superuser
        
        # Change password if provided
        new_password = request.POST.get('new_password')
        if new_password:
            user_instance.set_password(new_password)
        
        user_instance.save()
        
        # Update profile
        profile.user_type = user_type
        profile.phone = request.POST.get('phone', '')
        profile.address = request.POST.get('address', '')
        
        # Update type-specific fields
        if user_type == 'doctor':
            profile.specialization = request.POST.get('specialization', '')
            profile.license_number = request.POST.get('license_number', '')
        elif user_type == 'patient':
            date_of_birth = request.POST.get('date_of_birth', '')
            if date_of_birth:
                profile.date_of_birth = date_of_birth
            profile.medical_history = request.POST.get('medical_history', '')
        
        profile.save()
        
        messages.success(request, f'User "{username}" was updated successfully!')
        return redirect('admin_users')
    
    # Prepare context for rendering the edit form
    context = {
        'user_obj': user_instance,
        'profile': profile
    }
    
    return render(request, 'admin_edit_user.html', context)

@login_required
@user_passes_test(is_admin)
def admin_delete_user_view(request, user_id):
    """View function for deleting a user"""
    user_instance = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        username = user_instance.username
        user_instance.delete()
        messages.success(request, f'User "{username}" has been deleted successfully.')
        return redirect('admin_users')
    
    # If not POST, redirect to users list
    return redirect('admin_users')

@login_required
@user_passes_test(is_admin)
def admin_predictions_view(request):
    """View function for admin predictions management page"""
    from django.db.models import Count, Avg
    from xray_analyzer.models import XrayImage, AnalysisResult
    from django.db.models import Q
    
    # Get filter parameters
    severity = request.GET.get('severity', None)
    date_range = request.GET.get('date_range', None)
    confidence = request.GET.get('confidence', None)
    search_query = request.GET.get('search', None)
    
    # Start with all analysis results
    analysis_list = AnalysisResult.objects.select_related('xray', 'xray__user').order_by('-analyzed_at')
    
    # Apply filters
    if severity:
        analysis_list = analysis_list.filter(severity__iexact=severity)
    
    if date_range:
        from django.utils import timezone
        import datetime
        
        today = timezone.now().date()
        
        if date_range == 'today':
            analysis_list = analysis_list.filter(analyzed_at__date=today)
        elif date_range == 'week':
            start_of_week = today - datetime.timedelta(days=today.weekday())
            analysis_list = analysis_list.filter(analyzed_at__date__gte=start_of_week)
        elif date_range == 'month':
            start_of_month = today.replace(day=1)
            analysis_list = analysis_list.filter(analyzed_at__date__gte=start_of_month)
    
    if confidence:
        if confidence == 'high':
            analysis_list = analysis_list.filter(confidence_score__gte=80)
        elif confidence == 'medium':
            analysis_list = analysis_list.filter(confidence_score__gte=50, confidence_score__lt=80)
        elif confidence == 'low':
            analysis_list = analysis_list.filter(confidence_score__lt=50)
    
    if search_query:
        analysis_list = analysis_list.filter(
            Q(xray__user__username__icontains=search_query) |
            Q(xray__user__first_name__icontains=search_query) |
            Q(xray__user__last_name__icontains=search_query) |
            Q(xray__referred_by__icontains=search_query)
        )
    
    # Get statistics for cards
    total_predictions = AnalysisResult.objects.count()
    low_count = AnalysisResult.objects.filter(severity='low').count()
    moderate_count = AnalysisResult.objects.filter(severity='moderate').count()
    high_count = AnalysisResult.objects.filter(severity='high').count()
    
    # Calculate average confidence score
    avg_confidence = AnalysisResult.objects.aggregate(avg=Avg('confidence_score'))['avg'] or 0
    avg_confidence = round(avg_confidence, 1)
    
    # Get distribution data for charts
    severity_distribution = {
        'low': low_count,
        'moderate': moderate_count,
        'high': high_count
    }
    
    # Set up pagination - 10 predictions per page
    paginator = Paginator(analysis_list, 10)
    page = request.GET.get('page', 1)
    
    try:
        predictions = paginator.get_page(page)
    except (ValueError, TypeError):
        predictions = paginator.get_page(1)  # Default to first page for invalid input
    
    # Get monthly trends data
    monthly_data = []
    
    try:
        # Get the last 6 months of data
        from django.db.models.functions import TruncMonth
        
        monthly_trends = (
            AnalysisResult.objects
            .annotate(month=TruncMonth('analyzed_at'))
            .values('month')
            .annotate(
                total=Count('id'),
                high=Count('id', filter=Q(severity='high')),
                moderate=Count('id', filter=Q(severity='moderate')),
                low=Count('id', filter=Q(severity='low'))
            )
            .order_by('-month')[:6]
        )
        
        for item in reversed(list(monthly_trends)):
            month_name = item['month'].strftime('%b %Y') if item['month'] else 'Unknown'
            monthly_data.append({
                'month': month_name,
                'total': item['total'],
                'high': item['high'],
                'moderate': item['moderate'],
                'low': item['low']
            })
    except Exception as e:
        print(f"Error generating monthly trends: {e}")
    
    context = {
        'predictions': predictions,
        'is_paginated': predictions.has_other_pages(),
        'page_obj': predictions,
        'total_predictions': total_predictions,
        'low_count': low_count,
        'moderate_count': moderate_count,
        'high_count': high_count,
        'avg_confidence': avg_confidence,
        'severity_distribution': severity_distribution,
        'monthly_data': monthly_data,
        'current_severity': severity or '',
        'current_date_range': date_range or '',
        'current_confidence': confidence or '',
        'current_search': search_query or ''
    }
    
    return render(request, 'admin_predictions.html', context)

@login_required
@user_passes_test(is_admin)
def admin_settings_view(request):
    """View function for admin settings page"""
    return render(request, 'admin_settings.html')