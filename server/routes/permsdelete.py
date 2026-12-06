import time

from flask import request, flash, redirect, url_for
from flask_babel import gettext

from . import bp
from database import Users, AccessHours, db, Logs
from errors import errors


@bp.route('/permsdelete/<int:id>', methods=['POST', 'GET'])
def permsdelete(id):

    # Admin access only
    try:
        print(request.cookies.get('login'))
        u = Users.query.filter(Users.name == request.cookies.get('login')).filter(Users.type == "A").first()
        assert(u is not None)
    except Exception as e:
        print(repr(e))
        return errors["admin_only"]

    try:
        # Remove user's permissions
        AccessHours.query.filter(AccessHours.id == id).delete()
        db.session.commit()

        # Log event
        log = Logs(user_id=u.id, time_stamp=time.time(), message=" usunął uprawnienia " + str(id))
        db.session.add(log)
        db.session.commit()

        flash(gettext(u'Odebrano uprawnienia.'), "info")
        return redirect(url_for("routes.admin"))

    except Exception as e:
        print(repr(e))
        flash(gettext(u'Nie udało się odebrać uprawnień!'), "error")
        return redirect(url_for("routes.admin"))
