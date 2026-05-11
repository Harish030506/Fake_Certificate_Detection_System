'''Demo script for BinaryClassifier Service
-----------------------------------------
Shows how to obtain the classifier and make a prediction using a synthetic feature set.
'''

import json

# Import the helper that returns a ready‑to‑use BinaryClassifier instance
from binary_classifier import get_binary_classifier

def main():
    # Example feature vector (7 floats) – order matches the service expectations:
    # [ocr_conf, cv_score, cnn_score, nlp_score, bert_score, template_score, bc_verified]
    example_features = [0.95, 0.1, 0.2, 0.15, 0.2, 0.85, 1]
    classifier = get_binary_classifier()
    result = classifier.predict(example_features)
    print("Prediction result:")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
