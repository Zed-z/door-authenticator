from app import app
from database import db, UserPresence


# Server initialization
if __name__ == '__main__':
    print("Setting up...")

    with app.app_context():
        db.create_all()
        db.session.commit()

        # Clear user presence
        UserPresence.query.delete()
        db.session.commit()

    app.run(host='0.0.0.0')
