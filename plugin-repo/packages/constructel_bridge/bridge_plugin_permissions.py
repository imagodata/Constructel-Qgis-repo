"""Droit d’accès Farois lu sur l’identité PostgreSQL vérifiée, jamais le poste."""


class PluginAccessDenied(Exception):
    pass


def require_plugin_access(connection):
    """Ancien serveur : accès historique. Avec 667 : décision serveur obligatoire.

    Une erreur de lecture est propagée ; elle ne permet jamais de connexion.
    Les logins communs sans identité Farois vérifiée sont refusés sous 667.
    """
    cur = connection.cursor()
    try:
        cur.execute("SELECT to_regprocedure('audit.current_plugin_permissions()') IS NOT NULL")
        row = cur.fetchone()
        if not row or row[0] is not True:
            return None
        cur.execute("SELECT audit.current_plugin_permissions()")
        row = cur.fetchone()
    finally:
        cur.close()
    permissions = row[0] if row else None
    if not isinstance(permissions, dict) or permissions.get("farois_access") is not True:
        raise PluginAccessDenied(
            "Accès au plugin Farois refusé par l’administrateur. "
            "Utilisez un compte nominatif actif autorisé dans Farois > Administration > Plugins QGIS."
        )
    return permissions
