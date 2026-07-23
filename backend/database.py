from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Menentukan lokasi file database SQLite
SQLALCHEMY_DATABASE_URL = "sqlite:///../database.db"

# engine khusus SQLite membutuhkan check_same_thread=False
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# Fungsi untuk mendapatkan session database (dependency injection di FastAPI)
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()