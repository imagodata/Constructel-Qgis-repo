"""Connexion psycopg2 du Bridge : keepalive TCP et detection d'une connexion
perdue (2.3, reconnexion apres veille). Sans Qt ni QGIS.

Apres une veille, un verrouillage ou une longue pause, le socket de la
connexion peut etre mort cote reseau (NAT, pare-feu, serveur) sans que
psycopg2 le sache : ``conn.closed`` reste 0 et la premiere requete leve
OperationalError (puis psycopg2 passe ``closed`` a 2). Le keepalive TCP fait
detecter un pair mort pendant l'inactivite ; ``is_connection_lost`` distingue
une connexion perdue (a rouvrir) d'une erreur SQL ordinaire (droits, verrou,
delai d'instruction), qui ne justifie jamais une reconnexion.
"""
from __future__ import annotations

# Parametres libpq (acceptes par toutes les versions de libpq depuis la 9.0 ;
# sans effet, sans erreur, la ou l'option socket n'existe pas).
TCP_KEEPALIVE_KWARGS = {
    "keepalives": 1,
    "keepalives_idle": 60,
    "keepalives_interval": 10,
    "keepalives_count": 6,
}

# SQLSTATE d'une connexion perdue : classe 08 (connection exception) et
# 57P01-57P03 (admin_shutdown, crash_shutdown, cannot_connect_now).
_LOST_SQLSTATE_PREFIXES = ("08", "57P")


def _class_names(exc: BaseException) -> set:
    return {klass.__name__ for klass in type(exc).__mro__}


def connection_closed(conn) -> bool:
    """``closed`` non nul (1 : fermee, 2 : cassee) ; absent ou illisible : non."""
    try:
        return bool(getattr(conn, "closed", 0))
    except Exception:  # noqa: BLE001 -- objet detruit : on ne conclut rien
        return False


def is_connection_lost(exc: BaseException, conn=None) -> bool:
    """Vrai si *exc* (levee par une requete sur *conn*) signale une connexion
    perdue : *conn* marquee fermee par psycopg2, InterfaceError (« connection
    already closed »), ou OperationalError sans SQLSTATE (erreur de socket
    libpq) ou de SQLSTATE 08xxx / 57P0x. Un delai d'instruction
    (QueryCanceledError) ou un verrou indisponible n'en est pas une. Les
    classes sont reconnues par leur nom (psycopg2 reel ou doublures)."""
    if conn is not None and connection_closed(conn):
        return True
    names = _class_names(exc)
    if "InterfaceError" in names:
        return True
    if "OperationalError" not in names or "QueryCanceledError" in names:
        return False
    code = getattr(exc, "pgcode", None)
    return not code or str(code).startswith(_LOST_SQLSTATE_PREFIXES)
