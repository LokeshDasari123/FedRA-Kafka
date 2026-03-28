# run_server.py
import argparse
from federated_server import FederatedServer

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Run Federated Learning Server')
    parser.add_argument('--rounds', type=int, default=5, help='Number of training rounds')
    parser.add_argument('--model_dir', type=str, default='./fl_models', help='Directory to store models')
    parser.add_argument('--min_clients', type=int, default=3, help='Minimum number of clients to wait for')
    
    args = parser.parse_args()
    
    server = FederatedServer(
        model_dir=args.model_dir,
        total_rounds=args.rounds,
        min_clients=args.min_clients
    )
    
    server.run()
