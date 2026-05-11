import pandas as pd
import numpy as np
import os

def generate_data(num_samples=5000):
    np.random.seed(42)
    
    # Generate labels: 50% genuine (0), 50% fake (1)
    labels = np.random.randint(0, 2, num_samples)
    
    data = []
    for label in labels:
        if label == 0:
            # Genuine characteristics
            ocr_conf = np.clip(np.random.normal(0.9, 0.08), 0.0, 1.0)
            cv_score = np.clip(np.random.normal(0.1, 0.08), 0.0, 1.0)
            cnn_score = np.clip(np.random.normal(0.1, 0.08), 0.0, 1.0)
            nlp_score = np.clip(np.random.normal(0.1, 0.08), 0.0, 1.0)
            bert_score = np.clip(np.random.normal(0.1, 0.08), 0.0, 1.0)
            template_score = np.clip(np.random.normal(0.9, 0.08), 0.0, 1.0)
            bc_verified = np.random.choice([0, 1], p=[0.05, 0.95])
        else:
            # Fake characteristics
            ocr_conf = np.clip(np.random.normal(0.4, 0.2), 0.0, 1.0)
            cv_score = np.clip(np.random.normal(0.7, 0.2), 0.0, 1.0)
            cnn_score = np.clip(np.random.normal(0.7, 0.2), 0.0, 1.0)
            nlp_score = np.clip(np.random.normal(0.6, 0.2), 0.0, 1.0)
            bert_score = np.clip(np.random.normal(0.6, 0.2), 0.0, 1.0)
            template_score = np.clip(np.random.normal(0.3, 0.2), 0.0, 1.0)
            bc_verified = np.random.choice([0, 1], p=[0.95, 0.05])
            
        data.append([
            round(ocr_conf, 3), 
            round(cv_score, 3), 
            round(cnn_score, 3), 
            round(nlp_score, 3), 
            round(bert_score, 3), 
            round(template_score, 3), 
            bc_verified, 
            label
        ])
        
    df = pd.DataFrame(data, columns=['ocr_conf', 'cv_score', 'cnn_score', 'nlp_score', 'bert_score', 'template_score', 'bc_verified', 'label'])
    return df

if __name__ == "__main__":
    file_path = "c:/Users/navin/Desktop/DT/ocr_module/data/xgb_dataset.csv"
    
    # Generate 5000 records
    df_synthetic = generate_data(5000)
    
    # Save to CSV
    df_synthetic.to_csv(file_path, index=False)
    print(f"Successfully generated {len(df_synthetic)} synthetic records and saved to {file_path}")
