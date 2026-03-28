#model_definition.py
import tensorflow as tf
from tensorflow import keras
from keras import layers, applications
import logging

logger = logging.getLogger(__name__)

def create_ra_model():
    """Create the DenseNet121-based model for RA detection"""
    # Check for GPU
    use_gpu = len(tf.config.list_physical_devices('GPU')) > 0
    logger.info(f"Using GPU for model: {'Yes' if use_gpu else 'No'}")
    
    # Build model
    return build_model()

def build_model():
    """Build the actual model architecture"""
    # Image input branch
    img_input = layers.Input(shape=(224, 224, 1), name='image_input')
    # Convert grayscale to RGB
    x = layers.Conv2D(3, (1, 1), padding='same')(img_input)
    # Load pretrained model
    base_model = applications.DenseNet121(
        include_top=False,
        weights='imagenet',
        input_shape=(224, 224, 3)
    )
    # Apply the base model to our preprocessed input
    x = base_model(x)
    # Freeze early layers
    for layer in base_model.layers[:100]:
        layer.trainable = False
    # Add custom layers for RA detection
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dense(512, activation='relu')(x)
    x = layers.Dropout(0.3)(x)
    x = layers.Dense(256, activation='relu')(x)
    img_features = layers.Dropout(0.3)(x)
    # Metadata input branch
    metadata_input = layers.Input(shape=(2,), name='metadata_input')
    metadata_features = layers.Dense(64, activation='relu')(metadata_input)
    metadata_features = layers.Dense(32, activation='relu')(metadata_features)
    # Combine branches
    combined = layers.concatenate([img_features, metadata_features])
    # Final layers
    combined = layers.Dense(128, activation='relu')(combined)
    combined = layers.Dropout(0.3)(combined)
    output = layers.Dense(1, name='output')(combined)  # Regression output for RA score
    # Create model
    model = keras.Model(
        inputs=[img_input, metadata_input],
        outputs=output
    )
    
    # Fix: Define loss without dtype parameter
    loss = tf.keras.losses.MeanSquaredError(name='mean_squared_error')
    mae_metric = tf.keras.metrics.MeanAbsoluteError(name='mean_absolute_error')
    mse_metric = tf.keras.metrics.MeanSquaredError(name='mean_squared_error')
    
    # Compile model
    optimizer = keras.optimizers.Adam(learning_rate=0.0001)
    model.compile(
        optimizer=optimizer,
        loss=loss,
        metrics=[mae_metric, mse_metric]
    )
    
    return model