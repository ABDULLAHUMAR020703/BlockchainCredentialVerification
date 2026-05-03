"""
Upload endpoint -- handles file uploads to IPFS (Pinata or mock).

Endpoints:
    POST /api/v1/storage/upload       Upload a file (PDF/JSON/image)
    POST /api/v1/storage/upload-json  Upload raw JSON metadata
    GET  /api/v1/storage/{cid}        Retrieve metadata by CID

Sample request (file upload):
    curl -X POST http://localhost:8000/api/v1/storage/upload \
         -F "file=@diploma.pdf"

Sample response:
    {
        "status": "success",
        "message": "File uploaded successfully",
        "data": {
            "cid": "QmX7b3eE4h...",
            "filename": "diploma.pdf",
            "size": 245760,
            "provider": "mock",
            "timestamp": "2025-06-01T12:00:00+00:00",
            "gateway_url": "https://gateway.pinata.cloud/ipfs/QmX7b3eE4h..."
        }
    }

Sample request (JSON upload):
    curl -X POST http://localhost:8000/api/v1/storage/upload-json \
         -H "Content-Type: application/json" \
         -d '{
            "name": "BSc Computer Science",
            "holder": "0xABCDEF1234567890ABCDEF1234567890ABCDEF12",
            "issuer": "University of Technology",
            "issued_date": "2025-06-01"
         }'

Sample response:
    {
        "status": "success",
        "message": "JSON metadata uploaded successfully",
        "data": {
            "cid": "QmY8c4fF5i...",
            "filename": "credential-metadata.json",
            "size": 182,
            "provider": "mock",
            "timestamp": "2025-06-01T12:00:00+00:00",
            "gateway_url": "https://gateway.pinata.cloud/ipfs/QmY8c4fF5i..."
        }
    }

Sample request (retrieve):
    curl http://localhost:8000/api/v1/storage/QmX7b3eE4h...

Sample response:
    {
        "status": "success",
        "data": {
            "cid": "QmX7b3eE4h...",
            "data": { ... },
            "filename": "diploma.pdf",
            "provider": "mock"
        }
    }
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.services.ipfs_storage_service import StorageService, get_storage_service

logger = logging.getLogger(__name__)
router = APIRouter()


# --- Response Schemas -----

class UploadData(BaseModel):
    """Nested data object in upload responses."""
    cid: str = Field(..., description="IPFS content identifier (CID)")
    filename: str = Field(..., description="Original filename")
    size: int = Field(..., description="File size in bytes")
    provider: str = Field(..., description="Storage provider used (pinata | mock)")
    timestamp: str = Field(..., description="Upload timestamp (ISO 8601)")
    gateway_url: str = Field(..., description="Public IPFS gateway URL")


class UploadResponse(BaseModel):
    """Standard response for upload endpoints."""
    status: str = "success"
    message: str
    data: UploadData


class RetrieveResponse(BaseModel):
    """Standard response for retrieval endpoints."""
    status: str = "success"
    data: dict


class JsonUploadRequest(BaseModel):
    """
    Request body for JSON metadata uploads.

    Any valid JSON object is accepted. Common fields for credentials:
    """
    name: Optional[str] = Field(None, description="Human-readable name for the pin")
    metadata: dict = Field(..., description="JSON metadata to store on IPFS")

    class Config:
        json_schema_extra = {
            "example": {
                "name": "BSc Computer Science",
                "metadata": {
                    "holder": "0xABCDEF1234567890ABCDEF1234567890ABCDEF12",
                    "issuer": "University of Technology",
                    "credential_type": "degree",
                    "title": "BSc Computer Science",
                    "issued_date": "2025-06-01",
                    "description": "Four-year undergraduate programme",
                },
            }
        }


# --- Endpoints -------

@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=201,
    summary="Upload a file to IPFS",
    description=(
        "Upload a PDF, JSON, PNG, or JPEG file to IPFS via Pinata. "
        "Falls back to mock storage when IPFS_PROVIDER=mock in .env. "
        "Maximum file size: 25 MB."
    ),
)
async def upload_file(
    file: UploadFile = File(
        ...,
        description="The file to upload (PDF, JSON, PNG, or JPEG)",
    ),
    storage: StorageService = Depends(get_storage_service),
):
    """
    Upload a file to IPFS and return the CID.

    Accepted content types:
        - application/pdf
        - application/json
        - image/png
        - image/jpeg

    The file is pinned to IPFS (or stored in-memory in mock mode)
    and a CID is returned that can be used for on-chain registration.
    """
    # Read file content
    try:
        file_bytes = await file.read()
    except Exception as e:
        logger.error("Failed to read uploaded file: %s", e)
        raise HTTPException(status_code=400, detail=f"Failed to read file: {e}")

    if not file_bytes:
        raise HTTPException(status_code=400, detail="Empty file - no content to upload")

    # Determine content type
    content_type = file.content_type or "application/octet-stream"
    filename = file.filename or "unnamed_file"

    # Upload via storage service
    try:
        result = storage.upload_file(
            file_bytes=file_bytes,
            filename=filename,
            content_type=content_type,
        )
    except ValueError as e:
        # Validation errors (wrong content type, file too large)
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        # Pinata API errors
        logger.error("Storage upload failed: %s", e)
        raise HTTPException(status_code=502, detail=f"Storage service error: {e}")

    return UploadResponse(
        status="success",
        message=f"File '{filename}' uploaded successfully",
        data=UploadData(**result),
    )


@router.post(
    "/upload-json",
    response_model=UploadResponse,
    status_code=201,
    summary="Upload JSON metadata to IPFS",
    description=(
        "Upload a JSON metadata object (credential details) to IPFS. "
        "Useful for storing structured credential data without a file."
    ),
)
async def upload_json(
    payload: JsonUploadRequest,
    storage: StorageService = Depends(get_storage_service),
):
    """
    Upload structured JSON metadata to IPFS.

    The JSON content is pinned to IPFS (or stored in-memory in mock mode)
    and a CID is returned. This is typically used to store credential
    metadata that will be referenced on-chain.
    """
    try:
        result = storage.upload_json(
            data=payload.metadata,
            name=payload.name,
        )
    except RuntimeError as e:
        logger.error("JSON upload failed: %s", e)
        raise HTTPException(status_code=502, detail=f"Storage service error: {e}")

    return UploadResponse(
        status="success",
        message="JSON metadata uploaded successfully",
        data=UploadData(**result),
    )


@router.get(
    "/{cid}",
    response_model=RetrieveResponse,
    summary="Retrieve content by CID",
    description="Fetch stored content from IPFS (or mock store) using the CID.",
)
async def retrieve_content(
    cid: str,
    storage: StorageService = Depends(get_storage_service),
):
    """
    Retrieve content from IPFS by its CID (content identifier).

    In mock mode, returns the stored metadata if the CID was uploaded
    during the current server session. In Pinata mode, fetches from
    the IPFS gateway.
    """
    try:
        data = storage.retrieve(cid)
    except RuntimeError as e:
        logger.error("Retrieval failed for CID %s: %s", cid, e)
        raise HTTPException(status_code=502, detail=f"Storage retrieval error: {e}")

    return RetrieveResponse(
        status="success",
        data=data,
    )
