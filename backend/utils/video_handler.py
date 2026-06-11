import cv2
import os
from typing import List, Tuple
from backend.utils.logger import logger

def extract_video_keyframes(video_path: str, output_dir: str, interval_sec: float = 1.0) -> List[Tuple[str, float]]:
    """
    Extracts keyframes from the video at regular time intervals.
    Returns a list of tuples containing (frame_file_path, timestamp_seconds).
    """
    logger.info(f"Extracting keyframes from {video_path} to {output_dir} with interval {interval_sec}s")
    
    os.makedirs(output_dir, exist_ok=True)
    
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        logger.error(f"Failed to open video file {video_path}")
        raise ValueError("Could not open video file.")
        
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    
    if fps <= 0:
        logger.warning("Could not determine FPS, defaulting to 30.0")
        fps = 30.0
        
    duration = total_frames / fps
    logger.info(f"Video FPS: {fps}, Total Frames: {total_frames}, Duration: {duration:.2f}s")
    
    extracted = []
    
    # Calculate frame numbers to extract
    # Limit max extracted frames to 60 to prevent excessive Gemini Vision usage / payload limits
    max_frames = 60
    
    current_time = 0.0
    while current_time <= duration:
        if len(extracted) >= max_frames:
            logger.warning(f"Reached maximum keyframe extraction limit of {max_frames} frames. Stopping.")
            break
            
        frame_num = int(current_time * fps)
        if frame_num >= total_frames:
            break
            
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
        ret, frame = cap.read()
        if not ret:
            logger.warning(f"Could not read frame at {current_time}s (frame index {frame_num})")
            # Try read a fallback if we fail
            break
            
        # Save frame as JPG
        # Sanitize timestamp for filename
        frame_filename = f"frame_{current_time:.2f}s.jpg"
        frame_path = os.path.join(output_dir, frame_filename)
        cv2.imwrite(frame_path, frame)
        
        extracted.append((frame_path, current_time))
        current_time += interval_sec
        
    cap.release()
    logger.info(f"Successfully extracted {len(extracted)} keyframes.")
    return extracted
