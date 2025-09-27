import cv2
import numpy as np
import open3d as o3d
import trimesh
from PIL import Image
import torch
from transformers import pipeline
import io
import os
from typing import Tuple, Optional
import uuid
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

class PhotoTo3DConverter:
    """
    Converts a photo of a house into a 3D model using depth estimation and mesh generation.
    """
    
    def __init__(self):
        """Initialize the converter with pre-trained models."""
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"Using device: {self.device}")
        
        # Initialize depth estimation pipeline
        try:
            self.depth_estimator = pipeline(
                "depth-estimation",
                model="depth-anything/Depth-Anything-V2-Small-hf",
                device=0 if torch.cuda.is_available() else -1
            )
            logger.info("Depth estimation model loaded successfully")
        except Exception as e:
            logger.warning(f"Could not load depth estimation model: {e}")
            self.depth_estimator = None
    
    def load_image(self, image_path: str) -> np.ndarray:
        """Load and preprocess the input image."""
        try:
            image = cv2.imread(image_path)
            if image is None:
                raise ValueError(f"Could not load image from {image_path}")
            
            # Convert BGR to RGB
            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            return image
        except Exception as e:
            logger.error(f"Error loading image: {e}")
            raise
    
    def estimate_depth(self, image: np.ndarray) -> np.ndarray:
        """Estimate depth map from the input image."""
        try:
            if self.depth_estimator is None:
                # Fallback to simple depth estimation
                logger.info("Using fallback depth estimation")
                return self._simple_depth_estimation(image)
            
            # Convert numpy array to PIL Image
            pil_image = Image.fromarray(image)
            
            # Run depth estimation
            result = self.depth_estimator(pil_image)
            depth_map = np.array(result["depth"])
            
            # Normalize depth map
            depth_map = (depth_map - depth_map.min()) / (depth_map.max() - depth_map.min())
            
            return depth_map
            
        except Exception as e:
            logger.warning(f"Depth estimation failed: {e}, using fallback")
            return self._simple_depth_estimation(image)
    
    def _simple_depth_estimation(self, image: np.ndarray) -> np.ndarray:
        """Simple depth estimation based on intensity and gradients."""
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        
        # Apply Gaussian blur
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Calculate gradients
        grad_x = cv2.Sobel(blurred, cv2.CV_64F, 1, 0, ksize=3)
        grad_y = cv2.Sobel(blurred, cv2.CV_64F, 0, 1, ksize=3)
        
        # Combine gradients
        gradient_magnitude = np.sqrt(grad_x**2 + grad_y**2)
        
        # Normalize
        gradient_magnitude = (gradient_magnitude - gradient_magnitude.min()) / (gradient_magnitude.max() - gradient_magnitude.min())
        
        # Invert so that high gradients (edges) are closer
        depth_map = 1.0 - gradient_magnitude
        
        # Apply some smoothing
        depth_map = cv2.GaussianBlur(depth_map, (3, 3), 0)
        
        return depth_map
    
    def create_point_cloud(self, image: np.ndarray, depth_map: np.ndarray, scale_factor: float = 1.0) -> o3d.geometry.PointCloud:
        """Create a point cloud from image and depth map."""
        height, width = depth_map.shape
        
        # Create coordinate grids
        x, y = np.meshgrid(np.arange(width), np.arange(height))
        
        # Flatten arrays
        x_flat = x.flatten()
        y_flat = y.flatten()
        z_flat = depth_map.flatten() * scale_factor
        
        # Stack coordinates
        points = np.stack([x_flat, y_flat, z_flat], axis=1)
        
        # Get colors from image
        colors = image.reshape(-1, 3) / 255.0
        
        # Create point cloud
        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(points)
        pcd.colors = o3d.utility.Vector3dVector(colors)
        
        return pcd
    
    def enhance_house_structure(self, pcd: o3d.geometry.PointCloud) -> o3d.geometry.PointCloud:
        """Enhance the point cloud to better represent house structure."""
        # Remove outliers
        pcd, _ = pcd.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
        
        # Estimate normals
        pcd.estimate_normals()
        
        # Orient normals
        pcd.orient_normals_consistent_tangent_plane(100)
        
        return pcd
    
    def create_mesh(self, pcd: o3d.geometry.PointCloud) -> o3d.geometry.TriangleMesh:
        """Create a mesh from the point cloud."""
        try:
            # Poisson surface reconstruction
            mesh, _ = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(
                pcd, depth=9
            )
            
            # Remove low density vertices
            vertices_to_remove = np.array([])
            mesh.remove_vertices_by_index(vertices_to_remove)
            
            # Smooth the mesh
            mesh = mesh.filter_smooth_simple(number_of_iterations=1)
            
            return mesh
            
        except Exception as e:
            logger.warning(f"Poisson reconstruction failed: {e}, trying Ball Pivoting")
            
            # Fallback to Ball Pivoting Algorithm
            radii = [0.005, 0.01, 0.02, 0.04]
            mesh = o3d.geometry.TriangleMesh.create_from_point_cloud_ball_pivoting(
                pcd, o3d.utility.DoubleVector(radii)
            )
            
            return mesh
    
    def add_house_features(self, mesh: o3d.geometry.TriangleMesh, image: np.ndarray) -> o3d.geometry.TriangleMesh:
        """Add basic house features to the mesh."""
        # This is a simplified approach - in a real implementation,
        # you'd use computer vision to detect doors, windows, etc.
        
        # Apply vertex colors from the original image
        if len(mesh.vertices) > 0:
            # Simple color mapping based on the original image
            vertices = np.asarray(mesh.vertices)
            height, width = image.shape[:2]
            
            colors = []
            for vertex in vertices:
                # Map 3D vertex back to 2D image coordinates
                x = int(np.clip(vertex[0], 0, width - 1))
                y = int(np.clip(vertex[1], 0, height - 1))
                
                if 0 <= x < width and 0 <= y < height:
                    color = image[y, x] / 255.0
                else:
                    color = [0.5, 0.5, 0.5]  # Default gray
                
                colors.append(color)
            
            mesh.vertex_colors = o3d.utility.Vector3dVector(colors)
        
        return mesh
    
    def export_mesh(self, mesh: o3d.geometry.TriangleMesh, output_path: str, format: str = "obj") -> bool:
        """Export the mesh to various formats."""
        try:
            if format.lower() == "obj":
                success = o3d.io.write_triangle_mesh(output_path, mesh)
            elif format.lower() == "ply":
                success = o3d.io.write_triangle_mesh(output_path, mesh)
            elif format.lower() == "stl":
                success = o3d.io.write_triangle_mesh(output_path, mesh)
            else:
                # For other formats, use trimesh
                trimesh_mesh = trimesh.Trimesh(
                    vertices=np.asarray(mesh.vertices),
                    faces=np.asarray(mesh.triangles)
                )
                trimesh_mesh.export(output_path)
                success = True
            
            return success
            
        except Exception as e:
            logger.error(f"Error exporting mesh: {e}")
            return False
    
    def convert_photo_to_3d(self, image_path: str, output_dir: str, model_name: str = None) -> dict:
        """
        Complete pipeline to convert a photo to a 3D model.
        
        Args:
            image_path: Path to the input image
            output_dir: Directory to save output files
            model_name: Name for the output model (optional)
            
        Returns:
            Dictionary with results and file paths
        """
        try:
            if model_name is None:
                model_name = f"house_model_{uuid.uuid4().hex[:8]}"
            
            # Ensure output directory exists
            os.makedirs(output_dir, exist_ok=True)
            
            logger.info(f"Starting conversion for {image_path}")
            
            # Step 1: Load image
            image = self.load_image(image_path)
            logger.info("Image loaded successfully")
            
            # Step 2: Estimate depth
            depth_map = self.estimate_depth(image)
            logger.info("Depth estimation completed")
            
            # Step 3: Create point cloud
            pcd = self.create_point_cloud(image, depth_map, scale_factor=10.0)
            logger.info(f"Point cloud created with {len(pcd.points)} points")
            
            # Step 4: Enhance structure
            pcd_enhanced = self.enhance_house_structure(pcd)
            logger.info("Point cloud enhanced")
            
            # Step 5: Create mesh
            mesh = self.create_mesh(pcd_enhanced)
            logger.info(f"Mesh created with {len(mesh.vertices)} vertices")
            
            # Step 6: Add house features
            mesh_final = self.add_house_features(mesh, image)
            logger.info("House features added")
            
            # Step 7: Export in multiple formats
            results = {"model_name": model_name, "files": []}
            
            formats = ["obj", "ply", "stl"]
            for fmt in formats:
                output_path = os.path.join(output_dir, f"{model_name}.{fmt}")
                success = self.export_mesh(mesh_final, output_path, fmt)
                
                if success:
                    results["files"].append({
                        "format": fmt,
                        "path": output_path,
                        "size": os.path.getsize(output_path) if os.path.exists(output_path) else 0
                    })
                    logger.info(f"Exported {fmt.upper()} format successfully")
            
            # Save point cloud for reference
            pcd_path = os.path.join(output_dir, f"{model_name}_pointcloud.ply")
            o3d.io.write_point_cloud(pcd_path, pcd_enhanced)
            results["files"].append({
                "format": "pointcloud_ply",
                "path": pcd_path,
                "size": os.path.getsize(pcd_path) if os.path.exists(pcd_path) else 0
            })
            
            results["status"] = "success"
            results["message"] = "3D model generated successfully"
            
            return results
            
        except Exception as e:
            logger.error(f"Conversion failed: {e}")
            return {
                "status": "error",
                "message": str(e),
                "files": []
            }

# Utility functions for the API
def validate_image_file(file_path: str) -> bool:
    """Validate if the file is a supported image format."""
    try:
        with Image.open(file_path) as img:
            return img.format.lower() in ['jpeg', 'jpg', 'png', 'bmp', 'tiff']
    except:
        return False

def get_supported_formats():
    """Get list of supported export formats."""
    return ["obj", "ply", "stl", "pointcloud_ply"]