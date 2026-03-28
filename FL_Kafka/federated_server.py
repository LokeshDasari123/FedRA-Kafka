#federated_server.py
import os
import numpy as np
import tensorflow as tf
import json
import pickle
import time
import logging
import threading
import traceback
from kafka import KafkaProducer, KafkaConsumer
from model_definition import create_ra_model

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class FederatedServer:
    def __init__(self, 
                model_dir='./fl_models', 
                total_rounds=5,
                bootstrap_servers=['127.0.0.1:9092'],
                min_clients=3):  # Added min_clients parameter
        """Initialize federated server"""
        self.model_dir = model_dir
        self.total_rounds = total_rounds
        self.bootstrap_servers = bootstrap_servers
        self.min_clients = min_clients  # Store min_clients
        
        # Create model directory
        os.makedirs(model_dir, exist_ok=True)
        
        # Initialize Kafka producer
        self.producer = KafkaProducer(
            bootstrap_servers=bootstrap_servers,
            value_serializer=lambda v: json.dumps(v).encode('utf-8'),
            retries=5,  # Add retry configuration
            acks='all',  # Wait for all replicas to acknowledge
            retry_backoff_ms=1000,  # Start with 1s backoff
            request_timeout_ms=30000  # 30s timeout for requests
        )
        
        # Initialize tracking variables
        self.active_clients = set()
        self.client_samples = {}
        self.client_models = {}
        self.model_chunks = {}
        self.current_round = 0  # Always start at round 0
        
        # Initialize model
        self.model = create_ra_model()
        
        # Save initial model
        initial_model_path = os.path.join(model_dir, 'global_model_round_0.h5')
        self.model.save(initial_model_path)
        
        logger.info(f"Initialized server with {total_rounds} rounds, currently at round {self.current_round}")
        logger.info(f"Waiting for at least {min_clients} clients before starting")

        # Add checkpoint file
        self.checkpoint_file = os.path.join(model_dir, 'server_checkpoint.json')
        self._load_checkpoint()
    
    def _debug_message(self, title, message):
        """Log message details for debugging"""
        try:
            message_type = message.get('type', 'unknown')
            client_id = message.get('client_id', 'all')
            round_num = message.get('round', -1)
            
            logger.info(f"[{title}] Type: {message_type}, Client: {client_id}, Round: {round_num}")
        except Exception:
            logger.info(f"[{title}] Raw: {message}")
    
    def _save_checkpoint(self):
        """Save server state"""
        try:
            checkpoint = {
                'current_round': self.current_round,
                'active_clients': list(self.active_clients),
                'last_update': time.time()
            }
            
            with open(self.checkpoint_file, 'w') as f:
                json.dump(checkpoint, f)
                
            logger.info(f"Saved checkpoint for round {self.current_round}")
        except Exception as e:
            logger.error(f"Error saving checkpoint: {e}")
    
    def _load_checkpoint(self):
        """Load server state"""
        if os.path.exists(self.checkpoint_file):
            try:
                with open(self.checkpoint_file, 'r') as f:
                    checkpoint = json.load(f)
                
                self.current_round = checkpoint.get('current_round', 0)
                active_clients = checkpoint.get('active_clients', [])
                self.active_clients = set(active_clients)
                
                logger.info(f"Loaded checkpoint for round {self.current_round}")
                return True
            except Exception as e:
                logger.error(f"Error loading checkpoint: {e}")
        
        return False
    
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
                
                # Exponential backoff
                wait_time = 2 ** attempt
                time.sleep(wait_time)
        
        return False
    
    def register_clients(self):
        """Listen for client registrations"""
        logger.info("Waiting for client registrations...")
        
        # Create a NEW consumer group for each registration session
        group_id = f"server-registration-{int(time.time())}"
        
        consumer = KafkaConsumer(
            'ra_model_updates',
            bootstrap_servers=self.bootstrap_servers,
            auto_offset_reset='earliest',  # Changed to 'earliest'
            value_deserializer=lambda v: json.loads(v.decode('utf-8')),
            group_id=group_id,
            consumer_timeout_ms=300000  # Increased to 5 minutes
        )
        
        start_time = time.time()
        registration_timeout = 300  # 5 minutes
        
        try:
            while time.time() - start_time < registration_timeout:
                try:
                    # Process messages with a shorter timeout
                    messages = consumer.poll(timeout_ms=10000)  # 10 second poll
                    
                    if not messages:
                        logger.info(f"Waiting for clients... ({len(self.active_clients)}/{self.min_clients} registered so far)")
                        continue
                        
                    for _, message_batch in messages.items():
                        for message in message_batch:
                            try:
                                data = message.value
                                if not isinstance(data, dict):
                                    logger.error(f"Received non-dictionary data: {data}")
                                    continue
                                
                                self._debug_message("Received registration", data)
                                
                                if data.get('type') == 'client_registration':
                                    self._process_registration(data)
                            except Exception as e:
                                logger.error(f"Error processing message: {str(e)}")
                                traceback.print_exc()
                                
                    # Check if we have enough clients
                    if len(self.active_clients) >= self.min_clients:
                        logger.info(f"Registered required {len(self.active_clients)}/{self.min_clients} clients, proceeding...")
                        break
                        
                except Exception as e:
                    logger.error(f"Registration error: {str(e)}")
                    traceback.print_exc()
                    time.sleep(5)
        
        finally:
            try:
                consumer.close()
                logger.info("Registration consumer closed")
            except Exception as e:
                logger.error(f"Error closing consumer: {str(e)}")
        
        logger.info(f"Registration complete. Active clients: {self.active_clients}")

    def _process_registration(self, data):
        """Handle individual registration"""
        client_id = data['client_id']
        num_samples = data['num_samples']
        
        self.active_clients.add(client_id)
        self.client_samples[client_id] = num_samples
        
        # Send acknowledgment
        ack = {
            'type': 'registration_ack',
            'client_id': client_id,
            'server_time': time.time()
        }
        
        if self._send_with_retry('ra_global_model', ack):
            logger.info(f"Sent acknowledgment to client {client_id}")
        else:
            logger.error(f"Failed to send ack to {client_id} after multiple attempts")
        
        logger.info(f"Registered client {client_id} with {num_samples} samples")
        self._save_checkpoint()
    
    def start_model_update_consumer(self):
        """Start consumer thread for model updates"""
        def consume_model_updates():
            # Create a NEW consumer group for each session to avoid conflicts
            group_id = f'server-model-updates-{int(time.time())}'
            
            consumer = KafkaConsumer(
                'ra_model_updates',
                bootstrap_servers=self.bootstrap_servers,
                auto_offset_reset='latest',
                value_deserializer=lambda v: json.loads(v.decode('utf-8')),
                group_id=group_id,
                consumer_timeout_ms=30000  # Add timeout to prevent blocking indefinitely
            )
            
            logger.info(f"Started model update consumer with group {group_id}")
            
            while True:
                try:
                    # Use poll instead of iteration to avoid blocking indefinitely
                    message_batch = consumer.poll(timeout_ms=5000)
                    
                    if not message_batch:
                        time.sleep(0.1)  # Brief pause to avoid CPU spinning
                        continue
                        
                    for _, messages in message_batch.items():
                        for message in messages:
                            try:
                                data = message.value
                                
                                # Fix: Check if data is a dictionary before accessing by key
                                if not isinstance(data, dict):
                                    logger.error(f"Received non-dictionary data: {data}")
                                    continue
                                
                                self._debug_message("Received update", data)
                                
                                if data.get('type') == 'model_update':
                                    # Complete model update
                                    self.handle_model_update(data)
                                elif data.get('type') == 'model_update_metadata':
                                    # Metadata for chunked model
                                    self.handle_model_update_metadata(data)
                                elif data.get('type') == 'model_chunk':
                                    # Model chunk
                                    self.handle_model_chunk(data)
                                    
                            except Exception as e:
                                logger.error(f"Error processing model update message: {e}")
                                traceback.print_exc()
                except Exception as e:
                    logger.error(f"Error in model update consumer: {e}")
                    traceback.print_exc()
                    time.sleep(5)  # Brief pause after error
        
        # Start thread
        consumer_thread = threading.Thread(target=consume_model_updates)
        consumer_thread.daemon = True
        consumer_thread.start()
        
        logger.info("Model update consumer thread started")
    
    def handle_model_update(self, data):
        """Handle complete model update"""
        try:
            client_id = data['client_id']
            round_num = data['round']
            num_samples = data['num_samples']
            
            # Check round
            if round_num != self.current_round:
                logger.warning(f"Received model from client {client_id} for round {round_num}, current round is {self.current_round}")
                return
                
            # Deserialize weights
            model_weights = pickle.loads(bytes.fromhex(data['model_weights']))
            
            # Store model and sample count
            self.client_models[client_id] = model_weights
            self.client_samples[client_id] = num_samples
            
            logger.info(f"Received model update from client {client_id} for round {round_num}")
            logger.info(f"Have {len(self.client_models)}/{len(self.active_clients)} models for round {round_num}")
            
        except Exception as e:
            logger.error(f"Error handling model update: {e}")
            traceback.print_exc()
    
    def handle_model_update_metadata(self, data):
        """Handle metadata for chunked model update"""
        try:
            client_id = data['client_id']
            message_id = data['message_id']
            
            # If total_chunks is provided, initialize storage
            if 'total_chunks' in data:
                total_chunks = data['total_chunks']
                round_num = data.get('round', self.current_round)
                num_samples = data.get('num_samples', 0)
                
                # Check round
                if round_num != self.current_round:
                    logger.warning(f"Received model metadata from client {client_id} for round {round_num}, current round is {self.current_round}")
                    return
                    
                # Initialize tracking for this model
                key = (client_id, message_id)
                self.model_chunks[key] = {
                    'client_id': client_id,
                    'round': round_num,
                    'num_samples': num_samples,
                    'chunks': {},
                    'total_chunks': total_chunks
                }
                
                logger.info(f"Expecting {total_chunks} chunks from client {client_id} for round {round_num}")
        except Exception as e:
            logger.error(f"Error handling model update metadata: {e}")
            traceback.print_exc()
    
    def handle_model_chunk(self, data):
        """Handle model chunk"""
        try:
            client_id = data['client_id']
            message_id = data['message_id']
            chunk_id = data['chunk_id']
            chunk_data = data['data']
            
            key = (client_id, message_id)
            
            # Store chunk
            if key in self.model_chunks:
                self.model_chunks[key]['chunks'][str(chunk_id)] = chunk_data
                
                # Check if all chunks received
                received = len(self.model_chunks[key]['chunks'])
                expected = self.model_chunks[key]['total_chunks']
                
                logger.info(f"Received chunk {chunk_id}, now have {received}/{expected} for client {client_id}")
                
                if received == expected:
                    # Process complete model
                    self.process_complete_model(key)
            else:
                logger.warning(f"Received chunk for unknown message: {client_id}, {message_id}")
                
        except Exception as e:
            logger.error(f"Error handling model chunk: {e}")
            traceback.print_exc()
    
    def process_complete_model(self, key):
        """Process a complete model from chunks"""
        try:
            chunk_data = self.model_chunks[key]
            client_id = chunk_data['client_id']
            round_num = chunk_data['round']
            num_samples = chunk_data['num_samples']
            
            # Check round
            if round_num != self.current_round:
                logger.warning(f"Completed model from client {client_id} for round {round_num}, current round is {self.current_round}")
                return
                
            # Reassemble chunks
            chunks = chunk_data['chunks']
            total_expected = chunk_data['total_chunks']
            
            if len(chunks) < total_expected:
                logger.warning(f"Incomplete chunks for client {client_id}: {len(chunks)}/{total_expected}")
                return
                
            # Sort chunk IDs numerically
            chunk_ids = sorted(int(i) for i in chunks.keys())
            
            # Verify we have all chunks
            if len(chunk_ids) != total_expected or chunk_ids[-1] != total_expected - 1:
                logger.warning(f"Missing chunks for client {client_id}")
                return
                
            # Reassemble in correct order
            reassembled = ''.join([chunks[str(i)] for i in chunk_ids])
            
            # Deserialize weights
            try:
                weights = pickle.loads(bytes.fromhex(reassembled))
            except Exception as e:
                logger.error(f"Error deserializing model weights: {e}")
                return
            
            # Store model and sample count
            self.client_models[client_id] = weights
            self.client_samples[client_id] = num_samples
            
            logger.info(f"Processed complete model from client {client_id} for round {round_num}")
            logger.info(f"Have {len(self.client_models)}/{len(self.active_clients)} models for round {round_num}")
            
            # Clean up
            del self.model_chunks[key]
            
        except Exception as e:
            logger.error(f"Error processing complete model: {e}")
            traceback.print_exc()
    
    def aggregate_models(self):
        """Aggregate client models using weighted averaging"""
        if not self.client_models:
            logger.warning("No client models to aggregate")
            return False
            
        logger.info(f"Aggregating {len(self.client_models)} models")
        
        try:
            # Get weights from current global model
            global_weights = self.model.get_weights()
            
            # Initialize new weights with zeros
            aggregated_weights = [np.zeros_like(w) for w in global_weights]
            
            # Calculate total sample count
            total_samples = sum(self.client_samples.values())
            
            # Perform weighted average
            for client_id, weights in self.client_models.items():
                # Get weight for this client (proportion of samples)
                client_weight = self.client_samples[client_id] / total_samples
                logger.info(f"Client {client_id} weight: {client_weight:.4f}")
                
                # Add weighted contribution
                for i, w in enumerate(weights):
                    aggregated_weights[i] += w * client_weight
            
            # Update global model
            self.model.set_weights(aggregated_weights)
            
            # Save model
            model_path = os.path.join(self.model_dir, f'global_model_round_{self.current_round + 1}.h5')
            self.model.save(model_path)
            
            logger.info(f"Saved aggregated model for round {self.current_round + 1} to {model_path}")
            
            # Increment round
            self.current_round += 1
            self._save_checkpoint()
            
            # Clear client models for next round
            self.client_models = {}
            
            return True
            
        except Exception as e:
            logger.error(f"Error aggregating models: {e}")
            traceback.print_exc()
            return False
    
    def start_round(self):
        """Start a new round of training"""
        logger.info(f"Starting round {self.current_round + 1}")
        
        for client_id in self.active_clients:
            try:
                # Create message
                message = {
                    'type': 'start_training',
                    'client_id': client_id,
                    'round': self.current_round + 1,
                    'model_version': self.current_round,
                    'timestamp': time.time()
                }
                
                # Send message with retry
                if self._send_with_retry('ra_global_model', message):
                    logger.info(f"Sent start_training to client {client_id} for round {self.current_round + 1}")
                else:
                    logger.error(f"Failed to send training command to client {client_id}")
                
            except Exception as e:
                logger.error(f"Error starting round for client {client_id}: {e}")
    
    def wait_for_round_completion(self, timeout=600):
        """Wait for all clients to complete the current round"""
        start_time = time.time()
        expected_clients = len(self.active_clients)
        
        logger.info(f"Waiting for {expected_clients} clients to complete round {self.current_round + 1}")
        
        while time.time() - start_time < timeout:
            received_models = len(self.client_models)
            
            # Log progress every 30 seconds
            if int(time.time() - start_time) % 30 == 0:
                logger.info(f"Round {self.current_round + 1} progress: {received_models}/{expected_clients} models received")
            
            if received_models >= expected_clients:
                logger.info(f"All clients completed round {self.current_round + 1}")
                return True
                
            # Check if majority completed (over 75%)
            if received_models > expected_clients * 0.75 and received_models > 0:
                logger.info(f"Received {received_models}/{expected_clients} models (>75%), proceeding with aggregation")
                return True
                
            time.sleep(5)
        
        logger.warning(f"Timeout waiting for clients. Received {len(self.client_models)}/{expected_clients} models")
        
        # If we have some models, continue
        return len(self.client_models) > 0
    
    def notify_completion(self):
        """Notify clients of training completion"""
        completion_message = {
            'type': 'fl_completed',
            'final_round': self.current_round,
            'timestamp': time.time()
        }
        
        self._send_with_retry('ra_global_model', completion_message)
        logger.info("Sent completion notification to all clients")
    
    def run_federated_learning(self):
        """Run the federated learning process"""
        try:
            # Run for specified number of rounds
            while self.current_round < self.total_rounds:
                logger.info(f"Starting round {self.current_round + 1}/{self.total_rounds}")
                
                # Start the round
                self.start_round()
                
                # Wait for completion
                round_completed = self.wait_for_round_completion()
                
                if round_completed:
                    # Aggregate models
                    aggregation_success = self.aggregate_models()
                    
                    if not aggregation_success:
                        logger.error("Model aggregation failed")
                        break
                else:
                    logger.warning("Round did not complete successfully, stopping training")
                    break
                
                # Brief pause between rounds
                time.sleep(3)
            
            # Notify clients of completion
            self.notify_completion()
            
            logger.info(f"Federated training completed after {self.current_round} rounds")
            logger.info(f"Final model saved at {os.path.join(self.model_dir, f'global_model_round_{self.current_round}.h5')}")
            
        except Exception as e:
            logger.error(f"Error running federated training: {e}")
            traceback.print_exc()
    
    def run(self):
        """Run the server"""
        try:
            # Start model update consumer FIRST
            self.start_model_update_consumer()
            logger.info("Waiting 5 seconds for consumer to initialize...")
            time.sleep(5)  # Give consumer thread time to fully initialize
            
            # Then register clients
            self.register_clients()
            
            # Verify we have enough clients
            if len(self.active_clients) < self.min_clients:
                logger.error(f"Only {len(self.active_clients)} clients registered (need {self.min_clients})")
                return
            
            logger.info(f"Starting federated learning with {len(self.active_clients)} clients")
            logger.info("Waiting 3 seconds before starting training rounds...")
            time.sleep(3)  # Brief pause before starting training
            
            # Run federated learning
            self.run_federated_learning()
            
        except Exception as e:
            logger.error(f"Fatal error in server: {str(e)}")
            traceback.print_exc()
        finally:
            try:
                # Clean up resources
                self.producer.close()
                logger.info("Producer closed")
            except:
                pass
            logger.info("Server completed")