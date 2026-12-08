import time
from datetime import datetime

from flask import request, make_response

from . import bp
from database import AccessCodes, db, Users, UserPresence, Config, check_access_hours, Logs
from device_auth import require_terminal_signature
from errors import errors


@bp.route("/code", methods=["POST"])
@require_terminal_signature
def handle_code():
    payload = request.get_json(silent=True)
    code = payload.get("code")
    type = payload.get("type", "entry")

    try:
        # Remove expired codes
        AccessCodes.query.filter(AccessCodes.expires < time.time()).delete()
        db.session.commit()

        # Find code
        code_q = AccessCodes.query.filter(AccessCodes.code == code)
        code = code_q.first()

        # Error if code doesn't exist
        if code is None:
            return errors["invalid_code"]

        # Find data based on code
        user = Users.query.filter(Users.id == code.user_id).first()
        bind_user = code.bind_user
        now = datetime.now()

        # Delete used code
        code_q.delete()
        db.session.commit()

        # Error if user doesn't exist
        if user is None:
            return errors["user_doesnt_exist"]

        # Entry
        if type == 'entry':

            # Clear user presence (in case of unlocking but not entry)
            UserPresence.query.filter(UserPresence.user_id == user.id).delete()
            db.session.commit()

            # Don't allow for entry if limit reached, but allow admins to enter
            if UserPresence.query.filter(UserPresence.user_id != user.id).count() >= Config.query.first().user_limit:
                if user.type == 'N':
                    return errors["user_limit_reached"]

            # Log the event of entry when not allowed, but allow admins to enter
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

            # Add user presence
            db.session.add(UserPresence(user_id=user.id, time_stamp=time.time()))
            db.session.commit()

        # Exit
        elif type == 'exit':

            # Do not allow for exit if user isn't in the room (suspicious) but allow admin to exit
            if UserPresence.query.filter(UserPresence.user_id == user.id).count() == 0:
                if user.type == 'N':
                    return errors["user_not_in_room"]

            # Check if user entered not in access hours
            if Config.query.first().enforce_access_hours:
                if not check_access_hours(user, now):
                    log = Logs(user_id=user.id, time_stamp=time.time(), message=" wyszedł poza godzinami!")
                    db.session.add(log)
                    db.session.commit()

            # Delete user presence
            UserPresence.query.filter(UserPresence.user_id == user.id).delete()
            db.session.commit()

        # Create response
        resp = make_response(user.display_name, 200)

        # Start the assigning procedure
        # Send information through cookie
        if bind_user == "Y":
            resp.set_cookie("bind_user", str(user.id), max_age=30)

        # Log event
        log = Logs(user_id=user.id, time_stamp=time.time(), message=" użył kodu " + str(code))
        db.session.add(log)
        db.session.commit()

        return resp

    except Exception as e:
        repr(e)
        return errors["unknown_error"]
