import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "AI Interview MVP"
    # Adjust this to match your real local path to storage
    STORAGE_DIR: str = os.path.join(os.getcwd(), "backend", "storage")
    
    class Config:
        env_file = ".env"

settings = Settings()
