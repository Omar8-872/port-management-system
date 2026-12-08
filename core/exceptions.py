from __future__ import annotations


class PortManagementError(Exception):
    pass


class ValidationError(PortManagementError):
    pass


class DuplicateEntityError(PortManagementError):
    pass


class EntityNotFoundError(PortManagementError):
    pass


class CapacityError(PortManagementError):
    pass


class InvalidStateTransitionError(PortManagementError):
    pass


class InvalidAssignmentError(PortManagementError):
    pass
