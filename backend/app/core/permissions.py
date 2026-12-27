"""Role and permission catalogue. The initial migration seeds the database from a
frozen copy of this; change grants later with a new migration."""

ADMIN = "administrator"
OPERATOR = "security_operator"
SUPERVISOR = "supervisor"
AUDITOR = "auditor"

ROLES = (ADMIN, OPERATOR, SUPERVISOR, AUDITOR)
