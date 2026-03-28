#run_client.py
import argparse
from federated_client import FederatedClient

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Run Federated Learning Client')
    parser.add_argument('--client_id', type=str, required=True, help='Client identifier')
    parser.add_argument('--data_path', type=str, required=True, help='Path to CSV data file')
    parser.add_argument('--image_dir', type=str, required=True, help='Directory containing X-ray images')
    parser.add_argument('--model_dir', type=str, default='./fl_models', help='Directory to store models')
    parser.add_argument('--num_clients', type=int, default=None, help='Total number of clients (for data partitioning)')
    parser.add_argument('--client_idx', type=int, default=None, help='Index of this client (for data partitioning)')
    
    args = parser.parse_args()
    
    client = FederatedClient(
        client_id=args.client_id,
        data_csv_path=args.data_path,
        image_dir=args.image_dir,
        model_dir=args.model_dir,
        num_clients=args.num_clients,
        client_idx=args.client_idx
    )
    
    client.run()