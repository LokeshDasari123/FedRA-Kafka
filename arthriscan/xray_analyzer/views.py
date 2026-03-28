# from django.shortcuts import render
# from django.contrib.auth.decorators import login_required
# from .models import XrayImage, AnalysisResult

# @login_required
# def analyze_xray(request, xray_id):
#     # This is a placeholder for future AI model integration
#     xray = XrayImage.objects.get(id=xray_id)
    
#     # In the future, this will call the AI model for analysis
#     # For now, just create a dummy result
#     result, created = AnalysisResult.objects.get_or_create(
#         xray=xray,
#         defaults={
#             'severity': 'low',
#             'confidence_score': 0.75,
#             'notes': 'Placeholder analysis result. AI model not yet implemented.'
#         }
#     )
    
#     context = {
#         'xray': xray,
#         'result': result
#     }
    
#     return render(request, 'analysis_result.html', context)


from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.conf import settings

from .models import XrayImage, AnalysisResult
from .prediction import predict_ra_severity

import os
import json

@login_required
def upload_xray(request):
    """Handle X-ray image upload and analysis"""
    if request.method == 'POST' and request.FILES.get('xray_image'):
        try:
            # Get user input
            xray_image = request.FILES['xray_image']
            patient_age = request.POST.get('patient_age', 0)
            patient_gender = request.POST.get('patient_gender', 0)
            patient_notes = request.POST.get('patient_notes', '')
            
            # Try to convert to integers
            try:
                patient_age = int(patient_age)
                patient_gender = int(patient_gender)
            except (ValueError, TypeError):
                patient_age = 0
                patient_gender = 0
            
            # Save X-ray image
            xray = XrayImage.objects.create(
                user=request.user,
                image=xray_image,
                patient_age=patient_age,
                patient_gender=patient_gender,
                patient_notes=patient_notes
            )
            
            # Get the file path
            image_path = os.path.join(settings.MEDIA_ROOT, xray.image.name)
            
            # Analyze X-ray using AI model
            metadata = {
                'age': patient_age,
                'gender': patient_gender
            }
            
            # Call prediction function
            prediction = predict_ra_severity(image_path, metadata)
            
            if prediction['success']:
                # Save analysis result
                severity = prediction['severity'].lower()
                ra_score = prediction['ra_score']
                confidence = prediction['confidence']
                heatmap_url = prediction.get('heatmap_url')
                
                AnalysisResult.objects.create(
                    xray=xray,
                    severity=severity,
                    ra_score=ra_score,
                    confidence_score=confidence,
                    heatmap_image=heatmap_url,
                    notes="AI model analysis"
                )
                
                messages.success(request, 'X-ray uploaded and analyzed successfully!')
            else:
                # If prediction failed, still save the image but without analysis
                error_message = prediction.get('error', 'Unknown error during analysis')
                messages.warning(request, f'X-ray uploaded but analysis failed: {error_message}')
            
            # Redirect based on user type
            if hasattr(request.user, 'profile') and request.user.profile.user_type == 'doctor':
                return redirect('analysis_result', xray_id=xray.id)
            else:
                return redirect('patient_result', xray_id=xray.id)
                
        except Exception as e:
            messages.error(request, f'Error during upload: {str(e)}')
            
    return redirect('home')

@login_required
def analysis_result(request, xray_id):
    """View for doctors to see detailed analysis results"""
    xray = get_object_or_404(XrayImage, id=xray_id)
    
    # Check if user has permission to view this result
    if request.user != xray.user and not request.user.is_superuser:
        if not hasattr(request.user, 'profile') or request.user.profile.user_type != 'doctor':
            messages.error(request, 'You do not have permission to view this analysis.')
            return redirect('home')
    
    # Get the analysis result if it exists
    try:
        result = xray.result
        has_result = True
    except:
        result = None
        has_result = False
    
    # Get patient info
    patient = xray.user
    patient_profile = patient.profile if hasattr(patient, 'profile') else None
    
    context = {
        'xray': xray,
        'result': result,
        'has_result': has_result,
        'patient': patient,
        'patient_profile': patient_profile
    }
    
    return render(request, 'analysis_result.html', context)

@login_required
def patient_result(request, xray_id):
    """Simplified view for patients to see their own results"""
    xray = get_object_or_404(XrayImage, id=xray_id)
    
    # Only allow viewing your own results
    if request.user != xray.user and not request.user.is_superuser:
        messages.error(request, 'You do not have permission to view this analysis.')
        return redirect('home')
    
    # Get the analysis result if it exists
    try:
        result = xray.result
        has_result = True
    except:
        result = None
        has_result = False
    
    context = {
        'xray': xray,
        'result': result,
        'has_result': has_result
    }
    
    return render(request, 'patient_result.html', context)

@login_required
def user_history(request):
    """View for users to see their X-ray history"""
    # Get all xrays for the current user
    xrays = XrayImage.objects.filter(user=request.user).order_by('-uploaded_at')
    
    # Paginate results
    paginator = Paginator(xrays, 10)
    page = request.GET.get('page', 1)
    xray_list = paginator.get_page(page)
    
    context = {
        'xray_list': xray_list,
        'is_paginated': xray_list.has_other_pages()
    }
    
    return render(request, 'xray_history.html', context)

@login_required
def doctor_dashboard(request):
    """Dashboard for doctors to see recent analyses"""
    # Check if user is a doctor
    if not hasattr(request.user, 'profile') or request.user.profile.user_type != 'doctor':
        messages.error(request, 'You do not have permission to access the doctor dashboard.')
        return redirect('home')
    
    # Get recent analyses
    recent_analyses = AnalysisResult.objects.all().order_by('-analyzed_at')[:20]
    
    # Get count by severity
    low_count = AnalysisResult.objects.filter(severity='low').count()
    moderate_count = AnalysisResult.objects.filter(severity='moderate').count()
    high_count = AnalysisResult.objects.filter(severity='high').count()
    
    context = {
        'recent_analyses': recent_analyses,
        'low_count': low_count,
        'moderate_count': moderate_count,
        'high_count': high_count,
        'total_count': low_count + moderate_count + high_count
    }
    
    return render(request, 'doctor_dashboard.html', context)