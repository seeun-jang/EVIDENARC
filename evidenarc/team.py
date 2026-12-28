"""Trusted-host lifecycle for separate registered-agent HTTP sessions.

Member labels are bookkeeping, not credentials or authorization rules. Each
member receives its own run and HTTP binding. Give only its proposal client
to the agent, never this coordinator or another member's binding.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re
from threading import RLock

from .registered_http import HTTPHandle, HTTPSessions, RegisteredHTTPAgent
from .registered_tools import RegisteredGateway, RegisteredToolError, ToolGrant


@dataclass(frozen=True, slots=True)
class TeamMember:
    member_id: str
    run_id: str
    binding: HTTPHandle = field(repr=False)

    def agent(self, port: int) -> RegisteredHTTPAgent:
        return self.binding.agent(port)


class AgentTeam:
    """Opt-in coordinator owned only by the trusted application host."""

    def __init__(self, gateway: RegisteredGateway, sessions: HTTPSessions, *, max_members: int = 64):
        if (type(gateway) is not RegisteredGateway or type(sessions) is not HTTPSessions
                or type(max_members) is not int or not 1 <= max_members <= 64):
            raise ValueError("INVALID_TEAM")
        self._gateway = gateway
        self._sessions = sessions
        self._max_members = max_members
        self._members: dict[str, TeamMember] = {}
        self._used: set[str] = set()
        self._lock = RLock()

    def enroll(self, member_id: str, grants: tuple[ToolGrant, ...], *, ttl_seconds: int = 300,
               max_actions: int = 10, max_proposals: int = 100,
               prerequisites: tuple[tuple[ToolGrant, ToolGrant], ...] = ()) -> TeamMember:
        if type(member_id) is not str or not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", member_id, re.ASCII):
            raise ValueError("INVALID_MEMBER_ID")
        with self._lock:
            if member_id in self._used:
                raise RegisteredToolError("MEMBER_ID_ALREADY_USED")
            if len(self._used) >= self._max_members:
                raise RegisteredToolError("TEAM_MEMBER_LIMIT")
            run_id, agent = self._gateway.start(member_id, grants, ttl_seconds=ttl_seconds,
                max_actions=max_actions, max_proposals=max_proposals, prerequisites=prerequisites)
            self._used.add(member_id)
            try:
                binding = self._sessions.bind(agent, ttl_seconds=ttl_seconds)
            except BaseException:
                # Never leave a newly created run active if HTTP binding fails.
                self._gateway.revoke(run_id)
                raise
            result = TeamMember(member_id, run_id, binding)
            self._members[member_id] = result
            return result

    def _active(self, member_id: str) -> TeamMember:
        if type(member_id) is not str or member_id not in self._members:
            raise RegisteredToolError("MEMBER_NOT_ACTIVE")
        return self._members[member_id]

    def approve(self, member_id: str, proposal: object) -> None:
        with self._lock:
            self._gateway.approve(self._active(member_id).run_id, proposal)

    def revoke(self, member_id: str) -> None:
        """Unbind before revoking the run. Already admitted callbacks may finish."""
        with self._lock:
            member = self._active(member_id)
            self._members.pop(member_id)
            self._sessions.unbind(member.binding)
            self._gateway.revoke(member.run_id)
