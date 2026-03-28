# data_preprocessing.py
import os
import numpy as np
import pandas as pd
import cv2
import logging
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split

logger = logging.getLogger(__name__)

def preprocess_images(image_paths, target_size=(224, 224)):
    """Advanced preprocessing for X-ray images"""
    processed_images = []
    valid_paths = []

    for path in image_paths:
        try:
            # Load image in grayscale
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)

            if img is None:
                logger.warning(f"Could not read image at {path}")
                continue

            # Apply CLAHE (Contrast Limited Adaptive Histogram Equalization)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            img = clahe.apply(img)

            # Apply Gaussian blur to reduce noise
            img = cv2.GaussianBlur(img, (5, 5), 0)

            # Image sharpening to enhance edges (joint spaces)
            kernel = np.array([[-1, -1, -1],
                            [-1,  9, -1],
                            [-1, -1, -1]])
            img = cv2.filter2D(img, -1, kernel)

            # Resize to target dimensions
            img = cv2.resize(img, target_size)

            # Normalize to [0, 1]
            img = img / 255.0

            processed_images.append(img)
            valid_paths.append(path)
        except Exception as e:
            logger.warning(f"Error processing image {path}: {e}")

    # Reshape for CNN input
    return np.array(processed_images).reshape(-1, target_size[0], target_size[1], 1), valid_paths

def load_and_prep_data(data_csv_path, image_dir, client_id=None, num_clients=None, client_idx=None):
    """
    Load and prepare the data, with optional client-specific filtering
    """
    logger.info(f"Loading data from {data_csv_path}")
    
    # Load CSV data
    df = pd.read_csv(data_csv_path)
    
    # Print dataset info
    print(f"Original dataset shape: {df.shape}")
    print(f"Sample data:\n{df.head()}")
    
    # Ensure exam_number matches image filenames by prefixing with 'DX'
    df['exam_number'] = 'DX' + df['exam_number'].astype(str)
    
    # Map images to data records
    image_files = [os.path.join(image_dir, img) for img in os.listdir(image_dir)
                  if img.lower().endswith(('.png', '.jpg', '.jpeg'))]
    
    print(f"Found {len(image_files)} image files in {image_dir}")
    
    # Create a dictionary of exam_number to image path
    image_dict = {}
    for img_path in image_files:
        img_filename = os.path.basename(img_path)
        # Extract exam number from filename
        for exam_num in df['exam_number']:
            if exam_num in img_filename:
                image_dict[exam_num] = img_path
                break
    
    # Map images to data records
    df['image_path'] = df['exam_number'].map(image_dict)
    
    # Filter rows with matching images
    df_filtered = df.dropna(subset=['image_path'])
    
    # Drop duplicates if multiple rows refer to the same image
    df_filtered = df_filtered.drop_duplicates(subset=['image_path'])
    
    print(f"After matching with images and removing duplicates: {df_filtered.shape} records")
    
    # If client partitioning is requested, split the data
    if num_clients is not None and client_idx is not None:
        # Sort by score to ensure even distribution of severity levels
        df_sorted = df_filtered.sort_values('score_avg')
        
        # Create partitions with stratification on severity
        client_dfs = np.array_split(df_sorted, num_clients)
        df_filtered = client_dfs[client_idx]
        logger.info(f"Client {client_id} assigned {len(df_filtered)} samples")
    
    # Convert gender to numeric
    df_filtered.loc[:, 'gender_numeric'] = df_filtered['gender'].map({'F': 0, 'M': 1})
    
    # Extract features
    X_metadata = df_filtered[['age', 'gender_numeric']].values
    y = df_filtered['score_avg'].values
    image_paths = df_filtered['image_path'].tolist()
    
    # Split data for training and validation
    X_img_paths_train, X_img_paths_val, X_meta_train, X_meta_val, y_train, y_val = train_test_split(
        image_paths, X_metadata, y, test_size=0.2, random_state=42
    )
    
    # Process images
    logger.info("Processing training images...")
    X_img_train, valid_train_paths = preprocess_images(X_img_paths_train)
    
    logger.info("Processing validation images...")
    X_img_val, valid_val_paths = preprocess_images(X_img_paths_val)
    
    # Update metadata and labels to match valid images
    train_indices = [X_img_paths_train.index(path) for path in valid_train_paths]
    X_meta_train = X_meta_train[train_indices]
    y_train = y_train[train_indices]
    
    val_indices = [X_img_paths_val.index(path) for path in valid_val_paths]
    X_meta_val = X_meta_val[val_indices]
    y_val = y_val[val_indices]
    
    # Normalize metadata
    scaler = StandardScaler()
    X_meta_train_scaled = scaler.fit_transform(X_meta_train)
    X_meta_val_scaled = scaler.transform(X_meta_val)
    
    logger.info(f"Prepared data: {len(X_img_train)} training samples, {len(X_img_val)} validation samples")
    
    # Return processed data
    return {
        'X_img_train': X_img_train,
        'X_meta_train': X_meta_train_scaled,
        'y_train': y_train,
        'X_img_val': X_img_val,
        'X_meta_val': X_meta_val_scaled,
        'y_val': y_val,
        'scaler': scaler,
        'num_samples': len(y_train)
    }