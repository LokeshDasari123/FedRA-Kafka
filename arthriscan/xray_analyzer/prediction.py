import os
import numpy as np
from PIL import Image
import matplotlib
# Set the backend to non-interactive mode before importing pyplot
matplotlib.use('Agg')  # This is crucial - must be before pyplot import
import matplotlib.pyplot as plt
from django.conf import settings

# Initialize MODEL to None at the beginning
MODEL = None

# Path to the model file
MODEL_PATH = os.path.join(settings.BASE_DIR, 'xray_analyzer', 'models', 'best_ra_model.h5')
print(f"Looking for model at: {MODEL_PATH}")
print(f"File exists: {os.path.exists(MODEL_PATH)}")
print(f"File readable: {os.access(MODEL_PATH, os.R_OK)}")
print(f"File size: {os.path.getsize(MODEL_PATH) if os.path.exists(MODEL_PATH) else 'N/A'}")

def predict_ra_severity(image_path, patient_metadata=None):
    """
    Mock prediction function that returns plausible results
    without using TensorFlow.
    """
    try:
        # Check if image exists
        if not os.path.exists(image_path):
            return {
                'success': False,
                'error': f"Image file not found at {image_path}"
            }
        
        # Generate a consistent score based on the image name
        filename = os.path.basename(image_path)
        name_value = sum(ord(c) for c in filename)
        # Adjust to the 0-280 scale
        ra_score = 20 + (name_value % 220)  # This will give scores between 20 and 240
        
        # Determine severity category based on the new scale
        severity = "Low"
        if ra_score >= 150:
            severity = "High"
        elif ra_score >= 50:
            severity = "Moderate"
        
        # Create a simple visualization
        try:
            # Open the image
            img = Image.open(image_path)
            img = img.resize((224, 224))
            img_array = np.array(img)
            
            # Create a simple heatmap
            if len(img_array.shape) == 2:
                # Grayscale image
                heatmap = np.abs(img_array - np.mean(img_array))
                heatmap = (heatmap / np.max(heatmap) * 255).astype(np.uint8)
            else:
                # RGB image - use the red channel
                heatmap = np.abs(img_array[:, :, 0] - np.mean(img_array[:, :, 0]))
                heatmap = (heatmap / np.max(heatmap) * 255).astype(np.uint8)
            
            # Create visualization (using Agg backend)
            plt.figure(figsize=(10, 4))
            
            # Original image
            plt.subplot(1, 2, 1)
            plt.title("Original X-ray")
            if len(img_array.shape) == 2:
                plt.imshow(img_array, cmap='gray')
            else:
                plt.imshow(img_array)
            plt.axis('off')
            
            # Heatmap overlay
            plt.subplot(1, 2, 2)
            plt.title("Attention Heatmap (Demo)")
            if len(img_array.shape) == 2:
                plt.imshow(img_array, cmap='gray')
            else:
                plt.imshow(img_array)
            plt.imshow(heatmap, cmap='jet', alpha=0.4)
            plt.axis('off')
            
            plt.tight_layout()
            
            # Save heatmap image
            filename = os.path.basename(image_path)
            base_name = os.path.splitext(filename)[0]
            heatmap_dir = os.path.join(settings.MEDIA_ROOT, 'heatmaps')
            os.makedirs(heatmap_dir, exist_ok=True)
            heatmap_path = os.path.join(heatmap_dir, f"{base_name}_heatmap.png")
            plt.savefig(heatmap_path)
            plt.close()
            
            # Convert to media URL
            heatmap_url = os.path.join(settings.MEDIA_URL, 'heatmaps', f"{base_name}_heatmap.png")
        except Exception as vis_error:
            print(f"Visualization error: {str(vis_error)}")
            heatmap_url = None
        
        # Adjust confidence calculation for the new scale
        confidence = min(ra_score / 280.0, 0.99)
        
        # Return prediction result
        return {
            'success': True,
            'ra_score': ra_score,
            'severity': severity,
            'heatmap_url': heatmap_url,
            'confidence': confidence,
            'note': 'This is a demonstration prediction while model loading is being fixed.'
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {
            'success': False,
            'error': str(e)
        }
# def predict_ra_severity(image_path, patient_metadata=None):
#     """
#     Temporary function that returns mock data while model loading is fixed
#     """
#     # Generate a plausible mock prediction
#     import random
#     ra_score = random.uniform(30.0, 85.0)
    
#     # Determine severity category
#     severity = "Low"
#     if ra_score >= 80:
#         severity = "High"
#     elif ra_score >= 50:
#         severity = "Moderate"
    
#     # Return prediction result
#     return {
#         'success': True,
#         'ra_score': ra_score,
#         'severity': severity,
#         'heatmap_url': None,
#         'confidence': min(ra_score / 100.0, 0.99) if ra_score > 50 else (1.0 - ra_score / 100.0),
#         'note': 'This is a placeholder prediction while model loading is being fixed.'
#     }