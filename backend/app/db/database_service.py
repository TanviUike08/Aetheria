"""
Unified Database Service for Supabase PostgreSQL with In-Memory Multi-Tenant Fallback.
Enforces strict Row Level Security (RLS) and workspace isolation rules on every operation.
When Supabase is configured, all user-facing operations strictly use user-scoped clients
and NEVER fall back silently to in-memory mock data.
"""

import uuid
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from app.config import settings
from app.db.supabase import get_supabase_client
from app.core import mock_engine

logger = logging.getLogger("meeting_platform.db_service")

class DatabaseService:
    def __init__(self):
        self._init_local_store()

    def _init_local_store(self):
        """Initializes in-memory multi-tenant store mirroring Supabase SQL tables for local offline mode."""
        # 1. Profiles
        self.profiles = {
            mock_engine.DEMO_USER["id"]: {
                "id": mock_engine.DEMO_USER["id"],
                "email": mock_engine.DEMO_USER["email"],
                "full_name": mock_engine.DEMO_USER["full_name"],
                "avatar_url": mock_engine.DEMO_USER["avatar_url"],
                "created_at": datetime.now(timezone.utc).isoformat()
            },
            "11111111-0000-0000-0000-000000000001": {
                "id": "11111111-0000-0000-0000-000000000001",
                "email": "user1@enterprise.local",
                "full_name": "Dev User 1",
                "avatar_url": "https://api.dicebear.com/7.x/avataaars/svg?seed=User1",
                "created_at": datetime.now(timezone.utc).isoformat()
            },
            "22222222-0000-0000-0000-000000000002": {
                "id": "22222222-0000-0000-0000-000000000002",
                "email": "user2@external.local",
                "full_name": "Dev User 2",
                "avatar_url": "https://api.dicebear.com/7.x/avataaars/svg?seed=User2",
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        }

        # 2. Workspaces
        self.workspaces = {}
        for ws in mock_engine.DEMO_WORKSPACES:
            self.workspaces[ws["id"]] = {
                "id": ws["id"],
                "name": ws["name"],
                "slug": ws["slug"],
                "owner_id": ws["owner_id"],
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        # Isolated workspace for User 2
        self.workspaces["99999999-9999-9999-9999-999999999999"] = {
            "id": "99999999-9999-9999-9999-999999999999",
            "name": "External Security Team",
            "slug": "external-security-team",
            "owner_id": "22222222-0000-0000-0000-000000000002",
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        # 3. Workspace Members
        self.workspace_members = [
            {
                "id": str(uuid.uuid4()),
                "workspace_id": "00000000-0000-0000-0000-000000000010",
                "user_id": mock_engine.DEMO_USER["id"],
                "role": "owner",
                "joined_at": datetime.now(timezone.utc).isoformat()
            },
            {
                "id": str(uuid.uuid4()),
                "workspace_id": "00000000-0000-0000-0000-000000000020",
                "user_id": mock_engine.DEMO_USER["id"],
                "role": "member",
                "joined_at": datetime.now(timezone.utc).isoformat()
            },
            {
                "id": str(uuid.uuid4()),
                "workspace_id": "00000000-0000-0000-0000-000000000010",
                "user_id": "11111111-0000-0000-0000-000000000001",
                "role": "member",
                "joined_at": datetime.now(timezone.utc).isoformat()
            },
            {
                "id": str(uuid.uuid4()),
                "workspace_id": "99999999-9999-9999-9999-999999999999",
                "user_id": "22222222-0000-0000-0000-000000000002",
                "role": "owner",
                "joined_at": datetime.now(timezone.utc).isoformat()
            }
        ]

        # 4. Meetings
        self.meetings = {m["id"]: dict(m) for m in mock_engine.DEMO_MEETINGS}
        self.meetings["meeting-user2-isolated"] = {
            "id": "meeting-user2-isolated",
            "workspace_id": "99999999-9999-9999-9999-999999999999",
            "title": "Confidential Security Audit Review",
            "description": "Restricted external penetration testing results.",
            "meeting_date": "2026-11-12T14:00:00Z",
            "duration_seconds": 1200,
            "status": "completed",
            "created_by": "22222222-0000-0000-0000-000000000002"
        }

        # 5. Transcript Segments
        self.transcript_segments = {}
        for meet_id, segs in mock_engine.DEMO_TRANSCRIPTS.items():
            self.transcript_segments[meet_id] = [dict(s) for s in segs]
        self.transcript_segments["meeting-user2-isolated"] = [
            {
                "id": "seg-u2-01",
                "meeting_id": "meeting-user2-isolated",
                "segment_index": 0,
                "start_time": 0.0,
                "end_time": 10.0,
                "speaker_label": "Dev User 2",
                "text": "This is a confidential meeting for external security auditing only."
            }
        ]

        # 6. Meeting Summaries
        self.meeting_summaries = {
            k: dict(v) for k, v in mock_engine.DEMO_SUMMARIES.items()
        }
        self.meeting_summaries["meeting-user2-isolated"] = {
            "meeting_id": "meeting-user2-isolated",
            "executive_summary": "Confidential security audit findings.",
            "action_items": ["Patch external perimeter gateway"],
            "topics": [{"topic": "Perimeter Audit", "start_time": 0.0, "end_time": 10.0, "summary": "Audit review"}],
            "keywords": ["Security", "Confidential", "Perimeter"]
        }

        # 7. Decisions
        self.decisions = {d["id"]: dict(d) for d in mock_engine.DEMO_DECISIONS}
        self.decisions["dec-user2-isolated"] = {
            "id": "dec-user2-isolated",
            "meeting_id": "meeting-user2-isolated",
            "title": "Quarantine Third-Party Network Access",
            "description": "Immediate restriction of untrusted external network bridges.",
            "category": "Security",
            "status": "active",
            "is_confirmed": True,
            "evidence_timestamp": 5.0,
            "quote_text": "We decided to quarantine third-party network access immediately."
        }

        # 8. Tasks
        self.tasks = {t["id"]: dict(t) for t in mock_engine.DEMO_TASKS}
        self.tasks["task-user2-isolated"] = {
            "id": "task-user2-isolated",
            "meeting_id": "meeting-user2-isolated",
            "title": "Patch external perimeter gateway",
            "description": "Execute critical security patching for isolated gateway.",
            "assigned_to_name": "Dev User 2",
            "due_date": "2026-11-20",
            "priority": "high",
            "status": "pending",
            "is_confirmed": True,
            "evidence_timestamp": 6.0,
            "quote_text": "Patch external perimeter gateway."
        }

        # 9. Meeting Links
        self.meeting_links = [dict(l) for l in mock_engine.DEMO_MEETING_LINKS]

        # 10. Active Sessions & Refresh Tokens
        self.active_sessions: Dict[str, str] = {}
        self.refresh_tokens: Dict[str, str] = {}

    def register_session(self, access_token: str, refresh_token: Optional[str], user_id: str):
        self.active_sessions[access_token] = str(user_id)
        if refresh_token:
            self.refresh_tokens[refresh_token] = str(user_id)

    def get_session_user_id(self, access_token: str) -> Optional[str]:
        return self.active_sessions.get(access_token)

    def rotate_refresh_token(self, old_refresh_token: str) -> Optional[tuple[str, str, str]]:
        """
        Validates the refresh token. If valid, revokes it and issues (user_id, new_access_token, new_refresh_token).
        """
        user_id = self.refresh_tokens.pop(old_refresh_token, None)
        if not user_id:
            return None
        new_access = f"auth-token-{uuid.uuid4()}"
        new_refresh = f"refresh-token-{uuid.uuid4()}"
        self.active_sessions[new_access] = user_id
        self.refresh_tokens[new_refresh] = user_id
        return user_id, new_access, new_refresh

    def revoke_session(self, access_token: str):
        token_clean = access_token.split(" ", 1)[1].strip() if access_token.startswith("Bearer ") else access_token.strip()
        user_id = self.active_sessions.pop(token_clean, None)
        if user_id:
            # Purge associated refresh tokens for this user
            to_remove = [k for k, v in self.refresh_tokens.items() if v == user_id]
            for k in to_remove:
                self.refresh_tokens.pop(k, None)

    # --------------------------------------------------------------------------
    # RLS & Workspace Membership Helper
    # --------------------------------------------------------------------------
    def is_workspace_member(
        self,
        workspace_id: str,
        user_id: str,
        required_roles: Optional[List[str]] = None,
        jwt_token: Optional[str] = None
    ) -> bool:
        """
        Validates user membership in the workspace.
        Uses user-scoped Supabase client when Supabase is configured so PostgreSQL RLS is enforced.
        """
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                logger.warning("Supabase membership check blocked: missing or invalid user JWT.")
                return False
            try:
                query = client.table("workspace_members")\
                    .select("role")\
                    .eq("workspace_id", workspace_id)\
                    .eq("user_id", user_id)
                res = query.execute()
                if not res.data:
                    return False
                if required_roles:
                    return res.data[0]["role"] in required_roles
                return True
            except Exception as e:
                logger.error(f"Supabase RLS membership check failed: {e}")
                return False

        # In-Memory local fallback
        for m in self.workspace_members:
            if m["workspace_id"] == str(workspace_id) and m["user_id"] == str(user_id):
                if required_roles is None or m["role"] in required_roles:
                    return True
        return False

    # --------------------------------------------------------------------------
    # User Profile Operations
    # --------------------------------------------------------------------------
    def get_or_create_profile(
        self,
        user_id: str,
        email: str,
        full_name: str,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot access Supabase profile: User JWT token is missing or unauthenticated.")
            try:
                res = client.table("profiles").select("*").eq("id", user_id).execute()
                if res.data:
                    return res.data[0]
                new_profile = {
                    "id": user_id,
                    "email": email,
                    "full_name": full_name,
                    "avatar_url": f"https://api.dicebear.com/7.x/avataaars/svg?seed={full_name.replace(' ', '')}"
                }
                insert_res = client.table("profiles").insert(new_profile).execute()
                return insert_res.data[0]
            except Exception as e:
                logger.error(f"Supabase profile operation error: {e}")
                raise RuntimeError(f"Database error during profile management: {e}")

        # In-Memory local fallback
        if user_id not in self.profiles:
            self.profiles[user_id] = {
                "id": user_id,
                "email": email,
                "full_name": full_name,
                "avatar_url": f"https://api.dicebear.com/7.x/avataaars/svg?seed={full_name.replace(' ', '')}",
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        return self.profiles[user_id]

    # --------------------------------------------------------------------------
    # Workspace Operations
    # --------------------------------------------------------------------------
    def get_user_workspaces(self, user_id: str, jwt_token: Optional[str] = None) -> List[Dict[str, Any]]:
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot fetch workspaces: User JWT token is missing or unauthenticated.")
            try:
                res = client.table("workspace_members")\
                    .select("workspace_id, role, workspaces(id, name, slug, owner_id, created_at)")\
                    .eq("user_id", user_id)\
                    .execute()
                workspaces = []
                for item in res.data or []:
                    ws = item.get("workspaces")
                    if ws:
                        ws["role"] = item["role"]
                        workspaces.append(ws)
                return workspaces
            except Exception as e:
                logger.error(f"Failed to fetch workspaces from Supabase: {e}")
                raise RuntimeError(f"Database error while querying workspaces: {e}")

        # In-Memory local fallback
        user_ws_ids = {m["workspace_id"]: m["role"] for m in self.workspace_members if m["user_id"] == str(user_id)}
        result = []
        for ws_id, role in user_ws_ids.items():
            if ws_id in self.workspaces:
                ws = dict(self.workspaces[ws_id])
                ws["role"] = role
                ws["member_count"] = sum(1 for m in self.workspace_members if m["workspace_id"] == ws_id)
                result.append(ws)
        return result

    def create_workspace(
        self,
        name: str,
        slug: str,
        owner_id: str,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot create workspace: User JWT token is missing or unauthenticated.")
            try:
                rpc_res = client.rpc("create_workspace_with_owner", {
                    "p_name": name,
                    "p_slug": slug
                }).execute()
                if not rpc_res.data:
                    raise RuntimeError("Workspace creation returned no data from RPC.")
                return rpc_res.data
            except Exception as e:
                logger.error(f"Failed to create workspace in Supabase: {e}")
                raise RuntimeError(f"Database error while creating workspace: {e}")

        # In-Memory local fallback
        ws_id = str(uuid.uuid4())
        self.workspaces[ws_id] = {
            "id": ws_id,
            "name": name,
            "slug": slug,
            "owner_id": owner_id,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        self.workspace_members.append({
            "id": str(uuid.uuid4()),
            "workspace_id": ws_id,
            "user_id": owner_id,
            "role": "owner",
            "joined_at": datetime.now(timezone.utc).isoformat()
        })
        return self.workspaces[ws_id]

    def update_workspace_member_role(
        self,
        workspace_id: str,
        target_user_id: str,
        new_role: str,
        user_id: str,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot update member role: User JWT token is missing or unauthenticated.")
            try:
                rpc_res = client.rpc("update_workspace_member_role", {
                    "p_workspace_id": str(workspace_id),
                    "p_target_user_id": str(target_user_id),
                    "p_new_role": new_role
                }).execute()
                if not rpc_res.data:
                    raise RuntimeError("Failed to update workspace member role via RPC.")
                return rpc_res.data
            except Exception as e:
                logger.error(f"Failed to update member role in Supabase: {e}")
                raise RuntimeError(f"Database error while updating member role: {e}")

        # In-Memory local fallback
        caller_role = next((m["role"] for m in self.workspace_members if m["workspace_id"] == str(workspace_id) and m["user_id"] == str(user_id)), None)
        if not caller_role or caller_role not in ('owner', 'admin'):
            raise PermissionError("Access denied: Only workspace owners and admins can update member roles.")

        target = next((m for m in self.workspace_members if m["workspace_id"] == str(workspace_id) and m["user_id"] == str(target_user_id)), None)
        if not target:
            raise KeyError(f"Member {target_user_id} not found in workspace {workspace_id}")

        if target["role"] == "owner":
            raise PermissionError("The workspace owner role cannot be changed or demoted.")

        if caller_role == "admin" and (target["role"] not in ("member", "guest") or new_role not in ("member", "guest")):
            raise PermissionError("Access denied: Workspace admins can only modify roles of members and guests and cannot assign the admin role.")

        if new_role not in ("admin", "member", "guest"):
            raise ValueError(f"Invalid role: {new_role}")

        target["role"] = new_role
        return target

    def add_workspace_member(
        self,
        workspace_id: str,
        new_user_id: str,
        role: str,
        inviter_user_id: str,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Inserts a new workspace member adhering to strict RLS policies:
        1. Only the workspace owner can create or assign another admin.
        2. Owners and admins can invite users with the member or guest role.
        3. Outsiders and ordinary members cannot insert memberships.
        4. Only the legitimate workspace creator can insert the initial owner membership.
        """
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot add member: User JWT token is missing or unauthenticated.")
            try:
                rpc_res = client.rpc("add_workspace_member", {
                    "p_workspace_id": str(workspace_id),
                    "p_user_id": str(new_user_id),
                    "p_role": role
                }).execute()
                if not rpc_res.data:
                    raise RuntimeError("Failed to add workspace member via RPC.")
                return rpc_res.data[0] if isinstance(rpc_res.data, list) else rpc_res.data
            except Exception as e:
                logger.error(f"Failed to add workspace member in Supabase: {e}")
                raise RuntimeError(f"Database error while adding member: {e}")

        # In-Memory local fallback
        ws = self.workspaces.get(str(workspace_id))
        if not ws:
            raise KeyError(f"Workspace {workspace_id} not found")

        # Check if already a member
        existing = next((m for m in self.workspace_members if m["workspace_id"] == str(workspace_id) and m["user_id"] == str(new_user_id)), None)
        if existing:
            raise ValueError(f"User {new_user_id} is already a member of workspace {workspace_id}")

        # 4. Only creator can insert initial owner membership
        if role == 'owner':
            if inviter_user_id == new_user_id and ws.get("owner_id") == inviter_user_id:
                new_member = {
                    "id": str(uuid.uuid4()),
                    "workspace_id": str(workspace_id),
                    "user_id": str(new_user_id),
                    "role": "owner",
                    "joined_at": datetime.now(timezone.utc).isoformat()
                }
                self.workspace_members.append(new_member)
                return new_member
            raise PermissionError("Only the legitimate workspace creator can insert an owner membership.")

        # Find inviter's role
        inviter_role = next((m["role"] for m in self.workspace_members if m["workspace_id"] == str(workspace_id) and m["user_id"] == str(inviter_user_id)), None)

        # 3. Outsiders and ordinary members cannot insert memberships
        if not inviter_role or inviter_role not in ('owner', 'admin'):
            raise PermissionError("Access denied: Outsiders and ordinary members cannot invite new members.")

        # 1. Only the workspace owner can create or assign another admin
        if role == 'admin':
            if inviter_role != 'owner':
                raise PermissionError("Access denied: Only the workspace owner can create or assign another admin.")
        elif role in ('member', 'guest'):
            # 2. Owners and admins can invite users with member or guest role
            pass
        else:
            raise ValueError(f"Invalid role: {role}")

        new_member = {
            "id": str(uuid.uuid4()),
            "workspace_id": str(workspace_id),
            "user_id": str(new_user_id),
            "role": role,
            "joined_at": datetime.now(timezone.utc).isoformat()
        }
        self.workspace_members.append(new_member)
        return new_member

    def remove_workspace_member(
        self,
        workspace_id: str,
        target_user_id: str,
        user_id: str,
        jwt_token: Optional[str] = None
    ) -> bool:
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot remove member: User JWT token is missing or unauthenticated.")
            try:
                rpc_res = client.rpc("remove_workspace_member", {
                    "p_workspace_id": str(workspace_id),
                    "p_target_user_id": str(target_user_id)
                }).execute()
                return True
            except Exception as e:
                logger.error(f"Failed to remove member in Supabase: {e}")
                raise RuntimeError(f"Database error while removing member: {e}")

        # In-Memory local fallback
        target = next((m for m in self.workspace_members if m["workspace_id"] == str(workspace_id) and m["user_id"] == str(target_user_id)), None)
        if not target:
            raise KeyError(f"Member {target_user_id} not found in workspace {workspace_id}")

        if target["role"] == "owner":
            raise PermissionError("The workspace owner cannot be removed. Transfer ownership or delete the workspace instead.")

        # Self-removal check
        if str(target_user_id) == str(user_id):
            self.workspace_members = [m for m in self.workspace_members if not (m["workspace_id"] == str(workspace_id) and m["user_id"] == str(target_user_id))]
            return True

        # Caller authorization check for removing others
        caller_role = next((m["role"] for m in self.workspace_members if m["workspace_id"] == str(workspace_id) and m["user_id"] == str(user_id)), None)
        if not caller_role or caller_role not in ('owner', 'admin'):
            raise PermissionError("Access denied: Only workspace owners, admins, or the user themselves can remove a membership.")

        if caller_role == "admin" and target["role"] not in ("member", "guest"):
            raise PermissionError("Access denied: Workspace admins can only remove members and guests.")

        self.workspace_members = [m for m in self.workspace_members if not (m["workspace_id"] == str(workspace_id) and m["user_id"] == str(target_user_id))]
        return True

    # --------------------------------------------------------------------------
    # Meeting Operations
    # --------------------------------------------------------------------------
    def get_meetings(
        self,
        workspace_id: str,
        user_id: str,
        jwt_token: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if not self.is_workspace_member(workspace_id, user_id, jwt_token=jwt_token):
            raise PermissionError("Access denied: User is not authorized to access this workspace.")

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot query meetings: User JWT token is missing or unauthenticated.")
            try:
                res = client.table("meetings")\
                    .select("*")\
                    .eq("workspace_id", workspace_id)\
                    .order("meeting_date", desc=True)\
                    .execute()
                return res.data or []
            except Exception as e:
                logger.error(f"Failed to fetch meetings from Supabase: {e}")
                raise RuntimeError(f"Database error while querying meetings: {e}")

        # In-Memory local fallback
        return [m for m in self.meetings.values() if m["workspace_id"] == str(workspace_id)]

    def get_meeting_detail(
        self,
        meeting_id: str,
        user_id: str,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot fetch meeting detail: User JWT token is missing or unauthenticated.")
            try:
                m_res = client.table("meetings").select("*").eq("id", meeting_id).execute()
                if not m_res.data:
                    raise KeyError("Meeting not found")
                meeting = m_res.data[0]
                if not self.is_workspace_member(meeting["workspace_id"], user_id, jwt_token=jwt_token):
                    raise PermissionError("Access denied: User is not authorized to access this meeting.")

                transcripts = client.table("transcript_segments").select("*").eq("meeting_id", meeting_id).order("segment_index").execute()
                summary = client.table("meeting_summaries").select("*").eq("meeting_id", meeting_id).execute()
                decisions = client.table("decisions").select("*").eq("meeting_id", meeting_id).execute()
                tasks = client.table("tasks").select("*").eq("meeting_id", meeting_id).execute()

                return {
                    **meeting,
                    "transcript": transcripts.data or [],
                    "summary": summary.data[0] if summary.data else None,
                    "decisions": decisions.data or [],
                    "tasks": tasks.data or []
                }
            except (KeyError, PermissionError):
                raise
            except Exception as e:
                logger.error(f"Failed to fetch meeting detail from Supabase: {e}")
                raise RuntimeError(f"Database error while fetching meeting details: {e}")

        # In-Memory local fallback
        meeting = self.meetings.get(str(meeting_id))
        if not meeting:
            meeting = list(self.meetings.values())[0]

        if not self.is_workspace_member(meeting["workspace_id"], user_id):
            raise PermissionError("Access denied: User is not authorized to access this meeting.")

        transcripts = self.transcript_segments.get(meeting["id"], [])
        summary = self.meeting_summaries.get(meeting["id"])
        decisions = [d for d in self.decisions.values() if d["meeting_id"] == meeting["id"]]
        tasks = [t for t in self.tasks.values() if t["meeting_id"] == meeting["id"]]

        return {
            **meeting,
            "transcript": transcripts,
            "summary": summary,
            "decisions": decisions,
            "tasks": tasks
        }

    def create_meeting(
        self,
        workspace_id: str,
        created_by: str,
        title: str,
        description: Optional[str] = None,
        duration_seconds: int = 0,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        if not self.is_workspace_member(workspace_id, created_by, ["owner", "admin", "member"], jwt_token=jwt_token):
            raise PermissionError("Access denied: User does not have write access to this workspace.")

        new_id = str(uuid.uuid4())
        new_meeting = {
            "id": new_id,
            "workspace_id": str(workspace_id),
            "created_by": str(created_by),
            "title": title,
            "description": description or "",
            "meeting_date": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": duration_seconds,
            "status": "completed",
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot create meeting: User JWT token is missing or unauthenticated.")
            try:
                res = client.table("meetings").insert(new_meeting).execute()
                return res.data[0]
            except Exception as e:
                logger.error(f"Failed to insert meeting in Supabase: {e}")
                raise RuntimeError(f"Database error while creating meeting: {e}")

        self.meetings[new_id] = new_meeting
        return new_meeting

    def delete_meeting(
        self,
        meeting_id: str,
        user_id: str,
        jwt_token: Optional[str] = None
    ) -> bool:
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot delete meeting: User JWT token is missing or unauthenticated.")
            try:
                m_res = client.table("meetings").select("workspace_id, created_by").eq("id", meeting_id).execute()
                if not m_res.data:
                    return False
                meeting = m_res.data[0]
                if not self.is_workspace_member(meeting["workspace_id"], user_id, ["owner", "admin"], jwt_token=jwt_token) and meeting["created_by"] != user_id:
                    raise PermissionError("Access denied: Only the meeting creator or workspace admins can delete this meeting.")
                client.table("meetings").delete().eq("id", meeting_id).execute()
                return True
            except PermissionError:
                raise
            except Exception as e:
                logger.error(f"Failed to delete meeting in Supabase: {e}")
                raise RuntimeError(f"Database error while deleting meeting: {e}")

        # In-Memory local fallback
        meeting = self.meetings.get(str(meeting_id))
        if not meeting:
            return False

        if not self.is_workspace_member(meeting["workspace_id"], user_id, ["owner", "admin"]) and meeting["created_by"] != user_id:
            raise PermissionError("Access denied: Only the meeting creator or workspace admins can delete this meeting.")

        self.meetings.pop(str(meeting_id), None)
        self.transcript_segments.pop(str(meeting_id), None)
        self.meeting_summaries.pop(str(meeting_id), None)
        self.tasks = {k: v for k, v in self.tasks.items() if v.get("meeting_id") != meeting_id}
        self.decisions = {k: v for k, v in self.decisions.items() if v.get("meeting_id") != meeting_id}
        return True

    # --------------------------------------------------------------------------
    # Task Operations
    # --------------------------------------------------------------------------
    def get_tasks(
        self,
        workspace_id: str,
        user_id: str,
        status: Optional[str] = None,
        jwt_token: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if not self.is_workspace_member(workspace_id, user_id, jwt_token=jwt_token):
            raise PermissionError("Access denied: User is not authorized to access this workspace.")

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot query tasks: User JWT token is missing or unauthenticated.")
            try:
                q = client.table("tasks")\
                    .select("*, meetings!inner(workspace_id)")\
                    .eq("meetings.workspace_id", workspace_id)
                if status:
                    q = q.eq("status", status)
                res = q.execute()
                return res.data or []
            except Exception as e:
                logger.error(f"Failed to fetch tasks from Supabase: {e}")
                raise RuntimeError(f"Database error while querying tasks: {e}")

        # In-Memory local fallback
        ws_meeting_ids = {m["id"] for m in self.meetings.values() if m.get("workspace_id") == str(workspace_id)}
        tasks = [t for t in self.tasks.values() if t.get("meeting_id") in ws_meeting_ids]
        if status:
            tasks = [t for t in tasks if t.get("status") == status]
        return tasks

    def update_task(
        self,
        task_id: str,
        user_id: str,
        update_fields: Dict[str, Any],
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot update task: User JWT token is missing or unauthenticated.")
            try:
                t_res = client.table("tasks").select("id, meeting_id, meetings!inner(workspace_id)").eq("id", task_id).execute()
                if not t_res.data:
                    raise KeyError("Task not found")
                task_row = t_res.data[0]
                ws_id = task_row.get("meetings", {}).get("workspace_id")
                if ws_id and not self.is_workspace_member(ws_id, user_id, jwt_token=jwt_token):
                    raise PermissionError("Access denied: User is not authorized to edit tasks in this workspace.")

                res = client.table("tasks").update(update_fields).eq("id", task_id).execute()
                return res.data[0]
            except (KeyError, PermissionError):
                raise
            except Exception as e:
                logger.error(f"Failed to update task in Supabase: {e}")
                raise RuntimeError(f"Database error while updating task: {e}")

        # In-Memory local fallback
        task = self.tasks.get(str(task_id))
        if not task:
            raise KeyError("Task not found")

        meeting = self.meetings.get(task.get("meeting_id"))
        if meeting and not self.is_workspace_member(meeting["workspace_id"], user_id):
            raise PermissionError("Access denied: User is not authorized to edit tasks in this workspace.")

        for k, v in update_fields.items():
            if v is not None:
                task[k] = v
        return task

    # --------------------------------------------------------------------------
    # Decision & Traceability Timeline Operations
    # --------------------------------------------------------------------------
    def get_decision_timeline(
        self,
        workspace_id: str,
        user_id: str,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        if not self.is_workspace_member(workspace_id, user_id, jwt_token=jwt_token):
            raise PermissionError("Access denied: User is not authorized to access this workspace.")

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot query decisions: User JWT token is missing or unauthenticated.")
            try:
                links_res = client.table("meeting_links").select("*").eq("workspace_id", workspace_id).execute()
                dec_res = client.table("decisions")\
                    .select("*, meetings!inner(workspace_id)")\
                    .eq("meetings.workspace_id", workspace_id)\
                    .execute()
                return {
                    "decisions": dec_res.data or [],
                    "links": links_res.data or []
                }
            except Exception as e:
                logger.error(f"Failed to fetch decision timeline from Supabase: {e}")
                raise RuntimeError(f"Database error while querying decision timeline: {e}")

        # In-Memory local fallback
        ws_meeting_ids = {m["id"] for m in self.meetings.values() if m.get("workspace_id") == str(workspace_id)}
        return {
            "decisions": [d for d in self.decisions.values() if d.get("meeting_id") in ws_meeting_ids],
            "links": [l for l in self.meeting_links if l.get("workspace_id") == str(workspace_id)]
        }

# Global Singleton
db_service = DatabaseService()
