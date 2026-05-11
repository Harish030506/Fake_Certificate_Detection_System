"""
Computer Vision Service
-----------------------
Validates image-level properties using OpenCV to detect blur, contrast issues, 
noise, tampering, and to check for the presence of a seal, logo, or signature.
Upgraded with PyTorch ResNet18 for CNN-based image forgery detection.
"""

import os
import cv2
import numpy as np
import logging

logger = logging.getLogger(__name__)

class CVService:
    def __init__(self):
        # Initialize ORB detector for feature matching (logos/seals)
        self.orb = cv2.ORB_create()
        self._model = None
        self._transform = None
        self._device = None

    def _load_cnn_model(self):
        """Lazy load the ResNet18 model."""
        if self._model is not None:
            return

        logger.info("Loading PyTorch CNN model (ResNet18) for CV Service...")
        try:
            import torch
            import torchvision.transforms as transforms
            from torchvision.models import resnet18, ResNet18_Weights
            import torch.nn as nn

            self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self._model = resnet18(weights=ResNet18_Weights.DEFAULT)
            num_ftrs = self._model.fc.in_features
            self._model.fc = nn.Linear(num_ftrs, 2)
            
            # Load fine-tuned weights if available
            weights_path = os.path.join("models", "resnet18_finetuned.pth")
            if os.path.exists(weights_path):
                self._model.load_state_dict(torch.load(weights_path, map_location=self._device))
                logger.info("Fine-tuned CNN weights loaded successfully.")
            else:
                logger.warning("No fine-tuned CNN weights found at %s. Model will be disabled to prevent random noise predictions.", weights_path)
                self._model = "FAILED"
                return

            self._model = self._model.to(self._device)
            self._model.eval()

            self._transform = transforms.Compose([
                transforms.ToPILImage(),
                transforms.Resize((224, 224)),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ])
            logger.info("CNN model loaded and ready.")
        except ImportError as e:
            logger.error("Failed to import torch/torchvision. CNN will be disabled. %s", e)
            self._model = "FAILED"
        except Exception as e:
            logger.error("Error loading CNN model: %s", e)
            self._model = "FAILED"

    def preprocess_image(self, image_path: str):
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"Could not load image at {image_path}")
            
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        normalized = cv2.normalize(gray, None, 0, 255, cv2.NORM_MINMAX)
        return image, normalized

    def cnn_fraud_detection(self, image) -> dict:
        """
        Uses PyTorch CNN to predict if the image is a forgery.
        Returns a cnn_score (0-1, higher means more likely fake) and a label.
        """
        self._load_cnn_model()
        
        if self._model is None or self._model == "FAILED":
            # Fallback
            return {"cnn_score": 0.5, "label": "unknown"}

        try:
            import torch
            import torch.nn.functional as F

            # image is BGR from cv2, convert to RGB
            img_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            input_tensor = self._transform(img_rgb).unsqueeze(0).to(self._device)

            with torch.no_grad():
                outputs = self._model(input_tensor)
                probs = F.softmax(outputs, dim=1)
                
                # Assuming index 0 is Real, index 1 is Fake
                fake_prob = probs[0][1].item()
                
            label = "fake" if fake_prob > 0.5 else "real"
            return {"cnn_score": round(fake_prob, 3), "label": label}

        except Exception as e:
            logger.error("CNN inference failed: %s", e)
            return {"cnn_score": 0.5, "label": "error"}

    def detect_blur(self, gray_image) -> float:
        return cv2.Laplacian(gray_image, cv2.CV_64F).var()

    def detect_contrast(self, gray_image) -> float:
        return gray_image.std()

    def detect_noise(self, gray_image) -> float:
        blurred = cv2.GaussianBlur(gray_image, (5, 5), 0)
        noise = cv2.absdiff(gray_image, blurred)
        return float(np.mean(noise))

    def match_logo(self, gray_image, logos_folder: str = "assets/logos") -> float:
        if not os.path.exists(logos_folder) or not os.listdir(logos_folder):
            return 0.5 

        kp1, des1 = self.orb.detectAndCompute(gray_image, None)
        if des1 is None:
            return 0.0

        bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
        best_score = 0.0

        for filename in os.listdir(logos_folder):
            logo_path = os.path.join(logos_folder, filename)
            logo = cv2.imread(logo_path, cv2.IMREAD_GRAYSCALE)
            if logo is None:
                continue
                
            kp2, des2 = self.orb.detectAndCompute(logo, None)
            if des2 is None:
                continue

            matches = bf.match(des1, des2)
            score = min(len(matches) / 50.0, 1.0) 
            if score > best_score:
                best_score = score

        return best_score

    def match_font(self, gray_image, fonts_folder: str = "assets/fonts") -> float:
        if not os.path.exists(fonts_folder) or not os.listdir(fonts_folder):
            return 0.5 

        best_score = 0.0

        for filename in os.listdir(fonts_folder):
            font_path = os.path.join(fonts_folder, filename)
            font_template = cv2.imread(font_path, cv2.IMREAD_GRAYSCALE)
            if font_template is None:
                continue
                
            # If the font crop is larger than the image, we can't match it
            if font_template.shape[0] > gray_image.shape[0] or font_template.shape[1] > gray_image.shape[1]:
                continue

            res = cv2.matchTemplate(gray_image, font_template, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, _ = cv2.minMaxLoc(res)
            
            if max_val > best_score:
                best_score = max_val

        return best_score

    def detect_seal(self, gray_image) -> bool:
        blurred = cv2.medianBlur(gray_image, 5)
        circles = cv2.HoughCircles(
            blurred, 
            cv2.HOUGH_GRADIENT, 
            dp=1, 
            minDist=20,
            param1=50, 
            param2=30, 
            minRadius=20, 
            maxRadius=150
        )
        return circles is not None and len(circles) > 0

    def detect_signature(self, gray_image) -> bool:
        _, thresh = cv2.threshold(gray_image, 150, 255, cv2.THRESH_BINARY_INV)
        density = np.sum(thresh == 255) / (thresh.shape[0] * thresh.shape[1])
        return bool(0.02 < density < 0.15)

    def detect_tampering(self, image) -> float:
        encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 90]
        _, encoded_img = cv2.imencode('.jpg', image, encode_param)
        decoded_img = cv2.imdecode(encoded_img, 1)

        diff = cv2.absdiff(image, decoded_img)
        diff_max = np.max(diff, axis=2)
        score = float(np.mean(diff_max))
        return min(score / 5.0, 1.0)

    def analyze_certificate(self, image_path: str) -> dict:
        try:
            image, gray = self.preprocess_image(image_path)
            
            blur_val = self.detect_blur(gray)
            contrast_val = self.detect_contrast(gray)
            noise_val = self.detect_noise(gray)
            logo_sim = self.match_logo(gray)
            font_sim = self.match_font(gray)
            has_seal = self.detect_seal(gray)
            has_sig = self.detect_signature(gray)
            tamper_score = self.detect_tampering(image)

            issues = []
            rule_score = 0.0
            
            if blur_val < 100:
                issues.append("Image is highly blurred.")
                rule_score += 0.2
            if not has_seal:
                issues.append("No official seal detected.")
                rule_score += 0.15
            if not has_sig:
                issues.append("No signature detected.")
                rule_score += 0.15
            if font_sim < 0.4:
                issues.append("Font inconsistency detected (failed to match standard font samples).")
                rule_score += 0.15
            if tamper_score > 0.6:
                issues.append("High likelihood of image tampering detected.")
                rule_score += 0.3
                
            rule_score = min(rule_score, 1.0)

            # --- ML Integration ---
            cnn_result = self.cnn_fraud_detection(image)
            cnn_score = cnn_result["cnn_score"]

            # Combined score (e.g., 50% rule based, 50% CNN)
            fraud_score = (rule_score * 0.5) + (cnn_score * 0.5)

            return {
                "fraud_score": round(fraud_score, 3),
                "issues": issues,
                "rule_score": round(rule_score, 3),
                "cnn_score": cnn_score,
                "cnn_label": cnn_result["label"],
                "details": {
                    "blur_score": round(blur_val, 2),
                    "contrast_score": round(contrast_val, 2),
                    "noise_score": round(noise_val, 2),
                    "logo_similarity": round(logo_sim, 2),
                    "font_similarity": round(font_sim, 2),
                    "seal_detected": has_seal,
                    "signature_detected": has_sig,
                    "tampering_score": round(tamper_score, 2)
                }
            }
        except Exception as e:
            logger.exception("CV analysis failed.")
            return {
                "fraud_score": 0.5,
                "issues": [f"CV Processing Error: {str(e)}"],
                "rule_score": 0.5,
                "cnn_score": 0.5,
                "cnn_label": "error",
                "details": {}
            }
