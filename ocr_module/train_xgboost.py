import os
import argparse
import logging
import pandas as pd
import numpy as np
import pickle
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

def train_xgboost(csv_path: str, model_save_path: str):
    """
    Trains an XGBoost binary classifier using real telemetry data.
    The CSV must contain columns:
    ocr_conf, cv_score, cnn_score, nlp_score, bert_score, template_score, bc_verified, label
    where label is 0 (genuine) or 1 (fake).
    """
    if not os.path.exists(csv_path):
        logger.error(f"CSV file '{csv_path}' not found.")
        logger.info("Please create a CSV with real pipeline output data and a 'label' column (0=genuine, 1=fake).")
        return

    try:
        df = pd.read_csv(csv_path)
    except Exception as e:
        logger.error(f"Failed to read CSV: {e}")
        return

    required_cols = ['ocr_conf', 'cv_score', 'cnn_score', 'nlp_score', 'bert_score', 'template_score', 'bc_verified', 'label']
    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        logger.error(f"Missing required columns in CSV: {missing_cols}")
        return

    # Drop any rows with missing values
    df = df.dropna(subset=required_cols)

    feature_cols = ['ocr_conf', 'cv_score', 'cnn_score', 'nlp_score', 'bert_score', 'template_score', 'bc_verified']
    X = df[feature_cols].values
    y = df['label'].values

    if len(np.unique(y)) < 2:
        logger.error("Dataset must contain both genuine (0) and fake (1) examples.")
        return

    logger.info(f"Loaded {len(df)} records. Training XGBoost model...")

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    clf = xgb.XGBClassifier(
        objective="binary:logistic",
        eval_metric="logloss",
        use_label_encoder=False,
        n_estimators=100,
        max_depth=4,
        learning_rate=0.1,
        subsample=0.9,
        colsample_bytree=0.9
    )

    clf.fit(X_train, y_train)

    # Evaluate
    y_pred = clf.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    logger.info(f"Test Accuracy: {acc:.4f}")
    logger.info("\n" + classification_report(y_test, y_pred, target_names=["Genuine", "Fake"]))

    # Save model
    os.makedirs(os.path.dirname(model_save_path), exist_ok=True)
    with open(model_save_path, "wb") as f:
        pickle.dump(clf, f)
    
    logger.info(f"Model saved successfully to {model_save_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train XGBoost for Certificate Fraud Decision")
    parser.add_argument("--csv_path", type=str, default="data/xgb_dataset.csv", help="Path to CSV dataset")
    parser.add_argument("--model_save_path", type=str, default="models/binary_xgb.pkl", help="Path to save the trained model")
    args = parser.parse_args()

    train_xgboost(args.csv_path, args.model_save_path)
