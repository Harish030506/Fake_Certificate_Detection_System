import cv2
import os
import glob
import sys

def main():
    templates_dir = "assets/templates"
    logos_dir = "assets/logos"
    seals_dir = "assets/seals"
    fonts_dir = "assets/fonts"

    os.makedirs(logos_dir, exist_ok=True)
    os.makedirs(seals_dir, exist_ok=True)
    os.makedirs(fonts_dir, exist_ok=True)

    # Allow passing a specific image or processing all in templates folder
    if len(sys.argv) > 1:
        image_paths = [sys.argv[1]]
    else:
        # Search for common image formats
        image_paths = glob.glob(os.path.join(templates_dir, "*.png"))
        image_paths.extend(glob.glob(os.path.join(templates_dir, "*.jpg")))
        image_paths.extend(glob.glob(os.path.join(templates_dir, "*.jpeg")))

    if not image_paths:
        print(f"No images found in '{templates_dir}'.")
        print("Please place your certificate templates there first!")
        return

    print("\n" + "="*40)
    print("       ASSET CROPPING TOOL")
    print("="*40)
    print("Instructions:")
    print("1. A window will open showing your certificate.")
    print("2. Click and drag a box around a LOGO or SEAL.")
    print("3. Press ENTER to confirm the selection.")
    print("4. Press 'l' for Logo, 's' for Seal, or 'f' for Font sample.")
    print("5. To skip an image, click on the image window and press 'n'.")
    print("6. To quit entirely, press 'q'.")
    print("="*40 + "\n")

    for img_path in image_paths:
        img_name = os.path.basename(img_path)
        img = cv2.imread(img_path)
        if img is None:
            print(f"Could not read {img_name}, skipping...")
            continue
            
        # Resize for display if the certificate is too large for the screen
        display_img = img.copy()
        scale = 1.0
        max_height = 800
        if display_img.shape[0] > max_height:
            scale = max_height / display_img.shape[0]
            display_img = cv2.resize(display_img, (0,0), fx=scale, fy=scale)

        while True:
            print(f"\nShowing {img_name}... (Select ROI and press ENTER)")
            # Opens interactive window
            roi = cv2.selectROI("Crop Tool (Drag box, then press ENTER)", display_img, showCrosshair=True, fromCenter=False)
            
            # If width and height are 0, user didn't make a selection
            if roi[2] == 0 or roi[3] == 0:
                print("No selection made. Press 'n' to go to next image, 'r' to retry, or 'q' to quit.")
                key = cv2.waitKey(0) & 0xFF
                if key == ord('n'):
                    break
                elif key == ord('q'):
                    cv2.destroyAllWindows()
                    print("Exiting tool.")
                    return
                continue

            # Calculate actual coordinates on the original unscaled image
            x_start = int(roi[0] / scale)
            y_start = int(roi[1] / scale)
            x_end = int((roi[0] + roi[2]) / scale)
            y_end = int((roi[1] + roi[3]) / scale)

            cropped = img[y_start:y_end, x_start:x_end]
            
            # Show preview
            cv2.imshow("Cropped Preview", cropped)
            print("Previewing crop... Press 'l' for Logo, 's' for Seal, 'f' for Font, or 'c' to discard.")
            key = cv2.waitKey(0) & 0xFF
            
            cv2.destroyWindow("Cropped Preview")

            if key == ord('l'):
                save_path = os.path.join(logos_dir, f"logo_{img_name}")
                cv2.imwrite(save_path, cropped)
                print(f"✅ Saved LOGO to {save_path}")
            elif key == ord('s'):
                save_path = os.path.join(seals_dir, f"seal_{img_name}")
                cv2.imwrite(save_path, cropped)
                print(f"✅ Saved SEAL to {save_path}")
            elif key == ord('f'):
                save_path = os.path.join(fonts_dir, f"font_{img_name}")
                cv2.imwrite(save_path, cropped)
                print(f"✅ Saved FONT sample to {save_path}")
            elif key == ord('q'):
                cv2.destroyAllWindows()
                print("Exiting tool.")
                return
            else:
                print("Discarded crop.")

            print("Do you want to crop another asset from this same image? (y/n)")
            key = cv2.waitKey(0) & 0xFF
            if key == ord('n') or key == ord('q'):
                break

    cv2.destroyAllWindows()
    print("\nDone processing all images. Assets are ready to be used by the pipeline!")

if __name__ == "__main__":
    main()
