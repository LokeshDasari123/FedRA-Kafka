# from django.db import models
# from django.contrib.auth.models import User

# class XrayImage(models.Model):
#     user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='xrays')
#     image = models.ImageField(upload_to='xrays/')
#     uploaded_at = models.DateTimeField(auto_now_add=True)
    
#     def __str__(self):
#         return f"X-ray uploaded by {self.user.username} on {self.uploaded_at.strftime('%Y-%m-%d')}"

# class AnalysisResult(models.Model):
#     SEVERITY_CHOICES = (
#         ('low', 'Low Indication'),
#         ('moderate', 'Moderate Indication'),
#         ('high', 'High Indication'),
#     )
    
#     xray = models.OneToOneField(XrayImage, on_delete=models.CASCADE, related_name='result')
#     severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES)
#     confidence_score = models.FloatField()  # AI model confidence
#     analyzed_at = models.DateTimeField(auto_now_add=True)
#     notes = models.TextField(blank=True, null=True)
    
#     def __str__(self):
#         return f"Analysis for {self.xray} - {self.get_severity_display()}"


from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

class XrayImage(models.Model):
    """Model for storing X-ray images uploaded by users"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='xrays')
    image = models.ImageField(upload_to='xrays/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    # Patient metadata
    patient_age = models.IntegerField(default=0)
    patient_gender = models.IntegerField(default=0)  # 0: Unknown, 1: Male, 2: Female
    patient_notes = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return f"X-ray uploaded by {self.user.username} on {self.uploaded_at.strftime('%Y-%m-%d')}"

class AnalysisResult(models.Model):
    """Model for storing AI analysis results"""
    SEVERITY_CHOICES = (
        ('low', 'Low Indication'),
        ('moderate', 'Moderate Indication'),
        ('high', 'High Indication'),
    )
    
    xray = models.OneToOneField(XrayImage, on_delete=models.CASCADE, related_name='result')
    severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES)
    ra_score = models.FloatField()  # Raw RA score
    confidence_score = models.FloatField()  # AI model confidence
    analyzed_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True, null=True)
    
    # If heatmap visualization is generated
    heatmap_image = models.CharField(max_length=255, blank=True, null=True)
    
    def __str__(self):
        return f"Analysis for {self.xray} - {self.get_severity_display()}"
    
    @property
    def days_since_analysis(self):
        """Return number of days since analysis was performed"""
        return (timezone.now() - self.analyzed_at).days