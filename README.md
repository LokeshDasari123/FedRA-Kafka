# FedRA-Kafka: Federated Learning for Rheumatoid Arthritis Detection

FedRA-Kafka is a machine learning-powered web application and distributed training system designed to analyze medical imagery (X-rays) for arthritis detection. The project combines a user-friendly Django web interface with a secure, distributed Federated Learning backend powered by Apache Kafka.

## 🏗️ Project Structure

The repository is divided into two main components:

### 1. ArthriScan (Django Web Application)
A comprehensive web interface for doctors, admins, and patients to upload X-rays and view diagnostic predictions and heatmaps.
* **`frontend/`**: Handles user authentication (login/signup), profile management, and admin dashboards.
* **`xray_analyzer/`**: Manages the uploading of X-rays, runs the predictive ML models, and generates visual heatmaps of affected joint areas.

### 2. FL_Kafka (Federated Learning Backend)
The distributed machine learning pipeline that trains the arthritis detection model across multiple decentralized clients using Apache Kafka for communication.
* **`federated_server.py` & `run_server.py`**: Manages the global model aggregation.
* **`federated_client.py` & `run_client.py`**: Local nodes that train the model on local datasets before sending weights back to the server.
* **`data_preprocessing.py`**: Handles image normalization and dataset preparation.
* **`model_definition.py`**: Contains the Keras/TensorFlow deep learning model architecture.

## 💻 Tech Stack
* **Web Framework:** Django, HTML/CSS, Bootstrap
* **Machine Learning:** Python, TensorFlow/Keras, NumPy, Matplotlib
* **Distributed Communication:** Apache Kafka
* **Database:** SQLite (default for development)

## 🚀 Getting Started

### Prerequisites
* Python 3.10+
* Apache Kafka and Zookeeper installed and running locally
* Virtual Environment (`venv`)

### Installation & Setup

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/LokeshDasari123/FedRA-Kafka.git](https://github.com/LokeshDasari123/FedRA-Kafka.git)
   cd FedRA-Kafka
