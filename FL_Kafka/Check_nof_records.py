#Check_nof_records.py
import os
import pandas as pd

# Set your paths
images_folder = 'PreparedSharpDataForStudy_1'  # Replace with your actual folder
dataset_path = 'PreparedSharpDataForStudy_1\data\data.csv'     # Replace with your actual dataset path

# Load dataset
if dataset_path.endswith('.csv'):
    df = pd.read_csv(dataset_path)
elif dataset_path.endswith('.xlsx'):
    df = pd.read_excel(dataset_path)
else:
    raise ValueError("Unsupported dataset format. Use .csv or .xlsx")

# Convert exam_number to string
df['exam_number'] = df['exam_number'].astype(str)

# Get all image files
image_files = [f for f in os.listdir(images_folder) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]

# Create a set of image base names without extensions
image_base_names = set(os.path.splitext(f)[0] for f in image_files)

# Match images named exactly like DX<exam_number>
matched_images = []

for exam_num in df['exam_number']:
    expected_name = f'DX{exam_num}'
    if expected_name in image_base_names:
        matched_images.append(expected_name)

# Print summary
print(f"Total number of images in folder: {len(image_files)}")
print(f"Total number of entries in dataset: {len(df)}")
print(f"\nNumber of matching images: {len(matched_images)}")
# print("Matching image base names:")
# for name in matched_images:
#     print(name)
