from datetime import datetime

from flask import redirect, url_for

from . import bp
from database import Config, db, user_register, AccessHours


@bp.route('/createdb')
def create_db():
    # Ensuring one time execution
    if Config.query.count() > 0:
        return redirect(url_for("routes.root"))

    db.create_all()

    # Example users
    user_register(name="admin", password="123", display_name="Adam Miński", type="A", card_id="713165701200")
    user_register(name="user1", password="123", display_name="Jan Kod",     type="N", card_id="84928037837")
    user_register(name="user2", password="123", display_name="Anna Karta",  type="N", card_id="728048272166")

    # Example access hours
    for i in range(1, 5+1):
        db.session.add(AccessHours(user_id=2, week_day=i, start_hour=datetime.strptime("9:00", '%H:%M').time(), end_hour=datetime.strptime("17:00", '%H:%M').time()))

    for i in range(2, 5+1):
        db.session.add(AccessHours(user_id=3, week_day=i, start_hour=datetime.strptime("8:30", '%H:%M').time(), end_hour=datetime.strptime("12:00", '%H:%M').time()))

    # Start configuration
    db.session.add(Config(user_limit=2, enforce_access_hours=1, require_password=1, code_lifetime=120, generate_codes=1))

    db.session.commit()
    return redirect(url_for("routes.root"))
