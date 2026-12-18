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
    - MEMBER: read signals in their own team and add notes; cannot update signal risk_level.
    """

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if obj.organisation_id != user.organisation_id:
            return False

        if user.role == "ADMIN":
            return True

        # Allow team-scoped reads for both MANAGER and MEMBER
        # (and org-wide read for MANAGER, matching your existing behavior).
        if request.method in SAFE_METHODS:
            if user.role == "MANAGER":
                return True
            return obj.team_id == user.team_id

        # Allow MEMBER to post notes on their own team's signals.
        # Note: if your notes endpoint uses a separate permission class,
        # keep team membership checked there as well.
        if user.role == "MEMBER":
            if getattr(view, "action", None) == "add_note" or request.path.rstrip("/").endswith("/notes"):
                return obj.team_id == user.team_id
            return False

        # MANAGER can update signals (including risk_level) in their own team.
        if user.role == "MANAGER":
            return obj.team_id == user.team_id

        return False