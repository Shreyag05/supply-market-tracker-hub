from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAdminRole(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "ADMIN"
        )


class SignalRolePermission(BasePermission):
    """
    - ADMIN: full access across the organisation.
    - MANAGER: full access to signals in their own team; read-only across org.
    - MEMBER: read signals in their own team; update signals assigned to them.
    """

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if obj.organisation_id != user.organisation_id:
            return False

        if user.role == "ADMIN":
            return True

        if request.method in SAFE_METHODS:
            if user.role == "MANAGER":
                return True
            return obj.team_id == user.team_id

        if user.role == "MANAGER":
            return obj.team_id == user.team_id

        if user.role == "MEMBER":
            return obj.assigned_to_id == user.id

        return False