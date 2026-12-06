import time

from flask import request, flash, redirect, url_for
from flask_babel import gettext

from . import bp
from database import Users, db, Logs
from errors import errors


@bp.route("/userdelete/<int:idtifier>",methods=['POST','GET'])
def userdelete(idtifier):

    # Admin access only
    try:
        print(request.cookies.get('login'))
        u = Users.query.filter(Users.name == request.cookies.get('login')).filter(Users.type == "A").first()
        assert(u is not None)
    except:
        return errors["admin_only"]

    try:
        # Delete user
        Users.query.filter(Users.id == idtifier).delete()
        db.session.commit()

        # Log event
        log = Logs(user_id=u.id, time_stamp=time.time(), message=gettext(u' usunął użytkownika ') + str(idtifier))
        db.session.add(log)
        db.session.commit()

        flash(gettext(u'Usunięto pracownika.'), "info")
        return redirect(url_for("routes.admin"))

    except Exception as e:
        print(e)
        flash(gettext(u'Nie udało się usunąć pracownika!'), "error")
        return redirect(url_for("routes.admin"))
