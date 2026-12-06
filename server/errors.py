from flask_babel import gettext


errors = {
    "post_only":                (gettext(u'Ten adres przyjmuje tylko POST!'),     400),
    "admin_only":               (gettext(u'Dostęp tylko dla administratorów!'),   499),
    "unknown_error":            (gettext(u'Nieznany błąd!'),                      400),
    "invalid_card":             (gettext(u'Niepoprawna karta!'),                  420),
    "invalid_code":             (gettext(u'Niepoprawny kod!'),                    424),
    "user_limit_reached":       (gettext(u'Limit użytkowników osiągnięty!'),      421),
    "user_not_in_room":         (gettext(u'Użytkownik nie jest w środku!'),       422),
    "card_already_in_use":      (gettext(u'Karta w użyciu przez kogoś innego!'),  431),
    "noone_to_bind":            (gettext(u'Nie podano użytkownika!'),             432),
    "user_doesnt_exist":        (gettext(u'Nie ma takiego użytkownika!'),         433),
    "outside_access_hours":     (gettext(u'Poza dopuszczalnymi godzinami!'),      423)
}
