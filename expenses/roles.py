ROLE_ADMIN = 'admin'
ROLE_CONSULTANT = 'consultant'
ROLE_TICKET_OFFICER = 'ticket_officer'

GROUP_CONSULTANT = 'Consultant'
GROUP_TICKET_OFFICER = 'Chargé de billet'


def get_role(user):
    if user.is_superuser:
        return ROLE_ADMIN
    if user.groups.filter(name=GROUP_CONSULTANT).exists():
        return ROLE_CONSULTANT
    if user.groups.filter(name=GROUP_TICKET_OFFICER).exists():
        return ROLE_TICKET_OFFICER
    return None
