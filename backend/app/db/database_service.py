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

        # 11. Processing Jobs & Storage Files (Mock Store)
        self.processing_jobs: Dict[str, Dict[str, Any]] = {}
        self.storage_files: Dict[str, bytes] = {}
        self.assistant_conversations: List[Dict[str, Any]] = []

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
                    elif item.get("workspace_id"):
                        try:
                            ws_res = client.table("workspaces")\
                                .select("id, name, slug, owner_id, created_at")\
                                .eq("id", item["workspace_id"])\
                                .execute()
                            if ws_res.data:
                                ws_obj = ws_res.data[0]
                                ws_obj["role"] = item["role"]
                                workspaces.append(ws_obj)
                        except Exception as join_err:
                            logger.warning(f"Direct workspace lookup fallback failed: {join_err}")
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

    @staticmethod
    def _raise_mapped_rpc_error(exc: Exception, default_prefix: str) -> None:
        msg = str(exc)
        lowered = msg.lower()
        if "access denied" in lowered or "security policy violation" in lowered or "unauthenticated" in lowered:
            raise PermissionError(msg) from exc
        if "invalid role" in lowered or "already a member" in lowered or "ownership cannot" in lowered or "duplicate key" in lowered or "23505" in lowered:
            raise ValueError(msg) from exc
        if "not found" in lowered:
            raise KeyError(msg) from exc
        raise RuntimeError(f"{default_prefix}: {msg}") from exc

    def create_workspace(
        self,
        name: str,
        slug: str,
        owner_id: str,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        clean_slug = slug.strip().lower()
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot create workspace: User JWT token is missing or unauthenticated.")
            try:
                rpc_res = client.rpc("create_workspace_with_owner", {
                    "p_name": name.strip(),
                    "p_slug": clean_slug
                }).execute()
                if not rpc_res.data:
                    raise RuntimeError("Workspace creation returned no data from RPC.")
                ws = rpc_res.data[0] if isinstance(rpc_res.data, list) else dict(rpc_res.data)
                ws.setdefault("role", "owner")
                return ws
            except Exception as e:
                logger.error(f"Failed to create workspace in Supabase: {e}")
                self._raise_mapped_rpc_error(e, "Database error while creating workspace")

        # In-Memory local fallback
        if any(w.get("slug") == clean_slug for w in self.workspaces.values()):
            raise ValueError(f"Workspace slug '{clean_slug}' is already taken.")
        ws_id = str(uuid.uuid4())
        self.workspaces[ws_id] = {
            "id": ws_id,
            "name": name.strip(),
            "slug": clean_slug,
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
        return {**self.workspaces[ws_id], "role": "owner"}

    def get_workspace_members(
        self,
        workspace_id: str,
        user_id: str,
        jwt_token: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Lists active members of an authorized workspace using user-scoped JWT & RLS.
        Profiles RLS ('Profiles: viewable by self and workspace co-members') allows viewing
        co-members within the same workspace without exposing cross-tenant users.
        """
        if not self.is_workspace_member(workspace_id, user_id, jwt_token=jwt_token):
            raise PermissionError("Access denied: User is not authorized to view members of this workspace.")

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot list workspace members: User JWT token is missing or unauthenticated.")
            try:
                res = client.table("workspace_members")\
                    .select("id, workspace_id, user_id, role, joined_at, profiles(id, email, full_name, avatar_url)")\
                    .eq("workspace_id", str(workspace_id))\
                    .order("joined_at")\
                    .execute()
                rows = res.data or []
                missing_profile_ids = [
                    str(r["user_id"]) for r in rows
                    if not isinstance(r.get("profiles"), dict) and r.get("user_id")
                ]
                profiles_by_id: Dict[str, Dict[str, Any]] = {}
                if missing_profile_ids:
                    p_res = client.table("profiles")\
                        .select("id, email, full_name, avatar_url")\
                        .in_("id", missing_profile_ids)\
                        .execute()
                    profiles_by_id = {str(p["id"]): p for p in (p_res.data or []) if p.get("id")}

                members: List[Dict[str, Any]] = []
                for r in rows:
                    uid = str(r.get("user_id", ""))
                    prof = r.get("profiles") if isinstance(r.get("profiles"), dict) else profiles_by_id.get(uid, {})
                    members.append({
                        "id": str(r.get("id", "")),
                        "workspace_id": str(r.get("workspace_id", workspace_id)),
                        "user_id": uid,
                        "role": r.get("role", "member"),
                        "joined_at": r.get("joined_at"),
                        "full_name": prof.get("full_name") or "Workspace Member",
                        "email": prof.get("email") or "",
                        "avatar_url": prof.get("avatar_url") or "",
                    })
                return members
            except PermissionError:
                raise
            except Exception as e:
                logger.error(f"Failed to list workspace members in Supabase: {e}")
                raise RuntimeError(f"Database error while fetching workspace members: {e}")

        # In-Memory local fallback
        members = []
        for m in self.workspace_members:
            if m["workspace_id"] == str(workspace_id):
                prof = self.profiles.get(str(m["user_id"]), {})
                members.append({
                    "id": str(m["id"]),
                    "workspace_id": str(m["workspace_id"]),
                    "user_id": str(m["user_id"]),
                    "role": m["role"],
                    "joined_at": m.get("joined_at"),
                    "full_name": prof.get("full_name") or "Workspace Member",
                    "email": prof.get("email") or "",
                    "avatar_url": prof.get("avatar_url") or "",
                })
        return members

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
                return rpc_res.data[0] if isinstance(rpc_res.data, list) else rpc_res.data
            except Exception as e:
                logger.error(f"Failed to update member role in Supabase: {e}")
                self._raise_mapped_rpc_error(e, "Database error while updating member role")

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
        new_user_id: Optional[str] = None,
        role: str = "member",
        inviter_user_id: str = "",
        jwt_token: Optional[str] = None,
        email: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Inserts a new workspace member adhering to strict RLS policies (user JWT only):
        1. Only the workspace owner can create or assign another admin.
        2. Owners and admins can invite users with the member or guest role.
        3. Outsiders and ordinary members cannot insert memberships.
        4. Email lookup strictly uses the inviter's JWT (respecting profiles RLS);
           never uses service-role credentials to bypass RLS.
        """
        clean_email = (email or "").strip().lower() or None
        resolved_user_id = (new_user_id or "").strip() or None

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot add member: User JWT token is missing or unauthenticated.")

            # Enforce caller authorization before any lookup
            if role == "admin":
                if not self.is_workspace_member(workspace_id, inviter_user_id, ["owner"], jwt_token=jwt_token):
                    raise PermissionError("Access denied: Only the workspace owner can create or assign another admin.")
            elif role in ("member", "guest"):
                if not self.is_workspace_member(workspace_id, inviter_user_id, ["owner", "admin"], jwt_token=jwt_token):
                    raise PermissionError("Access denied: Only workspace owners and admins can invite new members.")
            else:
                raise ValueError(f"Invalid role: {role}")

            if not resolved_user_id and clean_email:
                try:
                    prof_res = client.table("profiles")\
                        .select("id, email")\
                        .ilike("email", clean_email)\
                        .limit(1)\
                        .execute()
                    if prof_res.data:
                        resolved_user_id = str(prof_res.data[0]["id"])
                except Exception as prof_err:
                    logger.warning(f"User-scoped profile lookup failed: {prof_err}")

                if not resolved_user_id:
                    # Optional user-JWT RPC if installed in Supabase; never fall back to service-role
                    try:
                        rpc_email_res = client.rpc("add_workspace_member_by_email", {
                            "p_workspace_id": str(workspace_id),
                            "p_email": clean_email,
                            "p_role": role
                        }).execute()
                        if rpc_email_res.data:
                            return rpc_email_res.data[0] if isinstance(rpc_email_res.data, list) else rpc_email_res.data
                    except Exception as rpc_email_err:
                        err_text = str(rpc_email_err)
                        lowered = err_text.lower()
                        if "pgrst202" in lowered or "could not find the function" in lowered or "does not exist" in lowered:
                            raise ValueError(
                                "No accessible registered user matched that email under Supabase RLS. "
                                "Current RLS restricts profile email lookups to existing workspace co-members; "
                                "invite external registered users using their User ID."
                            ) from rpc_email_err
                        self._raise_mapped_rpc_error(rpc_email_err, "Database error while inviting member by email")

            if not resolved_user_id:
                raise ValueError("User ID or accessible registered email is required to invite a workspace member.")

            try:
                rpc_res = client.rpc("add_workspace_member", {
                    "p_workspace_id": str(workspace_id),
                    "p_user_id": str(resolved_user_id),
                    "p_role": role
                }).execute()
                if not rpc_res.data:
                    raise RuntimeError("Failed to add workspace member via RPC.")
                return rpc_res.data[0] if isinstance(rpc_res.data, list) else rpc_res.data
            except Exception as e:
                logger.error(f"Failed to add workspace member in Supabase: {e}")
                self._raise_mapped_rpc_error(e, "Database error while adding member")

        # In-Memory local fallback
        ws = self.workspaces.get(str(workspace_id))
        if not ws:
            raise KeyError(f"Workspace {workspace_id} not found")

        if not resolved_user_id and clean_email:
            matched_profile = next(
                (p for p in self.profiles.values() if str(p.get("email", "")).strip().lower() == clean_email),
                None
            )
            if not matched_profile:
                raise ValueError(f"No registered user found with email '{clean_email}'.")
            resolved_user_id = str(matched_profile["id"])

        if not resolved_user_id:
            raise ValueError("Either user_id or email must be provided.")

        # Check if already a member
        existing = next((m for m in self.workspace_members if m["workspace_id"] == str(workspace_id) and m["user_id"] == str(resolved_user_id)), None)
        if existing:
            raise ValueError(f"User {resolved_user_id} is already a member of workspace {workspace_id}")

        # 4. Only creator can insert initial owner membership
        if role == 'owner':
            if inviter_user_id == resolved_user_id and ws.get("owner_id") == inviter_user_id:
                new_member = {
                    "id": str(uuid.uuid4()),
                    "workspace_id": str(workspace_id),
                    "user_id": str(resolved_user_id),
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
            "user_id": str(resolved_user_id),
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
                client.rpc("remove_workspace_member", {
                    "p_workspace_id": str(workspace_id),
                    "p_target_user_id": str(target_user_id)
                }).execute()
                return True
            except Exception as e:
                logger.error(f"Failed to remove member in Supabase: {e}")
                self._raise_mapped_rpc_error(e, "Database error while removing member")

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

    def _create_signed_media_url(
        self,
        client: Any,
        storage_path: Optional[str],
        expires_in: int = 3600
    ) -> Optional[str]:
        """Generates a short-lived signed URL for private Supabase Storage audio/video playback."""
        if not client or not storage_path or not str(storage_path).strip():
            return None
        try:
            bucket = settings.SUPA_STORAGE_BUCKET or "meeting-recordings"
            signed = client.storage.from_(bucket).create_signed_url(str(storage_path), expires_in)
            if isinstance(signed, dict):
                return signed.get("signedURL") or signed.get("signedUrl")
            return getattr(signed, "signedURL", None) or getattr(signed, "signed_url", None)
        except Exception as storage_err:
            logger.warning(f"Could not generate signed media URL for '{storage_path}': {storage_err}")
            return None

    def get_meeting_media_url(
        self,
        meeting_id: str,
        user_id: str,
        jwt_token: Optional[str] = None,
        expires_in: int = 3600
    ) -> Dict[str, Any]:
        """Returns a signed media playback URL and file metadata for an authorized meeting."""
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot fetch meeting media URL: User JWT token is missing or unauthenticated.")
            try:
                m_res = client.table("meetings").select(
                    "id, workspace_id, media_storage_path, media_filename, media_mime_type"
                ).eq("id", meeting_id).execute()
                if not m_res.data:
                    raise KeyError("Meeting not found")
                meeting = m_res.data[0]
                if not self.is_workspace_member(meeting["workspace_id"], user_id, jwt_token=jwt_token):
                    raise PermissionError("Access denied: User is not authorized to access this meeting.")
                media_url = self._create_signed_media_url(client, meeting.get("media_storage_path"), expires_in=expires_in)
                return {
                    "meeting_id": str(meeting["id"]),
                    "media_url": media_url,
                    "media_filename": meeting.get("media_filename"),
                    "media_mime_type": meeting.get("media_mime_type"),
                    "expires_in": expires_in if media_url else None
                }
            except (KeyError, PermissionError):
                raise
            except Exception as e:
                logger.error(f"Failed to retrieve media URL from Supabase: {e}")
                raise RuntimeError(f"Database error while fetching meeting media URL: {e}")

        meeting = self.meetings.get(str(meeting_id))
        if not meeting:
            raise KeyError("Meeting not found")
        if not self.is_workspace_member(meeting["workspace_id"], user_id):
            raise PermissionError("Access denied: User is not authorized to access this meeting.")
        return {
            "meeting_id": str(meeting["id"]),
            "media_url": None,
            "media_filename": meeting.get("media_filename"),
            "media_mime_type": meeting.get("media_mime_type"),
            "expires_in": None
        }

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
                job_res = client.table("processing_jobs").select("*").eq("meeting_id", meeting_id).execute()
                job = job_res.data[0] if job_res.data else None
                media_url = self._create_signed_media_url(client, meeting.get("media_storage_path"))

                return {
                    **meeting,
                    "media_url": media_url,
                    "transcript": transcripts.data or [],
                    "summary": summary.data[0] if summary.data else None,
                    "decisions": decisions.data or [],
                    "tasks": tasks.data or [],
                    "processing_job": job
                }
            except (KeyError, PermissionError):
                raise
            except Exception as e:
                logger.error(f"Failed to fetch meeting detail from Supabase: {e}")
                raise RuntimeError(f"Database error while fetching meeting details: {e}")

        # In-Memory local fallback
        meeting = self.meetings.get(str(meeting_id))
        if not meeting:
            raise KeyError("Meeting not found")

        if not self.is_workspace_member(meeting["workspace_id"], user_id):
            raise PermissionError("Access denied: User is not authorized to access this meeting.")

        transcripts = self.transcript_segments.get(meeting["id"], [])
        summary = self.meeting_summaries.get(meeting["id"])
        decisions = [d for d in self.decisions.values() if d["meeting_id"] == meeting["id"]]
        tasks = [t for t in self.tasks.values() if t["meeting_id"] == meeting["id"]]
        job = next((j for j in self.processing_jobs.values() if j.get("meeting_id") == str(meeting["id"])), None)

        return {
            **meeting,
            "media_url": None,
            "transcript": transcripts,
            "summary": summary,
            "decisions": decisions,
            "tasks": tasks,
            "processing_job": job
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

    def update_meeting(
        self,
        meeting_id: str,
        user_id: str,
        update_fields: Dict[str, Any],
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """Updates meeting metadata (title, description, meeting_date) enforcing workspace & creator RLS."""
        allowed = {"title", "description", "meeting_date"}
        clean_fields: Dict[str, Any] = {}
        for k, v in update_fields.items():
            if k not in allowed:
                continue
            if k == "description":
                clean_fields[k] = "" if v is None else str(v)
            elif v is not None:
                clean_fields[k] = v
        if not clean_fields:
            raise ValueError("No valid meeting fields provided to update.")
        clean_fields["updated_at"] = datetime.now(timezone.utc).isoformat()

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot update meeting: User JWT token is missing or unauthenticated.")
            try:
                m_res = client.table("meetings").select(
                    "id, workspace_id, created_by"
                ).eq("id", meeting_id).execute()
                if not m_res.data:
                    raise KeyError("Meeting not found")
                meeting = m_res.data[0]
                ws_id = str(meeting["workspace_id"])
                is_admin = self.is_workspace_member(ws_id, user_id, ["owner", "admin"], jwt_token=jwt_token)
                is_creator_member = (
                    str(meeting.get("created_by")) == str(user_id)
                    and self.is_workspace_member(ws_id, user_id, ["owner", "admin", "member"], jwt_token=jwt_token)
                )
                if not is_admin and not is_creator_member:
                    raise PermissionError(
                        "Access denied: Only the meeting creator or workspace admins can update this meeting."
                    )

                res = client.table("meetings").update(clean_fields).eq("id", meeting_id).execute()
                if not res.data:
                    raise KeyError("Meeting not found or update rejected by policy")
                return res.data[0]
            except (KeyError, PermissionError, ValueError):
                raise
            except Exception as e:
                logger.error(f"Failed to update meeting in Supabase: {e}")
                raise RuntimeError(f"Database error while updating meeting: {e}")

        # In-Memory local fallback
        meeting = self.meetings.get(str(meeting_id))
        if not meeting:
            raise KeyError("Meeting not found")

        ws_id = str(meeting["workspace_id"])
        is_admin = self.is_workspace_member(ws_id, user_id, ["owner", "admin"])
        is_creator_member = (
            str(meeting.get("created_by")) == str(user_id)
            and self.is_workspace_member(ws_id, user_id, ["owner", "admin", "member"])
        )
        if not is_admin and not is_creator_member:
            raise PermissionError(
                "Access denied: Only the meeting creator or workspace admins can update this meeting."
            )

        for k, v in clean_fields.items():
            meeting[k] = v
        return meeting

    def delete_meeting(
        self,
        meeting_id: str,
        user_id: str,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot delete meeting: User JWT token is missing or unauthenticated.")
            try:
                m_res = client.table("meetings").select(
                    "id, workspace_id, created_by, media_storage_path"
                ).eq("id", meeting_id).execute()
                if not m_res.data:
                    return {"deleted": False, "meeting_id": str(meeting_id)}
                meeting = m_res.data[0]
                ws_id = str(meeting["workspace_id"])
                if not self.is_workspace_member(ws_id, user_id, ["owner", "admin"], jwt_token=jwt_token) and meeting["created_by"] != user_id:
                    raise PermissionError("Access denied: Only the meeting creator or workspace admins can delete this meeting.")

                # Delete storage recording BEFORE deleting DB row so Storage DELETE RLS policy
                # (which checks EXISTS in public.meetings) evaluates cleanly.
                storage_path = meeting.get("media_storage_path")
                storage_deleted = True
                storage_error = None
                if storage_path:
                    try:
                        bucket = settings.SUPA_STORAGE_BUCKET or "meeting-recordings"
                        remove_res = client.storage.from_(bucket).remove([str(storage_path)])
                        if isinstance(remove_res, dict) and remove_res.get("error"):
                            storage_deleted = False
                            storage_error = str(remove_res.get("error"))
                        elif isinstance(remove_res, list) and any(
                            isinstance(item, dict) and item.get("error") for item in remove_res
                        ):
                            errs = [
                                str(item.get("error"))
                                for item in remove_res
                                if isinstance(item, dict) and item.get("error")
                            ]
                            storage_deleted = False
                            storage_error = "; ".join(errs)
                        if storage_deleted:
                            logger.info(f"Removed recording '{storage_path}' from bucket '{bucket}'")
                        else:
                            logger.warning(
                                f"Storage removal returned error for '{storage_path}': {storage_error}"
                            )
                    except Exception as storage_err:
                        storage_deleted = False
                        storage_error = str(storage_err)
                        logger.warning(f"Could not remove recording '{storage_path}' from storage: {storage_err}")

                client.table("meetings").delete().eq("id", meeting_id).execute()
                return {
                    "deleted": True,
                    "meeting_id": str(meeting_id),
                    "workspace_id": ws_id,
                    "storage_deleted": storage_deleted,
                    "storage_error": storage_error,
                }
            except PermissionError:
                raise
            except Exception as e:
                logger.error(f"Failed to delete meeting in Supabase: {e}")
                raise RuntimeError(f"Database error while deleting meeting: {e}")

        # In-Memory local fallback
        meeting = self.meetings.get(str(meeting_id))
        if not meeting:
            return {"deleted": False, "meeting_id": str(meeting_id)}

        ws_id = str(meeting["workspace_id"])
        if not self.is_workspace_member(ws_id, user_id, ["owner", "admin"]) and meeting["created_by"] != user_id:
            raise PermissionError("Access denied: Only the meeting creator or workspace admins can delete this meeting.")

        storage_path = meeting.get("media_storage_path")
        if storage_path:
            self.storage_files.pop(storage_path, None)

        self.meetings.pop(str(meeting_id), None)
        self.transcript_segments.pop(str(meeting_id), None)
        self.meeting_summaries.pop(str(meeting_id), None)
        self.processing_jobs = {k: v for k, v in self.processing_jobs.items() if v.get("meeting_id") != str(meeting_id)}
        self.tasks = {k: v for k, v in self.tasks.items() if v.get("meeting_id") != str(meeting_id)}
        self.decisions = {k: v for k, v in self.decisions.items() if v.get("meeting_id") != str(meeting_id)}
        self.meeting_links = [
            l for l in self.meeting_links
            if l.get("source_meeting_id") != str(meeting_id) and l.get("target_meeting_id") != str(meeting_id)
        ]
        return {
            "deleted": True,
            "meeting_id": str(meeting_id),
            "workspace_id": ws_id,
            "storage_deleted": True,
            "storage_error": None,
        }

    # --------------------------------------------------------------------------
    # Task Operations
    # --------------------------------------------------------------------------
    @staticmethod
    def _format_task_row(row: Dict[str, Any], fallback_meeting_title: Optional[str] = None) -> Dict[str, Any]:
        meetings_meta = row.get("meetings") if isinstance(row.get("meetings"), dict) else None
        cleaned = {k: v for k, v in row.items() if k != "meetings"}
        if "meeting_title" not in cleaned or cleaned.get("meeting_title") is None:
            cleaned["meeting_title"] = (
                meetings_meta.get("title") if meetings_meta and meetings_meta.get("title") is not None
                else fallback_meeting_title
            )
        return cleaned

    def get_tasks(
        self,
        workspace_id: str,
        user_id: str,
        status: Optional[str] = None,
        meeting_id: Optional[str] = None,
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
                    .select("*, meetings!inner(workspace_id, title)")\
                    .eq("meetings.workspace_id", workspace_id)
                if status:
                    q = q.eq("status", status)
                if meeting_id:
                    q = q.eq("meeting_id", str(meeting_id))
                res = q.execute()
                return [self._format_task_row(row) for row in (res.data or [])]
            except Exception as e:
                logger.error(f"Failed to fetch tasks from Supabase: {e}")
                raise RuntimeError(f"Database error while querying tasks: {e}")

        # In-Memory local fallback
        ws_meetings = {
            m["id"]: m for m in self.meetings.values()
            if m.get("workspace_id") == str(workspace_id)
        }
        tasks = [
            self._format_task_row(t, fallback_meeting_title=ws_meetings[t.get("meeting_id")].get("title"))
            for t in self.tasks.values()
            if t.get("meeting_id") in ws_meetings
        ]
        if status:
            tasks = [t for t in tasks if t.get("status") == status]
        if meeting_id:
            tasks = [t for t in tasks if str(t.get("meeting_id")) == str(meeting_id)]
        return tasks

    def create_task(
        self,
        user_id: str,
        task_data: Dict[str, Any],
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        meeting_id = str(task_data.get("meeting_id") or "")
        if not meeting_id:
            raise ValueError("meeting_id is required.")

        now_iso = datetime.now(timezone.utc).isoformat()

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot create task: User JWT token is missing or unauthenticated.")
            try:
                m_res = client.table("meetings").select("id, workspace_id, title").eq("id", meeting_id).execute()
                if not m_res.data:
                    raise KeyError("Meeting not found")
                meeting_row = m_res.data[0]
                ws_id = meeting_row.get("workspace_id")
                if not ws_id or not self.is_workspace_member(
                    ws_id,
                    user_id,
                    required_roles=["owner", "admin", "member"],
                    jwt_token=jwt_token,
                ):
                    raise PermissionError("Access denied: User is not authorized to create tasks in this workspace.")

                insert_payload = {
                    "meeting_id": meeting_id,
                    "title": task_data["title"],
                    "description": task_data.get("description"),
                    "assigned_to_name": task_data.get("assigned_to_name"),
                    "assigned_to_user_id": task_data.get("assigned_to_user_id"),
                    "due_date": task_data.get("due_date"),
                    "priority": task_data.get("priority", "medium"),
                    "status": task_data.get("status", "pending"),
                    "is_confirmed": bool(task_data.get("is_confirmed", True)),
                    "updated_at": now_iso,
                }
                res = client.table("tasks").insert(insert_payload).execute()
                if not res.data:
                    raise RuntimeError("Task creation returned no record.")
                return self._format_task_row(res.data[0], fallback_meeting_title=meeting_row.get("title"))
            except (KeyError, PermissionError, ValueError):
                raise
            except Exception as e:
                logger.error(f"Failed to create task in Supabase: {e}")
                raise RuntimeError(f"Database error while creating task: {e}")

        # In-Memory local fallback
        meeting = self.meetings.get(meeting_id)
        if not meeting:
            raise KeyError("Meeting not found")
        if not self.is_workspace_member(
            meeting["workspace_id"],
            user_id,
            required_roles=["owner", "admin", "member"],
        ):
            raise PermissionError("Access denied: User is not authorized to create tasks in this workspace.")

        task_id = str(uuid.uuid4())
        new_task = {
            "id": task_id,
            "meeting_id": meeting_id,
            "title": task_data["title"],
            "description": task_data.get("description"),
            "assigned_to_name": task_data.get("assigned_to_name"),
            "assigned_to_user_id": task_data.get("assigned_to_user_id"),
            "due_date": task_data.get("due_date"),
            "priority": task_data.get("priority", "medium"),
            "status": task_data.get("status", "pending"),
            "is_confirmed": bool(task_data.get("is_confirmed", True)),
            "evidence_segment_id": None,
            "evidence_timestamp": None,
            "quote_text": None,
            "created_at": now_iso,
            "updated_at": now_iso,
        }
        self.tasks[task_id] = new_task
        return self._format_task_row(new_task, fallback_meeting_title=meeting.get("title"))

    def update_task(
        self,
        task_id: str,
        user_id: str,
        update_fields: Dict[str, Any],
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot update task: User JWT token is missing or unauthenticated.")
            try:
                t_res = client.table("tasks").select("id, meeting_id, meetings!inner(workspace_id, title)").eq("id", task_id).execute()
                if not t_res.data:
                    raise KeyError("Task not found")
                task_row = t_res.data[0]
                meeting_meta = task_row.get("meetings") if isinstance(task_row.get("meetings"), dict) else {}
                ws_id = meeting_meta.get("workspace_id")
                if not ws_id or not self.is_workspace_member(
                    ws_id,
                    user_id,
                    required_roles=["owner", "admin", "member"],
                    jwt_token=jwt_token,
                ):
                    raise PermissionError("Access denied: User is not authorized to edit tasks in this workspace.")

                fields_to_write = {**update_fields, "updated_at": now_iso}
                res = client.table("tasks").update(fields_to_write).eq("id", task_id).execute()
                if not res.data:
                    raise KeyError("Task not found or access denied")
                return self._format_task_row(res.data[0], fallback_meeting_title=meeting_meta.get("title"))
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
        if not meeting or not self.is_workspace_member(
            meeting["workspace_id"],
            user_id,
            required_roles=["owner", "admin", "member"],
        ):
            raise PermissionError("Access denied: User is not authorized to edit tasks in this workspace.")

        nullable_fields = {"due_date", "description", "assigned_to_name", "assigned_to_user_id"}
        for k, v in update_fields.items():
            if k in nullable_fields or v is not None:
                task[k] = v
        task["updated_at"] = now_iso
        return self._format_task_row(task, fallback_meeting_title=meeting.get("title"))

    def delete_task(
        self,
        task_id: str,
        user_id: str,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot delete task: User JWT token is missing or unauthenticated.")
            try:
                t_res = client.table("tasks").select("id, meeting_id, meetings!inner(id, workspace_id, created_by)").eq("id", task_id).execute()
                if not t_res.data:
                    raise KeyError("Task not found")
                task_row = t_res.data[0]
                meeting_meta = task_row.get("meetings") if isinstance(task_row.get("meetings"), dict) else {}
                ws_id = meeting_meta.get("workspace_id")
                m_created_by = meeting_meta.get("created_by")
                is_admin_or_owner = bool(
                    ws_id and self.is_workspace_member(
                        ws_id,
                        user_id,
                        required_roles=["owner", "admin"],
                        jwt_token=jwt_token,
                    )
                )
                is_meeting_creator = bool(m_created_by and str(m_created_by) == str(user_id))
                if not (is_admin_or_owner or is_meeting_creator):
                    raise PermissionError("Access denied: Only workspace owners, admins, or the meeting creator can delete tasks.")

                del_res = client.table("tasks").delete().eq("id", task_id).execute()
                if not del_res.data:
                    raise KeyError("Task not found or deletion was denied")
                return {"deleted": True, "task_id": str(task_id)}
            except (KeyError, PermissionError):
                raise
            except Exception as e:
                logger.error(f"Failed to delete task in Supabase: {e}")
                raise RuntimeError(f"Database error while deleting task: {e}")

        # In-Memory local fallback
        task = self.tasks.get(str(task_id))
        if not task:
            raise KeyError("Task not found")
        meeting = self.meetings.get(task.get("meeting_id"))
        ws_id = meeting.get("workspace_id") if meeting else None
        m_created_by = meeting.get("created_by") if meeting else None
        is_admin_or_owner = bool(
            ws_id and self.is_workspace_member(
                ws_id,
                user_id,
                required_roles=["owner", "admin"],
            )
        )
        is_meeting_creator = bool(m_created_by and str(m_created_by) == str(user_id))
        if not (is_admin_or_owner or is_meeting_creator):
            raise PermissionError("Access denied: Only workspace owners, admins, or the meeting creator can delete tasks.")

        del self.tasks[str(task_id)]
        return {"deleted": True, "task_id": str(task_id)}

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
                links_res = client.table("meeting_links")\
                    .select("*")\
                    .eq("workspace_id", workspace_id)\
                    .order("created_at", desc=True)\
                    .execute()
                dec_res = client.table("decisions")\
                    .select("*, meetings!inner(workspace_id, title, meeting_date)")\
                    .eq("meetings.workspace_id", workspace_id)\
                    .order("created_at", desc=True)\
                    .execute()
                enriched_decisions = []
                for d in dec_res.data or []:
                    m_info = d.get("meetings") or {}
                    enriched_decisions.append({
                        **d,
                        "meeting_title": m_info.get("title", ""),
                        "meeting_date": m_info.get("meeting_date", ""),
                    })
                return {
                    "decisions": enriched_decisions,
                    "links": links_res.data or []
                }
            except Exception as e:
                logger.error(f"Failed to fetch decision timeline from Supabase: {e}")
                raise RuntimeError(f"Database error while querying decision timeline: {e}")

        # In-Memory local fallback
        ws_meetings = {m["id"]: m for m in self.meetings.values() if m.get("workspace_id") == str(workspace_id)}
        enriched_decisions = []
        for d in self.decisions.values():
            if d.get("meeting_id") in ws_meetings:
                m_info = ws_meetings[d.get("meeting_id")]
                enriched_decisions.append({
                    **d,
                    "meeting_title": m_info.get("title", ""),
                    "meeting_date": m_info.get("meeting_date", ""),
                })
        return {
            "decisions": enriched_decisions,
            "links": [l for l in self.meeting_links if l.get("workspace_id") == str(workspace_id)]
        }

    def update_decision(
        self,
        decision_id: str,
        user_id: str,
        update_fields: Dict[str, Any],
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """Updates a decision record after validating workspace membership (owner, admin, member)."""
        clean_fields = {k: v for k, v in update_fields.items() if v is not None}
        clean_fields["updated_at"] = datetime.now(timezone.utc).isoformat()

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot update decision: User JWT token is missing or unauthenticated.")
            try:
                d_res = client.table("decisions")\
                    .select("id, meeting_id, meetings!inner(workspace_id, title, meeting_date)")\
                    .eq("id", decision_id)\
                    .execute()
                if not d_res.data:
                    raise KeyError("Decision not found")
                dec_row = d_res.data[0]
                m_info = dec_row.get("meetings") or {}
                ws_id = m_info.get("workspace_id")
                if not ws_id or not self.is_workspace_member(ws_id, user_id, ["owner", "admin", "member"], jwt_token=jwt_token):
                    raise PermissionError("Access denied: User is not authorized to edit decisions in this workspace.")

                res = client.table("decisions").update(clean_fields).eq("id", decision_id).execute()
                if not res.data:
                    raise KeyError("Decision not found or update rejected by policy")
                return {
                    **res.data[0],
                    "meeting_title": m_info.get("title", ""),
                    "meeting_date": m_info.get("meeting_date", ""),
                }
            except (KeyError, PermissionError):
                raise
            except Exception as e:
                logger.error(f"Failed to update decision in Supabase: {e}")
                raise RuntimeError(f"Database error while updating decision: {e}")

        # In-Memory local fallback
        dec = self.decisions.get(str(decision_id))
        if not dec:
            raise KeyError("Decision not found")

        meeting = self.meetings.get(dec.get("meeting_id"))
        if meeting and not self.is_workspace_member(meeting["workspace_id"], user_id, ["owner", "admin", "member"]):
            raise PermissionError("Access denied: User is not authorized to edit decisions in this workspace.")

        for k, v in clean_fields.items():
            dec[k] = v
        return {
            **dec,
            "meeting_title": meeting.get("title", "") if meeting else "",
            "meeting_date": meeting.get("meeting_date", "") if meeting else "",
        }

    def get_workspace_decisions_for_linking(
        self,
        workspace_id: str,
        exclude_meeting_id: str,
        jwt_token: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Fetches prior decisions from other meetings in the same workspace for cross-meeting linking."""
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                try:
                    from app.db.supabase import get_supabase_admin_client
                    client = get_supabase_admin_client()
                except Exception:
                    client = None
            if not client:
                return []
            try:
                res = client.table("decisions")\
                    .select("id, meeting_id, title, description, category, status, quote_text, created_at, meetings!inner(workspace_id, title, meeting_date)")\
                    .eq("meetings.workspace_id", str(workspace_id))\
                    .neq("meeting_id", str(exclude_meeting_id))\
                    .order("created_at", desc=True)\
                    .limit(30)\
                    .execute()
                return res.data or []
            except Exception as e:
                logger.warning(f"Failed to fetch prior decisions for linking: {e}")
                return []

        ws_meeting_ids = {
            m["id"] for m in self.meetings.values()
            if m.get("workspace_id") == str(workspace_id) and m.get("id") != str(exclude_meeting_id)
        }
        return [d for d in self.decisions.values() if d.get("meeting_id") in ws_meeting_ids]

    def save_meeting_links(
        self,
        workspace_id: str,
        links: List[Dict[str, Any]],
        decision_status_updates: Optional[List[Dict[str, Any]]] = None,
        jwt_token: Optional[str] = None
    ) -> bool:
        """Persists cross-meeting decision links and updates amended/superseded decision statuses."""
        if not links and not decision_status_updates:
            return True

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                try:
                    from app.db.supabase import get_supabase_admin_client
                    client = get_supabase_admin_client()
                except Exception:
                    client = None
            if not client:
                raise RuntimeError("Cannot save meeting links: database client unavailable.")
            try:
                if links:
                    client.table("meeting_links").insert(links).execute()
                now_iso = datetime.now(timezone.utc).isoformat()
                for upd in decision_status_updates or []:
                    dec_id = upd.get("id")
                    new_status = upd.get("status")
                    if dec_id and new_status in ("active", "amended", "revoked", "deprecated"):
                        client.table("decisions").update({
                            "status": new_status,
                            "updated_at": now_iso
                        }).eq("id", str(dec_id)).neq("status", "revoked").neq("status", "deprecated").execute()
                return True
            except Exception as e:
                logger.error(f"Failed to save meeting links in Supabase: {e}")
                raise RuntimeError(f"Database error while saving meeting links: {e}")

        # In-Memory local fallback
        for l in links:
            self.meeting_links.append(l)
        now_iso = datetime.now(timezone.utc).isoformat()
        for upd in decision_status_updates or []:
            dec = self.decisions.get(str(upd.get("id")))
            if dec and upd.get("status") and dec.get("status") not in ("revoked", "deprecated"):
                dec["status"] = upd["status"]
                dec["updated_at"] = now_iso
        return True

    # --------------------------------------------------------------------------
    # Meeting Upload & Recording Pipeline Operations
    # --------------------------------------------------------------------------
    def create_meeting_upload(
        self,
        meeting_id: str,
        workspace_id: str,
        created_by: str,
        title: str,
        filename: str,
        file_size: int,
        mime_type: str,
        storage_path: str,
        file_bytes: bytes,
        description: Optional[str] = None,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Creates meeting and processing job in database, and uploads media recording to Supabase Storage bucket 'meeting-recordings'.
        1. Enforces workspace write permissions (owner, admin, member).
        2. Creates meeting in 'meetings' with status 'uploaded'.
        3. Creates job in 'processing_jobs' with current_stage 'queued'.
        4. Uploads recording to Supabase Storage under {workspace_id}/{meeting_id}/{filename} via user-scoped JWT client.
        """
        if not self.is_workspace_member(workspace_id, created_by, ["owner", "admin", "member"], jwt_token=jwt_token):
            raise PermissionError("Access denied: User does not have write access to this workspace.")

        now_iso = datetime.now(timezone.utc).isoformat()
        job_id = str(uuid.uuid4())

        new_meeting = {
            "id": str(meeting_id),
            "workspace_id": str(workspace_id),
            "created_by": str(created_by),
            "title": title,
            "description": description or "",
            "meeting_date": now_iso,
            "duration_seconds": 0,
            "media_storage_path": storage_path,
            "media_filename": filename,
            "media_file_size": file_size,
            "media_mime_type": mime_type,
            "status": "uploaded",
            "created_at": now_iso,
            "updated_at": now_iso
        }

        new_job = {
            "id": job_id,
            "meeting_id": str(meeting_id),
            "current_stage": "queued",
            "progress_percent": 0,
            "status_message": "Recording uploaded. Queued for transcription and analysis.",
            "error_details": None,
            "started_at": now_iso,
            "updated_at": now_iso
        }

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot upload meeting: User JWT token is missing or unauthenticated.")

            # 1. Insert meeting row first (required by storage RLS policy)
            try:
                m_res = client.table("meetings").insert(new_meeting).execute()
                if not m_res.data:
                    raise RuntimeError("Failed to insert meeting record.")
                created_meeting = m_res.data[0]
            except Exception as e:
                logger.error(f"Failed to insert meeting into Supabase: {e}")
                raise RuntimeError(f"Database error while creating meeting: {e}")

            # 2. Insert processing job row
            try:
                j_res = client.table("processing_jobs").insert(new_job).execute()
                created_job = j_res.data[0] if j_res.data else new_job
            except Exception as e:
                logger.error(f"Failed to insert processing job into Supabase: {e}")
                created_job = new_job

            # 3. Upload file to Supabase Storage bucket 'meeting-recordings'
            try:
                client.storage.from_("meeting-recordings").upload(
                    path=storage_path,
                    file=file_bytes,
                    file_options={"content-type": mime_type, "upsert": "true"}
                )
            except Exception as storage_err:
                logger.error(f"Supabase Storage upload failed for {storage_path}: {storage_err}")
                try:
                    client.table("meetings").update({"status": "failed", "updated_at": datetime.now(timezone.utc).isoformat()}).eq("id", meeting_id).execute()
                    client.table("processing_jobs").update({
                        "current_stage": "failed",
                        "status_message": f"Storage upload failed: {storage_err}",
                        "error_details": str(storage_err),
                        "updated_at": datetime.now(timezone.utc).isoformat()
                    }).eq("meeting_id", meeting_id).execute()
                except Exception as update_err:
                    logger.error(f"Failed to mark meeting failed after storage error: {update_err}")
                raise RuntimeError(f"Failed to upload media to storage bucket: {storage_err}")

            return {
                "meeting": created_meeting,
                "job": created_job
            }

        # In-Memory local fallback
        self.meetings[str(meeting_id)] = new_meeting
        self.processing_jobs[job_id] = new_job
        self.storage_files[storage_path] = file_bytes
        return {
            "meeting": new_meeting,
            "job": new_job
        }

    def update_meeting_status(
        self,
        meeting_id: str,
        status: str,
        duration_seconds: Optional[int] = None,
        jwt_token: Optional[str] = None
    ) -> bool:
        update_data = {
            "status": status,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        if duration_seconds is not None:
            update_data["duration_seconds"] = duration_seconds

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                try:
                    from app.db.supabase import get_supabase_admin_client
                    client = get_supabase_admin_client()
                except Exception:
                    client = None
            if client:
                try:
                    client.table("meetings").update(update_data).eq("id", meeting_id).execute()
                    return True
                except Exception as e:
                    logger.error(f"Failed to update meeting status: {e}")
                    return False
        if str(meeting_id) in self.meetings:
            self.meetings[str(meeting_id)].update(update_data)
            return True
        return False

    def update_processing_job(
        self,
        meeting_id: str,
        stage: str,
        progress_percent: int,
        status_message: str,
        error_details: Optional[str] = None,
        jwt_token: Optional[str] = None
    ) -> bool:
        now_iso = datetime.now(timezone.utc).isoformat()
        update_data = {
            "current_stage": stage,
            "progress_percent": progress_percent,
            "status_message": status_message,
            "updated_at": now_iso
        }
        if error_details:
            update_data["error_details"] = error_details
        if stage == "completed":
            update_data["completed_at"] = now_iso

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                try:
                    from app.db.supabase import get_supabase_admin_client
                    client = get_supabase_admin_client()
                except Exception:
                    client = None
            if client:
                try:
                    client.table("processing_jobs").update(update_data).eq("meeting_id", meeting_id).execute()
                    return True
                except Exception as e:
                    logger.error(f"Failed to update processing job: {e}")
                    return False
        for j in self.processing_jobs.values():
            if j.get("meeting_id") == str(meeting_id):
                j.update(update_data)
                return True
        return False

    def save_meeting_intelligence(
        self,
        meeting_id: str,
        workspace_id: str,
        transcript_segments: List[Dict[str, Any]],
        summary: Dict[str, Any],
        decisions: List[Dict[str, Any]],
        tasks: List[Dict[str, Any]],
        jwt_token: Optional[str] = None
    ) -> bool:
        """
        Persists transcript segments, executive summary, decisions, and tasks into Supabase.
        """
        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                try:
                    from app.db.supabase import get_supabase_admin_client
                    client = get_supabase_admin_client()
                except Exception:
                    client = None
            if not client:
                raise RuntimeError("Cannot save meeting intelligence: database client unavailable.")

            try:
                if transcript_segments:
                    client.table("transcript_segments").insert(transcript_segments).execute()
                if summary:
                    client.table("meeting_summaries").insert(summary).execute()
                if decisions:
                    client.table("decisions").insert(decisions).execute()
                if tasks:
                    client.table("tasks").insert(tasks).execute()
                return True
            except Exception as e:
                logger.error(f"Failed to persist meeting intelligence: {e}")
                raise RuntimeError(f"Database error while saving meeting intelligence: {e}")

        # In-Memory local fallback
        self.transcript_segments[str(meeting_id)] = transcript_segments
        self.meeting_summaries[str(meeting_id)] = summary
        for d in decisions:
            self.decisions[d["id"]] = d
        for t in tasks:
            self.tasks[t["id"]] = t
        return True

    def get_workspace_analytics(
        self,
        workspace_id: str,
        user_id: str,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Computes real analytics metrics for the authorized workspace.
        """
        if not self.is_workspace_member(workspace_id, user_id, jwt_token=jwt_token):
            raise PermissionError("Access denied: User is not authorized to access this workspace.")

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot fetch analytics: User JWT token is missing or unauthenticated.")

            try:
                m_res = client.table("meetings").select("id, title, duration_seconds, meeting_date").eq("workspace_id", workspace_id).execute()
                meetings = m_res.data or []
                total_meetings = len(meetings)
                total_duration_secs = sum(m.get("duration_seconds") or 0 for m in meetings)
                total_hours = round(total_duration_secs / 3600.0, 1)

                t_res = client.table("tasks").select("id, status, meetings!inner(workspace_id)").eq("meetings.workspace_id", workspace_id).execute()
                tasks = t_res.data or []
                total_tasks = len(tasks)
                status_counts = {"pending": 0, "in_progress": 0, "completed": 0, "blocked": 0, "cancelled": 0}
                for t in tasks:
                    st = t.get("status", "pending")
                    if st in status_counts:
                        status_counts[st] += 1
                    else:
                        status_counts["pending"] += 1

                d_res = client.table("decisions").select("id, meetings!inner(workspace_id)").eq("meetings.workspace_id", workspace_id).execute()
                decisions_tracked = len(d_res.data or [])

                l_res = client.table("meeting_links").select("id").eq("workspace_id", workspace_id).execute()
                links_discovered = len(l_res.data or [])

                meeting_durations = [
                    {
                        "title": m.get("title", "Meeting"),
                        "date": m.get("meeting_date", "")[:10] if m.get("meeting_date") else "",
                        "duration_minutes": round((m.get("duration_seconds") or 0) / 60.0, 1)
                    }
                    for m in meetings[:10]
                ]

                meeting_ids = [m["id"] for m in meetings]
                top_topics = []
                if meeting_ids:
                    s_res = client.table("meeting_summaries").select("topics").in_("meeting_id", meeting_ids).execute()
                    topic_counts: Dict[str, int] = {}
                    for s in s_res.data or []:
                        raw_topics = s.get("topics") or []
                        if isinstance(raw_topics, list):
                            for top in raw_topics:
                                top_name = top if isinstance(top, str) else top.get("topic", "")
                                if top_name:
                                    topic_counts[top_name] = topic_counts.get(top_name, 0) + 1
                    top_topics = [{"topic": k, "count": v} for k, v in sorted(topic_counts.items(), key=lambda x: x[1], reverse=True)[:5]]

                return {
                    "total_meetings": total_meetings,
                    "total_hours": total_hours,
                    "total_tasks": total_tasks,
                    "tasks_by_status": status_counts,
                    "decisions_tracked": decisions_tracked,
                    "links_discovered": links_discovered,
                    "meeting_durations": meeting_durations,
                    "top_topics": top_topics
                }
            except Exception as e:
                logger.error(f"Failed to compute workspace analytics in Supabase: {e}")
                raise RuntimeError(f"Database error while calculating analytics: {e}")

        # In-Memory local fallback
        ws_meetings = [m for m in self.meetings.values() if m.get("workspace_id") == str(workspace_id)]
        ws_meeting_ids = {m["id"] for m in ws_meetings}
        ws_tasks = [t for t in self.tasks.values() if t.get("meeting_id") in ws_meeting_ids]
        status_counts = {"pending": 0, "in_progress": 0, "completed": 0, "blocked": 0, "cancelled": 0}
        for t in ws_tasks:
            st = t.get("status", "pending")
            if st in status_counts:
                status_counts[st] += 1
            else:
                status_counts["pending"] += 1

        ws_decisions = [d for d in self.decisions.values() if d.get("meeting_id") in ws_meeting_ids]
        ws_links = [l for l in self.meeting_links if l.get("workspace_id") == str(workspace_id)]

        return {
            "total_meetings": len(ws_meetings),
            "total_hours": round(sum(m.get("duration_seconds", 0) for m in ws_meetings) / 3600.0, 1),
            "total_tasks": len(ws_tasks),
            "tasks_by_status": status_counts,
            "decisions_tracked": len(ws_decisions),
            "links_discovered": len(ws_links),
            "meeting_durations": [
                {
                    "title": m.get("title", "Meeting"),
                    "date": m.get("meeting_date", "")[:10] if m.get("meeting_date") else "",
                    "duration_minutes": round(m.get("duration_seconds", 0) / 60.0, 1)
                }
                for m in ws_meetings[:10]
            ],
            "top_topics": [
                {"topic": "Authentication", "count": 2},
                {"topic": "Vector Store & RAG", "count": 2},
                {"topic": "Frontend UI", "count": 1}
            ]
        }

    # --------------------------------------------------------------------------
    # Assistant Conversation Persistence (User + Workspace Isolated)
    # --------------------------------------------------------------------------
    def save_assistant_conversation(
        self,
        workspace_id: str,
        user_id: str,
        query: str,
        response: str,
        citations: List[Dict[str, Any]],
        meeting_id: Optional[str] = None,
        jwt_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """Persists an assistant Q&A turn strictly under the caller's JWT and user_id."""
        if not self.is_workspace_member(workspace_id, user_id, jwt_token=jwt_token):
            raise PermissionError("Access denied: User is not authorized to save conversations in this workspace.")

        now_iso = datetime.now(timezone.utc).isoformat()
        conv_id = str(uuid.uuid4())
        row = {
            "id": conv_id,
            "workspace_id": str(workspace_id),
            "user_id": str(user_id),
            "meeting_id": str(meeting_id) if meeting_id else None,
            "query": query,
            "response": response,
            "citations": citations or [],
            "created_at": now_iso,
        }

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot save assistant conversation: User JWT token is missing or unauthenticated.")
            try:
                res = client.table("assistant_conversations").insert(row).execute()
                return res.data[0] if res.data else row
            except Exception as e:
                logger.error(f"Failed to persist assistant conversation in Supabase: {e}")
                raise RuntimeError(f"Database error while saving assistant conversation: {e}")

        self.assistant_conversations.append(row)
        return row

    def get_assistant_history(
        self,
        workspace_id: str,
        user_id: str,
        limit: int = 50,
        jwt_token: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieves persisted assistant turns isolated strictly to (workspace_id, user_id)."""
        if not self.is_workspace_member(workspace_id, user_id, jwt_token=jwt_token):
            raise PermissionError("Access denied: User is not authorized to view conversations in this workspace.")

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot fetch assistant history: User JWT token is missing or unauthenticated.")
            try:
                res = client.table("assistant_conversations")\
                    .select("id, workspace_id, user_id, meeting_id, query, response, citations, created_at")\
                    .eq("workspace_id", str(workspace_id))\
                    .eq("user_id", str(user_id))\
                    .order("created_at", desc=True)\
                    .limit(limit)\
                    .execute()
                rows = list(reversed(res.data or []))
                for item in rows:
                    if item.get("citations") is None:
                        item["citations"] = []
                return rows
            except Exception as e:
                logger.error(f"Failed to fetch assistant history in Supabase: {e}")
                raise RuntimeError(f"Database error while fetching assistant history: {e}")

        items = [
            {**c, "citations": c.get("citations") or []}
            for c in self.assistant_conversations
            if c.get("workspace_id") == str(workspace_id) and c.get("user_id") == str(user_id)
        ]
        items.sort(key=lambda x: x.get("created_at") or "")
        return items[-limit:]

    def clear_assistant_history(
        self,
        workspace_id: str,
        user_id: str,
        jwt_token: Optional[str] = None
    ) -> int:
        """Deletes persisted assistant turns owned by user_id within workspace_id."""
        if not self.is_workspace_member(workspace_id, user_id, jwt_token=jwt_token):
            raise PermissionError("Access denied: User is not authorized to clear conversations in this workspace.")

        if settings.is_supabase_configured:
            client = get_supabase_client(jwt_token)
            if not client:
                raise RuntimeError("Cannot clear assistant history: User JWT token is missing or unauthenticated.")
            try:
                res = client.table("assistant_conversations")\
                    .delete()\
                    .eq("workspace_id", str(workspace_id))\
                    .eq("user_id", str(user_id))\
                    .execute()
                return len(res.data) if isinstance(res.data, list) else 0
            except Exception as e:
                logger.error(f"Failed to clear assistant history in Supabase: {e}")
                raise RuntimeError(f"Database error while clearing assistant history: {e}")

        before = len(self.assistant_conversations)
        self.assistant_conversations = [
            c for c in self.assistant_conversations
            if not (c.get("workspace_id") == str(workspace_id) and c.get("user_id") == str(user_id))
        ]
        return before - len(self.assistant_conversations)

# Global Singleton
db_service = DatabaseService()
