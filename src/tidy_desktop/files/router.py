from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from tidy_desktop.db import get_session
from tidy_desktop.files.errors import FileAlreadyExistsError
from tidy_desktop.files.repository import FilesRepository
from tidy_desktop.files.schemas import File, FileCreate
from tidy_desktop.files.service import FilesService

router = APIRouter(prefix="/files", tags=["files"])


def get_files_service(session: Annotated[Session, Depends(get_session)]) -> FilesService:
    return FilesService(FilesRepository(session))


FilesServiceDep = Annotated[FilesService, Depends(get_files_service)]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"description": "A file with this path already exists"}},
)
def create_file(payload: FileCreate, service: FilesServiceDep) -> File:
    try:
        return service.add(payload)
    except FileAlreadyExistsError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(error)) from error


@router.get("")
def list_files(service: FilesServiceDep) -> list[File]:
    return service.list_all()


@router.get("/{file_id}", responses={status.HTTP_404_NOT_FOUND: {"description": "File not found"}})
def get_file(file_id: int, service: FilesServiceDep) -> File:
    file = service.get(file_id)
    if file is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="File not found")
    return file
