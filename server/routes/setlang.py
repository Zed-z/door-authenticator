from datetime import datetime

from flask import request, redirect, url_for, session

from . import bp


@bp.route('/setlang')
def setlang():
    session['lang'] = request.args.get('lang', 'en')
    return redirect(url_for('routes.root'))
