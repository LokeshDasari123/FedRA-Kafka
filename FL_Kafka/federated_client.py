#federated_client.py
import os
import numpy as np
import tensorflow as tf
import json
import pickle
import time
import logging
from kafka import KafkaProducer, KafkaConsumer
import uuid
import traceback

from data_preprocessing import load_and_prep_data
from model_definition import create_ra_model

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class FederatedClient:
    def __init__(self, 
                client_id, 
                data_csv_path, 
                image_dir, 
                model_dir='./fl_models',
                bootstrap_servers=['127.0.0.1:9092'],
                num_clients=None,
                client_idx=None,
                max_retries=5):
        """Initialize federated client with improved error handling"""
        self.client_id = client_id
        self.data_csv_path = data_csv_path
        self.image_dir = image_dir
        self.model_dir = model_dir
        self.bootstrap_servers = bootstrap_servers
        self.num_clients = num_clients
        self.client_idx = client_idx
        self.max_retries = max_retries
        
        # Create model directory
        os.makedirs(model_dir, exist_ok=True)
        
        # Initialize Kafka producer with retry
        self.producer = self._create_producer()
        
        # Initialize model and data
        self.model = None
        self.data = None
        self.current_round = 0
        self.checkpoint_file = os.path.join(model_dir, f'client_{client_id}_checkpoint.json')
        
        # Load checkpoint if exists
        self._load_checkpoint()
        
        logger.info(f"Initialized client {client_id}")
    
    def _debug_message(self, title, message):
        """Log message details for debugging"""
        try:
            message_type = message.get('type', 'unknown')
            client_id = message.get('client_id', 'all')
            round_num = message.get('round', -1)
            
            logger.info(f"[{title}] Type: {message_type}, Client: {client_id}, Round: {round_num}")
        except Exception:
            logger.info(f"[{title}] Raw: {message}")
    
    def _create_producer(self):
        """Create Kafka producer with retry logic"""
        retry_count = 0
        while retry_count < self.max_retries:
            try:
                producer = KafkaProducer(
                    bootstrap_servers=self.bootstrap_servers,
                    value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                    retries=5,  # Kafka-level retries
                    acks='all',  # Wait for all replicas to acknowledge
                    retry_backoff_ms=1000,  # Start with 1s backoff
                    request_timeout_ms=30000,  # 30s timeout for requests
                    max_block_ms=60000  # 60s max block on send
                )
                return producer
            except Exception as e:
                retry_count += 1
                wait_time = 2 ** retry_count  # Exponential backoff
                logger.error(f"Failed to create Kafka producer (attempt {retry_count}/{self.max_retries}): {e}")
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
        
        raise Exception("Failed to create Kafka producer after multiple attempts")
    
    def _send_with_retry(self, topic, message, max_retries=5):
        """Send message to Kafka with retry logic"""
        self._debug_message("Sending message", message)
        for attempt in range(max_retries):
            try:
                future = self.producer.send(topic, message)
                future.get(timeout=10)  # Wait for send confirmation
                self.producer.flush(timeout=10)  # 10s timeout for flush
                return True
            except Exception as e:
                logger.error(f"Error sending message (attempt {attempt+1}/{max_retries}): {e}")
                
                # If this was our last attempt, recreate the producer
                if attempt == max_retries - 1:
                    logger.info("Recreating Kafka producer after multiple failures")
                    try:
                        self.producer.close()
                    except:
                        pass  # Ignore close errors
                    self.producer = self._create_producer()
                
                # Exponential backoff
                wait_time = 2 ** attempt
                time.sleep(wait_time)
        
        return False
    
    def _save_checkpoint(self):
        """Save client state to checkpoint file"""
        try:
            checkpoint = {
                'current_round': self.current_round,
                'last_update': time.time()
            }
            
            with open(self.checkpoint_file, 'w') as f:
                json.dump(checkpoint, f)
                
            logger.info(f"Saved checkpoint for round {self.current_round}")
        except Exception as e:
            logger.error(f"Error saving checkpoint: {e}")
    
    def _load_checkpoint(self):
        """Load client state from checkpoint file"""
        if os.path.exists(self.checkpoint_file):
            try:
                with open(self.checkpoint_file, 'r') as f:
                    checkpoint = json.load(f)
                
                self.current_round = checkpoint.get('current_round', 0)
                
                logger.info(f"Loaded checkpoint for round {self.current_round}")
                return True
            except Exception as e:
                logger.error(f"Error loading checkpoint: {e}")
        
        return False
        
    def load_data(self):
        """Load and process data"""
        logger.info(f"Client {self.client_id} loading data...")
        
        try:
            self.data = load_and_prep_data(
                self.data_csv_path, 
                self.image_dir,
                self.client_id,
                self.num_clients,
                self.client_idx
            )
            
            logger.info(f"Client {self.client_id} loaded {self.data['num_samples']} samples")
            return self.data
        except Exception as e:
            logger.error(f"Error loading data: {e}")
            traceback.print_exc()
            return None
        
    def register_with_server(self):
        """Register with the server"""
        logger.info(f"Client {self.client_id} registering...")
        
        # Ensure data is loaded
        if self.data is None:
            self.load_data()
        
        registration_msg = {
            'type': 'client_registration',
            'client_id': self.client_id,
            'num_samples': self.data['num_samples'],
            'timestamp': time.time()
        }
        
        # Send registration with retry
        if not self._send_with_retry('ra_model_updates', registration_msg):
            raise Exception("Registration failed")
        
        logger.info("Registration sent, waiting for ack...")
        
        # Create a NEW consumer for acks with unique group ID
        group_id = f"client-ack-{self.client_id}-{time.time()}"
        consumer = KafkaConsumer(
            'ra_global_model',
            bootstrap_servers=self.bootstrap_servers,
            auto_offset_reset='latest',
            value_deserializer=lambda v: json.loads(v.decode('utf-8')),
            group_id=group_id,
            consumer_timeout_ms=120000  # 2 minute timeout
        )
        
        ack_received = False
        try:
            start_time = time.time()
            while time.time() - start_time < 120:  # 2 minute timeout
                messages = consumer.poll(timeout_ms=5000)
                if messages:
                    for _, message_batch in messages.items():
                        for message in message_batch:
                            data = message.value
                            self._debug_message("Received message", data)
                            if (data.get('type') == 'registration_ack' and 
                                data.get('client_id') == self.client_id):
                                logger.info("Received registration ack")
                                ack_received = True
                                return True
                logger.debug("Waiting for ack...")
                
            logger.error("Ack timeout")
            # Continue anyway even without ack
            
        except Exception as e:
            logger.error(f"Error during registration: {str(e)}")
            traceback.print_exc()
        finally:
            try:
                consumer.close()
            except:
                pass
            
        # Even if we don't get an ack, continue to training phase
        logger.info(f"{self.client_id} starting training listener...")
        return ack_received

    def start_training_listener(self):
        """Start listening for training commands"""
        logger.info(f"{self.client_id} starting training listener...")
        
        while True:
            try:
                # Use unique group ID to avoid conflicts
                group_id = f'client-{self.client_id}-training-{time.time()}'
                consumer = KafkaConsumer(
                    'ra_global_model',
                    bootstrap_servers=self.bootstrap_servers,
                    auto_offset_reset='latest',
                    value_deserializer=lambda v: json.loads(v.decode('utf-8')),
                    group_id=group_id,
                    session_timeout_ms=30000,
                    heartbeat_interval_ms=10000,
                    request_timeout_ms=40000
                )
                
                logger.info("Listening for training commands...")
                
                # Use polling with timeout instead of iterating directly
                while True:
                    message_batch = consumer.poll(timeout_ms=60000)
                    if not message_batch:
                        logger.info("Listening for training commands...")
                        continue
                        
                    for _, messages in message_batch.items():
                        for message in message_batch[_]:
                            try:
                                data = message.value
                                if not isinstance(data, dict):
                                    continue
                                    
                                self._debug_message("Received command", data)
                                
                                # Handle training command
                                if data.get('type') == 'start_training' and data.get('client_id') == self.client_id:
                                    self._handle_training_command(data)
                                    
                                # Handle completion
                                elif data.get('type') == 'fl_completed':
                                    logger.info("Training completed")
                                    consumer.close()
                                    return
                            except Exception as e:
                                logger.error(f"Error processing message: {str(e)}")
                                traceback.print_exc()
                
            except Exception as e:
                logger.error(f"Consumer error: {str(e)}")
                traceback.print_exc()
                time.sleep(10)  # Wait before reconnecting
                
            finally:
                if 'consumer' in locals():
                    try:
                        consumer.close()
                    except:
                        pass

    def _handle_training_command(self, data):
        """Handle individual training command"""
        round_num = data['round']
        model_version = data.get('model_version', round_num - 1)
        client_id = data.get('client_id')
        
        # Add explicit logging to debug
        logger.info(f"Received training command for round {round_num}, targeted for client {client_id}")
        
        # Only process if this command is for us
        if client_id != self.client_id:
            logger.info(f"Ignoring training command meant for {client_id}")
            return
            
        logger.info(f"Processing training command for round {round_num}")
        
        if round_num <= self.current_round:
            logger.info(f"Skipping round {round_num} (already completed - current round is {self.current_round})")
            return
            
        # Verify model version matches
        if model_version != (round_num - 1):
            logger.error(f"Model version mismatch: expected {round_num-1}, got {model_version}")
            return
            
        logger.info(f"Starting training for round {round_num}")
        
        # Load global model - ADD DETAILED LOGGING HERE
        logger.info(f"Attempting to load global model version {round_num - 1}")
        if not self.load_global_model(round_num - 1):
            logger.error("Failed to load global model")
            return
            
        # Train and update
        if self.train_local_model(round_num):
            self.send_model_update(round_num)
            self.current_round = round_num
            self._save_checkpoint()
        else:
            logger.error(f"Training failed for round {round_num}")
    
    def load_global_model(self, round_num):
        """Load global model for the given round with improved error handling"""
        if round_num < 0:
            # For first round, create a new model
            logger.info("Creating new model for first round")
            self.model = create_ra_model()
            return True
        
        model_path = os.path.join(self.model_dir, f'global_model_round_{round_num}.h5')
        abs_path = os.path.abspath(model_path)
        logger.info(f"Looking for global model at: {abs_path}")
        
        # Try multiple times to load the model (file might be in the process of being written)
        max_attempts = 3
        for attempt in range(max_attempts):
            if os.path.exists(model_path):
                logger.info(f"Found model file, loading from {model_path}")
                try:
                    # Define custom objects for loading with updated definitions
                    custom_objects = {
                        'MeanSquaredError': tf.keras.losses.MeanSquaredError,
                        'MeanAbsoluteError': tf.keras.metrics.MeanAbsoluteError,
                        'mean_squared_error': tf.keras.losses.MeanSquaredError(),
                        'mean_absolute_error': tf.keras.metrics.MeanAbsoluteError()
                    }
                    self.model = tf.keras.models.load_model(
                        model_path, 
                        custom_objects=custom_objects
                    )
                    logger.info(f"Successfully loaded model from {model_path}")
                    return True
                except Exception as e:
                    logger.error(f"Error loading model (attempt {attempt+1}/{max_attempts}): {e}")
                    traceback.print_exc()
                    time.sleep(5)  # Wait before retry
            else:
                logger.warning(f"Global model not found at {model_path} (attempt {attempt+1}/{max_attempts})")
                time.sleep(5)  # Wait before retry
        
        # If we get here, all attempts failed - create a new model
        logger.warning(f"Could not load global model after {max_attempts} attempts, creating new model")
        self.model = create_ra_model()
        return False
    
    def train_local_model(self, round_num, epochs=3):
        """Train model on local data with improved error handling"""
        logger.info(f"Training local model for round {round_num}")
        
        # Ensure data is loaded
        if self.data is None:
            self.load_data()
            
        # Ensure model is initialized
        if self.model is None:
            self.load_global_model(round_num - 1)
            
        # Get training data
        X_img_train = self.data['X_img_train']
        X_meta_train = self.data['X_meta_train'] 
        y_train = self.data['y_train']
        
        # Get validation data
        X_img_val = self.data['X_img_val']
        X_meta_val = self.data['X_meta_val']
        y_val = self.data['y_val']
        
        # Define callbacks for training
        callbacks = [
            tf.keras.callbacks.EarlyStopping(
                monitor='val_loss',
                patience=5,
                restore_best_weights=True
            )
        ]
        
        # Train model
        try:
            history = self.model.fit(
                [X_img_train, X_meta_train],
                y_train,
                epochs=epochs,
                batch_size=16,
                validation_data=([X_img_val, X_meta_val], y_val),
                callbacks=callbacks,
                verbose=1
            )
            
            # Get final metrics
            final_loss = history.history['val_loss'][-1]
            
            logger.info(f"Training complete - val_loss: {final_loss:.4f}")
            
            # Save local model
            local_model_path = os.path.join(self.model_dir, f'client_{self.client_id}_model_round_{round_num}.h5')
            self.model.save(local_model_path)
            logger.info(f"Saved local model to {local_model_path}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error during training: {e}")
            traceback.print_exc()
            return False
    
    def send_model_update(self, round_num):
        """Send model update to server with improved error handling"""
        logger.info(f"Sending model update for round {round_num}")
        
        try:
            # Serialize model weights
            weights = self.model.get_weights()
            serialized_weights = pickle.dumps(weights)
            hex_weights = serialized_weights.hex()
            
            # Check if message is too large
            estimated_size = len(hex_weights) + 500  # Add extra for message overhead
            
            if estimated_size > 950000:  # If larger than ~950KB (to be safe)
                logger.info("Model weights too large, sending in chunks")
                
                # Generate message ID
                message_id = str(uuid.uuid4())
                
                # Send metadata first
                metadata = {
                    'type': 'model_update_metadata',
                    'client_id': self.client_id,
                    'message_id': message_id,
                    'round': round_num,
                    'num_samples': self.data['num_samples'],
                    'timestamp': time.time()
                }
                
                if not self._send_with_retry('ra_model_updates', metadata):
                    logger.error("Failed to send metadata after multiple attempts")
                    return False
                
                # Split weights into chunks
                chunk_size = 450000  # ~450KB per chunk (reduced to be safer)
                total_chunks = (len(hex_weights) + chunk_size - 1) // chunk_size
                
                metadata['total_chunks'] = total_chunks
                if not self._send_with_retry('ra_model_updates', metadata):
                    logger.error("Failed to send metadata with chunk count after multiple attempts")
                    return False
                
                # Send chunks with retry for each
                success_count = 0
                for i in range(total_chunks):
                    start_idx = i * chunk_size
                    end_idx = min((i + 1) * chunk_size, len(hex_weights))
                    chunk = hex_weights[start_idx:end_idx]
                    
                    chunk_message = {
                        'type': 'model_chunk',
                        'client_id': self.client_id,
                        'message_id': message_id,
                        'chunk_id': i,
                        'data': chunk
                    }
                    
                    if self._send_with_retry('ra_model_updates', chunk_message):
                        success_count += 1
                    else:
                        logger.error(f"Failed to send chunk {i} after multiple attempts")
                
                logger.info(f"Sent {success_count}/{total_chunks} model chunks")
                return success_count == total_chunks
            else:
                # Send in a single message
                message = {
                    'type': 'model_update',
                    'client_id': self.client_id,
                    'round': round_num,
                    'num_samples': self.data['num_samples'],
                    'model_weights': hex_weights,
                    'timestamp': time.time()
                }
                
                if self._send_with_retry('ra_model_updates', message):
                    logger.info("Sent model update successfully")
                    return True
                else:
                    logger.error("Failed to send model update after multiple attempts")
                    return False
                
        except Exception as e:
            logger.error(f"Error sending model update: {e}")
            traceback.print_exc()
            return False
    
    def run(self):
        """Run the client with error handling"""
        try:
            # Load data
            if not self.load_data():
                logger.error("Failed to load data, exiting")
                return
            
            # Register with server
            self.register_with_server()
            
            # Start listening for training commands
            self.start_training_listener()
            
        except Exception as e:
            logger.error(f"Client error: {e}")
            traceback.print_exc()