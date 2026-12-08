import time

from flask import request, make_response

from . import bp
from database import Users, db, Logs
from device_auth import require_terminal_signature
from errors import errors


@bp.route("/card_bind", methods=["POST"])
@require_terminal_signature
def handle_card_bind():
    payload = request.get_json(silent=True)
    card_id = payload.get("card_id")

    try:
        # user's cookie id for assigning
        bind_user = request.cookies.get('bind_user')

        # Error if user not given
        if bind_user is None:
            return errors["noone_to_bind"]

        # Error if card is in use
        if Users.query.filter(Users.card_id == card_id).first() is not None:
            return errors["card_already_in_use"]

        # Find user to assign
        bind_user_id = int(bind_user)
        print("Binding user", bind_user_id, "to card", card_id)

        user_q = Users.query.filter(Users.id == bind_user_id)
        user = user_q.first()
        if user is None:
            return errors["user_doesnt_exist"]

        # Assing card
        user_q.update({ "card_id": card_id })
        db.session.commit()

        # Create response
        resp = make_response(user.display_name, 200)
        log = Logs(user_id=user.id, time_stamp=time.time(), message=" przypisał kartę " + str(card_id))
        db.session.add(log)
        db.session.commit()

        resp.set_cookie("bind_user", "", expires=0)

        return resp

    except Exception as e:
        repr(e)
        return errors["unknown_error"]
