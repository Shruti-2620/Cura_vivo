from app.database.database import SessionLocal, Base, engine
from app.database.models import User
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def seed_admin():
    print("Checking for default admin user...")
    
    # Ensure tables exist
    Base.metadata.create_all(bind=engine)
    
    with SessionLocal() as db:
        admin_email = "admin@example.com"
        existing_admin = db.query(User).filter(User.email == admin_email).first()
        
        if existing_admin:
            print(f"Admin user '{admin_email}' already exists.")
            return

        hashed_password = pwd_context.hash("admin123")
        
        new_admin = User(
            username="System Admin",
            email=admin_email,
            password=hashed_password,
            is_active=True,
            is_verified=True,
            is_admin=True
        )
        
        db.add(new_admin)
        db.commit()
        print(f"Successfully created default admin user:")
        print(f"Email: {admin_email}")
        print(f"Password: admin123")

if __name__ == "__main__":
    seed_admin()
