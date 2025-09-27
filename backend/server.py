from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime
import shutil
import asyncio
from photo_to_3d import PhotoTo3DConverter, validate_image_file, get_supported_formats


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Initialize 3D converter
converter = PhotoTo3DConverter()

# Create directories for uploads and outputs
UPLOAD_DIR = Path("uploads")
OUTPUT_DIR = Path("outputs")
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")


# Define Models
class StatusCheck(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class StatusCheckCreate(BaseModel):
    client_name: str

class ModelGenerationRequest(BaseModel):
    model_name: Optional[str] = None
    scale_factor: Optional[float] = 10.0

class ModelGenerationStatus(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    filename: str
    model_name: str
    status: str  # pending, processing, completed, failed
    progress: int = 0  # 0-100
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    output_files: List[dict] = Field(default_factory=list)

class ModelGenerationResponse(BaseModel):
    id: str
    status: str
    message: str

# Add your routes to the router instead of directly to app
@api_router.get("/")
async def root():
    return {"message": "Hello World"}

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.dict()
    status_obj = StatusCheck(**status_dict)
    _ = await db.status_checks.insert_one(status_obj.dict())
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find().to_list(1000)
    return [StatusCheck(**status_check) for status_check in status_checks]

# 3D Model Generation Endpoints

@api_router.post("/upload-photo", response_model=ModelGenerationResponse)
async def upload_photo(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    model_name: Optional[str] = None
):
    """Upload a photo and start 3D model generation."""
    try:
        # Validate file type
        if not file.content_type.startswith('image/'):
            raise HTTPException(status_code=400, detail="File must be an image")
        
        # Generate unique ID for this job
        job_id = str(uuid.uuid4())
        
        # Save uploaded file
        file_extension = file.filename.split('.')[-1].lower()
        upload_filename = f"{job_id}.{file_extension}"
        upload_path = UPLOAD_DIR / upload_filename
        
        with open(upload_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Validate the uploaded image
        if not validate_image_file(str(upload_path)):
            os.remove(upload_path)
            raise HTTPException(status_code=400, detail="Invalid image file")
        
        # Create initial database record
        model_name = model_name or f"house_model_{job_id[:8]}"
        generation_record = ModelGenerationStatus(
            id=job_id,
            filename=file.filename,
            model_name=model_name,
            status="pending"
        )
        
        await db.model_generations.insert_one(generation_record.dict())
        
        # Start background processing
        background_tasks.add_task(
            process_3d_model,
            job_id,
            str(upload_path),
            model_name
        )
        
        return ModelGenerationResponse(
            id=job_id,
            status="pending",
            message="Photo uploaded successfully. 3D model generation started."
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail="Upload failed")

@api_router.get("/generation-status/{job_id}")
async def get_generation_status(job_id: str):
    """Get the status of a 3D model generation job."""
    try:
        record = await db.model_generations.find_one({"id": job_id})
        if not record:
            raise HTTPException(status_code=404, detail="Job not found")
        
        return record
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        raise HTTPException(status_code=500, detail="Status check failed")

@api_router.get("/download/{job_id}/{filename}")
async def download_file(job_id: str, filename: str):
    """Download a generated 3D model file."""
    try:
        # Verify job exists
        record = await db.model_generations.find_one({"id": job_id})
        if not record:
            raise HTTPException(status_code=404, detail="Job not found")
        
        # Check if file exists in the job's output files
        file_found = False
        for output_file in record.get("output_files", []):
            if filename in output_file.get("path", ""):
                file_found = True
                break
        
        if not file_found:
            raise HTTPException(status_code=404, detail="File not found")
        
        # Construct file path
        file_path = OUTPUT_DIR / job_id / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File not found on disk")
        
        # Determine media type based on file extension
        extension = filename.split('.')[-1].lower()
        media_type_map = {
            'obj': 'application/octet-stream',
            'ply': 'application/octet-stream',
            'stl': 'application/octet-stream',
            'blend': 'application/octet-stream'
        }
        
        media_type = media_type_map.get(extension, 'application/octet-stream')
        
        return FileResponse(
            path=file_path,
            media_type=media_type,
            filename=filename
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Download failed: {e}")
        raise HTTPException(status_code=500, detail="Download failed")

@api_router.get("/supported-formats")
async def get_supported_export_formats():
    """Get list of supported export formats."""
    return {"formats": get_supported_formats()}

@api_router.get("/generations")
async def list_generations():
    """List all 3D model generation jobs."""
    try:
        generations = await db.model_generations.find().sort("created_at", -1).to_list(100)
        return generations
    except Exception as e:
        logger.error(f"Listing generations failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to list generations")

async def process_3d_model(job_id: str, image_path: str, model_name: str):
    """Background task to process 3D model generation."""
    try:
        # Update status to processing
        await db.model_generations.update_one(
            {"id": job_id},
            {"$set": {"status": "processing", "progress": 10}}
        )
        
        # Create output directory for this job
        job_output_dir = OUTPUT_DIR / job_id
        job_output_dir.mkdir(exist_ok=True)
        
        # Update progress
        await db.model_generations.update_one(
            {"id": job_id},
            {"$set": {"progress": 30}}
        )
        
        # Convert photo to 3D
        result = converter.convert_photo_to_3d(
            image_path=image_path,
            output_dir=str(job_output_dir),
            model_name=model_name
        )
        
        # Update progress
        await db.model_generations.update_one(
            {"id": job_id},
            {"$set": {"progress": 80}}
        )
        
        if result["status"] == "success":
            # Update database with results
            await db.model_generations.update_one(
                {"id": job_id},
                {
                    "$set": {
                        "status": "completed",
                        "progress": 100,
                        "completed_at": datetime.utcnow(),
                        "output_files": result["files"]
                    }
                }
            )
            logger.info(f"Job {job_id} completed successfully")
        else:
            # Update database with error
            await db.model_generations.update_one(
                {"id": job_id},
                {
                    "$set": {
                        "status": "failed",
                        "progress": 0,
                        "error_message": result["message"]
                    }
                }
            )
            logger.error(f"Job {job_id} failed: {result['message']}")
            
    except Exception as e:
        logger.error(f"Background processing failed for job {job_id}: {e}")
        # Update database with error
        await db.model_generations.update_one(
            {"id": job_id},
            {
                "$set": {
                    "status": "failed",
                    "progress": 0,
                    "error_message": str(e)
                }
            }
        )
    finally:
        # Clean up uploaded file
        try:
            if os.path.exists(image_path):
                os.remove(image_path)
        except:
            pass

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
