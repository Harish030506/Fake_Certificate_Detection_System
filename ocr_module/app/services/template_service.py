"""
Template Matching Service
-------------------------
Compares the uploaded image against known reference templates (layout, structure)
using ORB feature matching.
"""

import os
import cv2
import logging

logger = logging.getLogger(__name__)

class TemplateService:
    def __init__(self, templates_folder: str = "assets/templates"):
        self.templates_folder = templates_folder
        self.orb = cv2.ORB_create()
        self.templates = self.load_templates()

    def load_templates(self) -> list:
        """
        Loads all template images from the assets folder.
        """
        templates = []
        if not os.path.exists(self.templates_folder):
            return templates
            
        for filename in os.listdir(self.templates_folder):
            path = os.path.join(self.templates_folder, filename)
            # Load in grayscale
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is not None:
                templates.append((filename, img))
        return templates

    def match_template(self, image_path: str) -> dict:
        """
        Compares the uploaded image against loaded templates.
        Returns the highest similarity score.
        """
        try:
            image = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
            if image is None:
                raise ValueError("Cannot read image for template matching.")

            if not self.templates:
                # If no templates are available, return a neutral similarity score
                return {"similarity_score": 0.5}

            # Extract features for query image
            kp1, des1 = self.orb.detectAndCompute(image, None)
            if des1 is None:
                return {"similarity_score": 0.0}

            bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
            best_score = 0.0

            for _, template_img in self.templates:
                kp2, des2 = self.orb.detectAndCompute(template_img, None)
                if des2 is None:
                    continue

                matches = bf.match(des1, des2)
                # Calculate a rough similarity score based on number of matches
                # A high number of ORB matches suggests high structural alignment
                score = min(len(matches) / 200.0, 1.0)
                if score > best_score:
                    best_score = score

            return {
                "similarity_score": round(best_score, 3)
            }
        except Exception as e:
            logger.exception("Template matching failed.")
            return {"similarity_score": 0.0}
