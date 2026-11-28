from rest_framework import permissions


ADMIN_GROUP_NAME = "admin"


def is_platform_admin(user):
    """
    A platform admin is a superuser or a member of the "admin" group.

    Plain is_staff is NOT enough: team members need is_staff to log into the
    Django admin, but must not get full API power over every order.
    """
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name=ADMIN_GROUP_NAME).exists()


def is_file_locked(order_file, user):
    """The final deliverable stays locked until the order is fully paid (admins exempt)."""
    return (
        order_file.file_type == "final"
        and order_file.order.payment_status != "paid"
        and not is_platform_admin(user)
    )


class IsPlatformAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return is_platform_admin(request.user)


class IsOwnerOrAdmin(permissions.BasePermission):
    """
    Object-level permission:
    - Platform admin can access any order
    - Regular user can only access their own orders
    """

    def has_object_permission(self, request, view, obj):
        if is_platform_admin(request.user):
            return True
        return obj.user == request.user
