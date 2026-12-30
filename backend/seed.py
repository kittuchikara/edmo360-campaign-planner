from backend.database import Base, engine, SessionLocal
from backend.models import User
from backend.security import hash_password


def seed_users():

    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:

        users = [
            {
                "email": "marketing@example.edu",
                "password": "Marketing@123",
                "role": "marketing"
            },
            {
                "email": "admissions@example.edu",
                "password": "Admissions@123",
                "role": "admissions"
            }
        ]

        for user_data in users:

            existing_user = db.query(User).filter(
                User.email == user_data["email"]
            ).first()

            if existing_user is None:

                user = User(
                    email=user_data["email"],
                    password_hash=hash_password(
                        user_data["password"]
                    ),
                    role=user_data["role"]
                )

                db.add(user)

        db.commit()

        print("Demo users seeded successfully!")

    except Exception:

        db.rollback()
        raise

    finally:

        db.close()


if __name__ == "__main__":

    seed_users()