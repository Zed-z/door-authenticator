import time
from datetime import datetime

from flask import request

from . import bp
from database import Users, UserPresence, db, Config, check_access_hours, Logs
from device_auth import require_terminal_signature
from errors import errors


@bp.route("/card", methods=["POST"])
@require_terminal_signature
def handle_card():
    payload = request.get_json(silent=True)
    card_id = payload.get("card_id")
    type = payload.get("type", "entry")

    try:
        # Check if user with this card exists
        user = Users.query.filter(Users.card_id == card_id).first()
        now = datetime.now()

        if user is None:
            return errors["invalid_card"]

        # Entry
        if type == 'entry':

            # clear user presence in the room (in case of unlocking but not entering)
            UserPresence.query.filter(UserPresence.user_id == user.id).delete()
            db.session.commit()

            # Log entry outside of access hours but allow for admin entry
            if Config.query.first().enforce_access_hours:
                if not check_access_hours(user, now):
                    if user.type == 'N':
                        log = Logs(user_id=user.id, time_stamp=time.time(), message=" próbował wejść poza godzinami!")
                        db.session.add(log)
                        db.session.commit()
                        return errors["outside_access_hours"]
                    else:
                        log = Logs(user_id=user.id, time_stamp=time.time(), message=" wszedł poza godzinami!")
                        db.session.add(log)
                        db.session.commit()

            # Don't allow for entry in case of user presence limit reached but allow for admin entry
            if UserPresence.query.filter(UserPresence.user_id != user.id).count() >= Config.query.first().user_limit:
                if user.type == 'N':
                    return errors["user_limit_reached"]

            # Add user presence to database
            db.session.add(UserPresence(user_id=user.id, time_stamp=time.time()))
            db.session.commit()

        # Exit
        elif type == 'exit':

            # Nie wypuszczaj w przypadku braku obecności w sali (podejrzana sytuacja), ale zawsze wypuść administratorów
            if UserPresence.query.filter(UserPresence.user_id == user.id).count() == 0:
                if user.type == 'N':
                    return errors["user_not_in_room"]

            # Sprawdź czy użytkownik wyszedł poza dopuszczalnymi godzinami i ewentualnie odnotuj
            if Config.query.first().enforce_access_hours:
                if not check_access_hours(user, now):
                    log = Logs(user_id=user.id, time_stamp=time.time(), message=" wyszedł poza godzinami!")
                    db.session.add(log)
                    db.session.commit()

            # Usuń wpis o obecności użytkownika
            UserPresence.query.filter(UserPresence.user_id == user.id).delete()
            db.session.commit()

        # All OK, send display data to terminal
        return user.display_name, 200

    # Unknown error
    except Exception as e:
        print(repr(e))
        return errors["unknown_error"]
