from flask import request, get_flashed_messages, render_template
from sqlalchemy import desc

from . import bp
from database import Users, Config, generate_access_code, UserPresence, AccessHours, Logs
from errors import errors


@bp.route('/admin', methods=['GET','POST'])
def admin():
    try:
        # Find user record
        u = Users.query.filter(Users.name == request.cookies.get('login')).filter(Users.type == "A").first()
        assert(u is not None)

        # Find Config
        conf = Config.query.first()

        # Generate one time use codes
        code = generate_access_code(u, u.card_id is None) if conf.generate_codes else None
        bind_code = generate_access_code(u, True) if u.card_id is None else None

    except Exception as e:
        print(repr(e))
        return errors["admin_only"]

    # Find data for admin
    us = Users.query.order_by(Users.name).all()
    presences = UserPresence.query.all()
    alerts = get_flashed_messages(with_categories=True)

    return render_template(
        'admin.html',
        alerts=alerts,
        users=us,
        presences=presences,
        config=conf,
        code=code,
        bind_code=bind_code,
        admin=u,
        logs=Logs.query.order_by(desc(Logs.time_stamp)).all(),
        access_hours=AccessHours.query.all()
    )
