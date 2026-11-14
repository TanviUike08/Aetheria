-- ==============================================================================
-- Cloud-Based Intelligent Meeting Analysis & Management System
-- Initial Migration: Schema, Indexes, Foreign Keys & Complete RLS Security
-- Migration Version: 20261114_initial_schema (Final Hardened Edition v14 - Universal Single-Workspace Scope Enforcement)
-- ==============================================================================

-- 1. Enable Required Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- -----------------------------------------------------------------------------
-- 2. TABLE DEFINITIONS
-- -----------------------------------------------------------------------------

-- User Profiles (Extends Supabase auth.users)
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    avatar_url TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Workspaces (Multi-tenancy grouping)
CREATE TABLE IF NOT EXISTS public.workspaces (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(255) UNIQUE NOT NULL,
    owner_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Workspace Members & Roles
CREATE TABLE IF NOT EXISTS public.workspace_members (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    workspace_id UUID NOT NULL REFERENCES public.workspaces(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    role VARCHAR(50) NOT NULL DEFAULT 'member' CHECK (role IN ('owner', 'admin', 'member', 'guest')),
    joined_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(workspace_id, user_id)
);

-- Meetings
CREATE TABLE IF NOT EXISTS public.meetings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    workspace_id UUID NOT NULL REFERENCES public.workspaces(id) ON DELETE CASCADE,
    created_by UUID NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    meeting_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    duration_seconds INTEGER DEFAULT 0,
    media_storage_path TEXT,
    media_filename VARCHAR(255),
    media_file_size BIGINT,
    media_mime_type VARCHAR(100),
    status VARCHAR(50) DEFAULT 'uploaded' 
        CHECK (status IN ('uploaded', 'processing', 'completed', 'failed')),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT uq_meetings_id_workspace UNIQUE (id, workspace_id)
);

-- Asynchronous Processing Jobs
CREATE TABLE IF NOT EXISTS public.processing_jobs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    meeting_id UUID NOT NULL REFERENCES public.meetings(id) ON DELETE CASCADE,
    current_stage VARCHAR(50) DEFAULT 'queued' 
        CHECK (current_stage IN ('queued', 'preprocessing', 'transcribing', 'chunking', 'nlp_extraction', 'linking', 'completed', 'failed')),
    progress_percent INTEGER DEFAULT 0 CHECK (progress_percent BETWEEN 0 AND 100),
    status_message TEXT DEFAULT 'Job queued for processing',
    error_details TEXT,
    started_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Meeting Participants
CREATE TABLE IF NOT EXISTS public.meeting_participants (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    meeting_id UUID NOT NULL REFERENCES public.meetings(id) ON DELETE CASCADE,
    user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    display_name VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    speaker_tag VARCHAR(50),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Transcript Segments
CREATE TABLE IF NOT EXISTS public.transcript_segments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    meeting_id UUID NOT NULL REFERENCES public.meetings(id) ON DELETE CASCADE,
    segment_index INTEGER NOT NULL,
    speaker_label VARCHAR(100) DEFAULT 'Speaker',
    start_time NUMERIC(10, 2) NOT NULL,
    end_time NUMERIC(10, 2) NOT NULL,
    text TEXT NOT NULL,
    confidence NUMERIC(5, 4) DEFAULT 1.0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT uq_transcript_segments_id_meeting UNIQUE (id, meeting_id)
);

-- Meeting Summaries & Topics
CREATE TABLE IF NOT EXISTS public.meeting_summaries (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    meeting_id UUID NOT NULL REFERENCES public.meetings(id) ON DELETE CASCADE UNIQUE,
    executive_summary TEXT NOT NULL,
    key_points JSONB DEFAULT '[]'::jsonb,
    topics JSONB DEFAULT '[]'::jsonb,
    keywords JSONB DEFAULT '[]'::jsonb,
    model_version VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Decisions (With Declarative Same-Meeting Evidence References)
CREATE TABLE IF NOT EXISTS public.decisions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    meeting_id UUID NOT NULL REFERENCES public.meetings(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    category VARCHAR(100) DEFAULT 'general',
    evidence_segment_id UUID,
    evidence_timestamp NUMERIC(10, 2),
    quote_text TEXT,
    status VARCHAR(50) DEFAULT 'active' CHECK (status IN ('active', 'amended', 'revoked', 'deprecated')),
    is_confirmed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT uq_decisions_id_meeting UNIQUE (id, meeting_id),
    CONSTRAINT fk_decisions_evidence_segment 
        FOREIGN KEY (evidence_segment_id, meeting_id) 
        REFERENCES public.transcript_segments(id, meeting_id) 
        ON DELETE SET NULL (evidence_segment_id)
);

-- Action Items / Tasks (With Declarative Same-Meeting Evidence References)
CREATE TABLE IF NOT EXISTS public.tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    meeting_id UUID NOT NULL REFERENCES public.meetings(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    assigned_to_name VARCHAR(255),
    assigned_to_user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    due_date DATE,
    priority VARCHAR(20) DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high', 'urgent')),
    status VARCHAR(30) DEFAULT 'pending' 
        CHECK (status IN ('pending', 'in_progress', 'completed', 'blocked', 'cancelled')),
    is_confirmed BOOLEAN DEFAULT FALSE,
    evidence_segment_id UUID,
    evidence_timestamp NUMERIC(10, 2),
    quote_text TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT fk_tasks_evidence_segment 
        FOREIGN KEY (evidence_segment_id, meeting_id) 
        REFERENCES public.transcript_segments(id, meeting_id) 
        ON DELETE SET NULL (evidence_segment_id)
);

-- Meeting Links (Cross-Meeting Decision Traceability Engine)
CREATE TABLE IF NOT EXISTS public.meeting_links (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    workspace_id UUID NOT NULL REFERENCES public.workspaces(id) ON DELETE CASCADE,
    source_meeting_id UUID NOT NULL,
    target_meeting_id UUID NOT NULL,
    source_decision_id UUID,
    target_decision_id UUID,
    relation_type VARCHAR(50) NOT NULL 
        CHECK (relation_type IN ('revisited', 'amended', 'superseded', 'confirmed', 'contradicted', 'related')),
    explanation TEXT NOT NULL,
    confidence NUMERIC(5, 4) DEFAULT 0.85,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT chk_meeting_links_distinct CHECK (source_meeting_id <> target_meeting_id),
    CONSTRAINT fk_links_source_meeting FOREIGN KEY (source_meeting_id, workspace_id)
        REFERENCES public.meetings(id, workspace_id) ON DELETE CASCADE,
    CONSTRAINT fk_links_target_meeting FOREIGN KEY (target_meeting_id, workspace_id)
        REFERENCES public.meetings(id, workspace_id) ON DELETE CASCADE,
    CONSTRAINT fk_links_source_decision FOREIGN KEY (source_decision_id, source_meeting_id)
        REFERENCES public.decisions(id, meeting_id) ON DELETE CASCADE,
    CONSTRAINT fk_links_target_decision FOREIGN KEY (target_decision_id, target_meeting_id)
        REFERENCES public.decisions(id, meeting_id) ON DELETE CASCADE
);

-- Assistant Conversations (RAG Q&A History)
CREATE TABLE IF NOT EXISTS public.assistant_conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    workspace_id UUID NOT NULL REFERENCES public.workspaces(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    meeting_id UUID,
    query TEXT NOT NULL,
    response TEXT NOT NULL,
    citations JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    FOREIGN KEY (meeting_id, workspace_id) REFERENCES public.meetings(id, workspace_id) ON DELETE CASCADE
);

-- -----------------------------------------------------------------------------
-- 3. PERFORMANCE & INTEGRITY INDEXES
-- -----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_members_user_workspace ON public.workspace_members(user_id, workspace_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_workspace_single_owner ON public.workspace_members(workspace_id) WHERE (role = 'owner');

CREATE INDEX IF NOT EXISTS idx_meetings_workspace ON public.meetings(workspace_id);
CREATE INDEX IF NOT EXISTS idx_meetings_status ON public.meetings(status);
CREATE INDEX IF NOT EXISTS idx_jobs_meeting ON public.processing_jobs(meeting_id);
CREATE INDEX IF NOT EXISTS idx_segments_meeting_time ON public.transcript_segments(meeting_id, start_time);
CREATE INDEX IF NOT EXISTS idx_tasks_meeting_status ON public.tasks(meeting_id, status);
CREATE INDEX IF NOT EXISTS idx_decisions_meeting ON public.decisions(meeting_id);
CREATE INDEX IF NOT EXISTS idx_links_workspace ON public.meeting_links(workspace_id);
CREATE INDEX IF NOT EXISTS idx_links_source_target ON public.meeting_links(source_meeting_id, target_meeting_id);
CREATE INDEX IF NOT EXISTS idx_assistant_workspace_user ON public.assistant_conversations(workspace_id, user_id);

-- -----------------------------------------------------------------------------
-- 4. HARDENED HELPER FUNCTIONS & TRIGGERS
-- -----------------------------------------------------------------------------

-- Safe UUID Casting Function (Prevents SQL query planner exception crashes)
CREATE OR REPLACE FUNCTION public.safe_cast_uuid(p_val pg_catalog.text)
RETURNS pg_catalog.uuid
LANGUAGE plpgsql
IMMUTABLE
PARALLEL SAFE
SET search_path = ''
AS $$
BEGIN
    RETURN p_val::pg_catalog.uuid;
EXCEPTION WHEN invalid_text_representation THEN
    RETURN NULL;
END;
$$;

-- Workspace Membership Verification Function
CREATE OR REPLACE FUNCTION public.is_workspace_member(
    p_workspace_id pg_catalog.uuid,
    p_required_roles pg_catalog.text[] DEFAULT NULL
)
RETURNS pg_catalog.bool
LANGUAGE sql
SECURITY DEFINER
STABLE
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1 
        FROM public.workspace_members wm
        WHERE wm.workspace_id = p_workspace_id
          AND wm.user_id = auth.uid()
          AND (p_required_roles IS NULL OR wm.role = ANY(p_required_roles))
    );
$$;

-- Dedicated Ownership Helper (Bypasses workspaces RLS during initial member insert)
CREATE OR REPLACE FUNCTION public.is_workspace_owner(p_workspace_id pg_catalog.uuid)
RETURNS pg_catalog.bool
LANGUAGE sql
SECURITY DEFINER
STABLE
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.workspaces w
        WHERE w.id = p_workspace_id
          AND w.owner_id = auth.uid()
    );
$$;

-- Atomic Workspace Creation Function (Eliminates PostgREST Multi-Request Tx Deadlock)
CREATE OR REPLACE FUNCTION public.create_workspace_with_owner(
    p_name pg_catalog.text,
    p_slug pg_catalog.text
)
RETURNS public.workspaces
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_new_workspace public.workspaces;
    v_caller_id pg_catalog.uuid;
BEGIN
    v_caller_id := auth.uid();
    IF v_caller_id IS NULL THEN
        RAISE EXCEPTION 'Unauthenticated: User must be signed in to create a workspace';
    END IF;

    INSERT INTO public.workspaces (name, slug, owner_id)
    VALUES (p_name, p_slug, v_caller_id)
    RETURNING * INTO v_new_workspace;

    INSERT INTO public.workspace_members (workspace_id, user_id, role)
    VALUES (v_new_workspace.id, v_caller_id, 'owner');

    RETURN v_new_workspace;
END;
$$;

-- Atomic Ownership Transfer Function (With Strict Row Locking & Affected-Row Verification)
CREATE OR REPLACE FUNCTION public.transfer_workspace_ownership(
    p_workspace_id pg_catalog.uuid,
    p_new_owner_id pg_catalog.uuid
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_current_owner_id pg_catalog.uuid;
    v_current_owner_role pg_catalog.text;
    v_target_user_role pg_catalog.text;
    v_rows_affected pg_catalog.int4;
BEGIN
    -- 1. Lock workspace row
    SELECT w.owner_id INTO v_current_owner_id
    FROM public.workspaces w
    WHERE w.id = p_workspace_id
    FOR UPDATE;

    IF v_current_owner_id IS NULL THEN
        RAISE EXCEPTION 'Workspace not found';
    END IF;

    -- 2. Verify caller is current owner
    IF v_current_owner_id <> auth.uid() THEN
        RAISE EXCEPTION 'Only the current workspace owner can transfer ownership';
    END IF;

    IF p_new_owner_id = v_current_owner_id THEN
        RETURN;
    END IF;

    -- 3. Lock both membership records in deterministic order (by user_id) to prevent deadlocks
    PERFORM 1
    FROM public.workspace_members wm
    WHERE wm.workspace_id = p_workspace_id
      AND wm.user_id IN (v_current_owner_id, p_new_owner_id)
    ORDER BY wm.user_id
    FOR UPDATE;

    -- 4. Verify roles of locked rows
    SELECT wm.role INTO v_current_owner_role
    FROM public.workspace_members wm
    WHERE wm.workspace_id = p_workspace_id AND wm.user_id = v_current_owner_id;

    IF v_current_owner_role IS NULL OR v_current_owner_role <> 'owner' THEN
        RAISE EXCEPTION 'Current owner has no valid owner membership record';
    END IF;

    SELECT wm.role INTO v_target_user_role
    FROM public.workspace_members wm
    WHERE wm.workspace_id = p_workspace_id AND wm.user_id = p_new_owner_id;

    IF v_target_user_role IS NULL THEN
        RAISE EXCEPTION 'New owner must be an existing active workspace member';
    END IF;

    -- 5. Demote former owner to admin (owner count becomes 0, preserving unique index)
    UPDATE public.workspace_members
    SET role = 'admin'
    WHERE workspace_id = p_workspace_id AND user_id = v_current_owner_id;

    GET DIAGNOSTICS v_rows_affected = ROW_COUNT;
    IF v_rows_affected <> 1 THEN
        RAISE EXCEPTION 'Demoting former owner failed (expected 1 row, affected %)', v_rows_affected;
    END IF;

    -- 6. Promote new owner to owner (owner count becomes 1)
    UPDATE public.workspace_members
    SET role = 'owner'
    WHERE workspace_id = p_workspace_id AND user_id = p_new_owner_id;

    GET DIAGNOSTICS v_rows_affected = ROW_COUNT;
    IF v_rows_affected <> 1 THEN
        RAISE EXCEPTION 'Promoting new owner failed (expected 1 row, affected %)', v_rows_affected;
    END IF;

    -- 7. Update workspace owner_id
    UPDATE public.workspaces
    SET owner_id = p_new_owner_id, updated_at = pg_catalog.now()
    WHERE id = p_workspace_id;

    GET DIAGNOSTICS v_rows_affected = ROW_COUNT;
    IF v_rows_affected <> 1 THEN
        RAISE EXCEPTION 'Updating workspace owner_id failed (expected 1 row, affected %)', v_rows_affected;
    END IF;
END;
$$;

-- Secure Workspace Member Role Update RPC (Deadlock-Free with Upfront Workspace Locking)
CREATE OR REPLACE FUNCTION public.update_workspace_member_role(
    p_workspace_id pg_catalog.uuid,
    p_target_user_id pg_catalog.uuid,
    p_new_role pg_catalog.text
)
RETURNS public.workspace_members
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_caller_id pg_catalog.uuid;
    v_ws_owner_id pg_catalog.uuid;
    v_caller_role pg_catalog.text;
    v_target_current_role pg_catalog.text;
    v_updated_member public.workspace_members;
BEGIN
    -- 1. Validate caller authentication
    v_caller_id := auth.uid();
    IF v_caller_id IS NULL THEN
        RAISE EXCEPTION 'Unauthenticated: User must be signed in to update member roles';
    END IF;

    -- 2. Validate requested new role (ownership cannot be assigned via this RPC)
    IF p_new_role NOT IN ('admin', 'member', 'guest') THEN
        IF p_new_role = 'owner' THEN
            RAISE EXCEPTION 'Ownership cannot be assigned via role update. Use transfer_workspace_ownership instead.';
        ELSE
            RAISE EXCEPTION 'Invalid role: %. Role must be one of: admin, member, guest', p_new_role;
        END IF;
    END IF;

    -- 3. Acquire NO KEY UPDATE lock on parent workspace FIRST to serialize with concurrent operations
    SELECT w.owner_id INTO v_ws_owner_id
    FROM public.workspaces w
    WHERE w.id = p_workspace_id
    FOR NO KEY UPDATE;

    IF v_ws_owner_id IS NULL THEN
        RAISE EXCEPTION 'Workspace % not found', p_workspace_id;
    END IF;

    -- 4. Verify caller's membership and administrative role
    SELECT wm.role INTO v_caller_role
    FROM public.workspace_members wm
    WHERE wm.workspace_id = p_workspace_id AND wm.user_id = v_caller_id;

    IF v_caller_role IS NULL THEN
        RAISE EXCEPTION 'Access denied: Caller is not a member of workspace %', p_workspace_id;
    END IF;

    IF v_caller_role NOT IN ('owner', 'admin') THEN
        RAISE EXCEPTION 'Access denied: Only workspace owners and admins can update member roles';
    END IF;

    -- 5. Lock and inspect target member record
    SELECT wm.role INTO v_target_current_role
    FROM public.workspace_members wm
    WHERE wm.workspace_id = p_workspace_id AND wm.user_id = p_target_user_id
    FOR UPDATE;

    IF v_target_current_role IS NULL THEN
        RAISE EXCEPTION 'Target user % is not a member of workspace %', p_target_user_id, p_workspace_id;
    END IF;

    -- 6. Enforce Owner Protection: The owner cannot be changed or demoted via this RPC
    IF v_target_current_role = 'owner' OR p_target_user_id = v_ws_owner_id THEN
        RAISE EXCEPTION 'Security Policy Violation: The workspace owner role cannot be changed or demoted. Use transfer_workspace_ownership instead.';
    END IF;

    -- 7. Enforce Admin Boundaries: Admins can only modify roles of members and guests and cannot assign the admin role
    IF v_caller_role = 'admin' AND (v_target_current_role NOT IN ('member', 'guest') OR p_new_role NOT IN ('member', 'guest')) THEN
        RAISE EXCEPTION 'Access denied: Workspace admins can only modify roles of members and guests and cannot assign the admin role';
    END IF;

    -- 8. Execute role update
    UPDATE public.workspace_members
    SET role = p_new_role
    WHERE workspace_id = p_workspace_id AND user_id = p_target_user_id
    RETURNING * INTO v_updated_member;

    RETURN v_updated_member;
END;
$$;

-- Secure Workspace Member Removal RPC (Deadlock-Free with Upfront Workspace Locking)
CREATE OR REPLACE FUNCTION public.remove_workspace_member(
    p_workspace_id pg_catalog.uuid,
    p_target_user_id pg_catalog.uuid
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_caller_id pg_catalog.uuid;
    v_ws_owner_id pg_catalog.uuid;
    v_caller_role pg_catalog.text;
    v_target_role pg_catalog.text;
    v_rows_affected pg_catalog.int4;
BEGIN
    -- 1. Validate caller authentication
    v_caller_id := auth.uid();
    IF v_caller_id IS NULL THEN
        RAISE EXCEPTION 'Unauthenticated: User must be signed in to remove a workspace member';
    END IF;

    -- 2. Acquire NO KEY UPDATE lock on parent workspace FIRST to serialize with concurrent operations
    SELECT w.owner_id INTO v_ws_owner_id
    FROM public.workspaces w
    WHERE w.id = p_workspace_id
    FOR NO KEY UPDATE;

    IF v_ws_owner_id IS NULL THEN
        RAISE EXCEPTION 'Workspace % not found', p_workspace_id;
    END IF;

    -- 3. Lock and inspect target member record
    SELECT wm.role INTO v_target_role
    FROM public.workspace_members wm
    WHERE wm.workspace_id = p_workspace_id AND wm.user_id = p_target_user_id
    FOR UPDATE;

    IF v_target_role IS NULL THEN
        RAISE EXCEPTION 'Target user % is not a member of workspace %', p_target_user_id, p_workspace_id;
    END IF;

    -- 4. Enforce Owner Protection: The workspace owner cannot be removed
    IF v_target_role = 'owner' OR p_target_user_id = v_ws_owner_id THEN
        RAISE EXCEPTION 'Security Policy Violation: The workspace owner cannot be removed. Transfer ownership or delete the workspace instead.';
    END IF;

    -- 5. Validate Caller Permissions (Self-Removal, Owner, or Admin)
    IF v_caller_id <> p_target_user_id THEN
        SELECT wm.role INTO v_caller_role
        FROM public.workspace_members wm
        WHERE wm.workspace_id = p_workspace_id AND wm.user_id = v_caller_id;

        IF v_caller_role IS NULL THEN
            RAISE EXCEPTION 'Access denied: Caller is not a member of workspace %', p_workspace_id;
        END IF;

        IF v_caller_role = 'owner' THEN
            -- Owner can remove any non-owner member
            NULL;
        ELSIF v_caller_role = 'admin' THEN
            -- Admin can only remove members and guests (cannot remove another admin or owner)
            IF v_target_role NOT IN ('member', 'guest') THEN
                RAISE EXCEPTION 'Access denied: Workspace admins can only remove members and guests';
            END IF;
        ELSE
            RAISE EXCEPTION 'Access denied: Only workspace owners, admins, or the user themselves can remove a membership';
        END IF;
    END IF;

    -- 6. Execute member deletion
    DELETE FROM public.workspace_members
    WHERE workspace_id = p_workspace_id AND user_id = p_target_user_id;

    GET DIAGNOSTICS v_rows_affected = ROW_COUNT;
    IF v_rows_affected <> 1 THEN
        RAISE EXCEPTION 'Failed to remove member (expected 1 row, affected %)', v_rows_affected;
    END IF;
END;
$$;

-- Secure Workspace Member Creation / Invitation RPC (Deadlock-Free with Upfront Workspace Locking)
CREATE OR REPLACE FUNCTION public.add_workspace_member(
    p_workspace_id pg_catalog.uuid,
    p_user_id pg_catalog.uuid,
    p_role pg_catalog.text DEFAULT 'member'
)
RETURNS public.workspace_members
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_caller_id pg_catalog.uuid;
    v_ws_owner_id pg_catalog.uuid;
    v_caller_role pg_catalog.text;
    v_new_member public.workspace_members;
BEGIN
    -- 1. Validate caller authentication
    v_caller_id := auth.uid();
    IF v_caller_id IS NULL THEN
        RAISE EXCEPTION 'Unauthenticated: User must be signed in to add or invite a workspace member';
    END IF;

    -- 2. Validate requested role
    IF p_role NOT IN ('admin', 'member', 'guest') THEN
        IF p_role = 'owner' THEN
            RAISE EXCEPTION 'Ownership cannot be assigned via member creation. Use create_workspace_with_owner or transfer_workspace_ownership.';
        ELSE
            RAISE EXCEPTION 'Invalid role: %. Role must be one of: admin, member, guest', p_role;
        END IF;
    END IF;

    -- 3. Acquire NO KEY UPDATE lock on parent workspace FIRST to serialize with concurrent operations
    SELECT w.owner_id INTO v_ws_owner_id
    FROM public.workspaces w
    WHERE w.id = p_workspace_id
    FOR NO KEY UPDATE;

    IF v_ws_owner_id IS NULL THEN
        RAISE EXCEPTION 'Workspace % not found', p_workspace_id;
    END IF;

    -- 4. Verify caller's membership and permissions in this workspace
    SELECT wm.role INTO v_caller_role
    FROM public.workspace_members wm
    WHERE wm.workspace_id = p_workspace_id AND wm.user_id = v_caller_id;

    IF v_caller_role IS NULL THEN
        RAISE EXCEPTION 'Access denied: Caller is not a member of workspace %', p_workspace_id;
    END IF;

    -- Rule 1: Only the workspace owner can create or assign another admin
    IF p_role = 'admin' THEN
        IF v_caller_role <> 'owner' THEN
            RAISE EXCEPTION 'Access denied: Only the workspace owner can create or assign another admin';
        END IF;
    -- Rule 2: Owners and admins can invite users with member or guest role
    ELSIF p_role IN ('member', 'guest') THEN
        IF v_caller_role NOT IN ('owner', 'admin') THEN
            RAISE EXCEPTION 'Access denied: Only workspace owners and admins can invite new members';
        END IF;
    ELSE
        RAISE EXCEPTION 'Access denied: Only workspace owners and admins can invite new members';
    END IF;

    -- 5. Verify target user exists in profiles
    IF NOT EXISTS (SELECT 1 FROM public.profiles WHERE id = p_user_id) THEN
        RAISE EXCEPTION 'User % not found in profiles', p_user_id;
    END IF;

    -- 6. Check if user is already a member
    IF EXISTS (
        SELECT 1 FROM public.workspace_members wm
        WHERE wm.workspace_id = p_workspace_id AND wm.user_id = p_user_id
    ) THEN
        RAISE EXCEPTION 'User % is already a member of workspace %', p_user_id, p_workspace_id;
    END IF;

    -- 7. Insert member record
    INSERT INTO public.workspace_members (workspace_id, user_id, role)
    VALUES (p_workspace_id, p_user_id, p_role)
    RETURNING * INTO v_new_member;

    RETURN v_new_member;
END;
$$;

-- Internal Helper: Validate Single Workspace Owner Consistency with Mutual Exclusion Lock
CREATE OR REPLACE FUNCTION public.check_single_workspace_owner(p_ws_id pg_catalog.uuid)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_ws_owner_id pg_catalog.uuid;
    v_member_owner_id pg_catalog.uuid;
BEGIN
    -- Acquire NO KEY UPDATE lock on workspace to strictly serialize concurrent write transactions
    SELECT w.owner_id INTO v_ws_owner_id
    FROM public.workspaces w
    WHERE w.id = p_ws_id
    FOR NO KEY UPDATE;

    IF v_ws_owner_id IS NULL THEN
        RETURN; -- Workspace deleted in same transaction
    END IF;

    -- Use SELECT INTO STRICT to eliminate MIN(uuid) and guarantee exact scalar match
    BEGIN
        SELECT wm.user_id INTO STRICT v_member_owner_id
        FROM public.workspace_members wm
        WHERE wm.workspace_id = p_ws_id AND wm.role = 'owner';
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            RAISE EXCEPTION 'Consistency Error: Workspace % has no owner membership record (expected 1)', p_ws_id;
        WHEN TOO_MANY_ROWS THEN
            RAISE EXCEPTION 'Consistency Error: Workspace % has multiple owner membership records (expected 1)', p_ws_id;
    END;

    IF v_member_owner_id <> v_ws_owner_id THEN
        RAISE EXCEPTION 'Consistency Error: Workspace % owner_id (%) does not match owner membership user_id (%)',
            p_ws_id, v_ws_owner_id, v_member_owner_id;
    END IF;
END;
$$;

-- Trigger Function: Enforce Dual-Directional Workspace Owner Integrity
CREATE OR REPLACE FUNCTION public.verify_workspace_owner_consistency()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF TG_TABLE_NAME = 'workspaces' THEN
        IF TG_OP <> 'DELETE' THEN
            PERFORM public.check_single_workspace_owner(NEW.id);
        END IF;
    ELSE
        -- workspace_members table event:
        IF TG_OP = 'DELETE' THEN
            PERFORM public.check_single_workspace_owner(OLD.workspace_id);
        ELSIF TG_OP = 'INSERT' THEN
            PERFORM public.check_single_workspace_owner(NEW.workspace_id);
        ELSIF TG_OP = 'UPDATE' THEN
            PERFORM public.check_single_workspace_owner(NEW.workspace_id);
            -- Inspect OLD.workspace_id if membership row was moved to another workspace
            IF OLD.workspace_id IS DISTINCT FROM NEW.workspace_id THEN
                PERFORM public.check_single_workspace_owner(OLD.workspace_id);
            END IF;
        END IF;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_verify_workspace_owner ON public.workspaces;
CREATE CONSTRAINT TRIGGER trg_verify_workspace_owner
    AFTER INSERT OR UPDATE OF owner_id ON public.workspaces
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION public.verify_workspace_owner_consistency();

DROP TRIGGER IF EXISTS trg_verify_member_owner ON public.workspace_members;
CREATE CONSTRAINT TRIGGER trg_verify_member_owner
    AFTER INSERT OR UPDATE OR DELETE ON public.workspace_members
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION public.verify_workspace_owner_consistency();

-- Statement-level Concurrency Guard Initialization Function
CREATE OR REPLACE FUNCTION public.init_workspace_member_mutation_statement()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    PERFORM pg_catalog.set_config('public.statement_active_workspace_id', '', true);
    RETURN NULL;
END;
$$;

-- Statement-level Concurrency Guard Cleanup Function
CREATE OR REPLACE FUNCTION public.cleanup_workspace_member_mutation_statement()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    PERFORM pg_catalog.set_config('public.statement_active_workspace_id', '', true);
    RETURN NULL;
END;
$$;

-- Upfront Parent-Workspace Locking & Single-Workspace Concurrency Enforcement Function
CREATE OR REPLACE FUNCTION public.lock_parent_workspace_before_member_change()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_target_ws_id pg_catalog.uuid;
    v_first_ws_id pg_catalog.uuid;
    v_second_ws_id pg_catalog.uuid;
    v_active_ws_str pg_catalog.text;
    v_active_ws_id pg_catalog.uuid;
BEGIN
    -- 1. Identify Target Workspace for the current row
    IF TG_OP = 'INSERT' THEN
        IF NEW.workspace_id IS NULL THEN
            RAISE EXCEPTION 'Foreign Key Error: workspace_id cannot be null';
        END IF;
        v_target_ws_id := NEW.workspace_id;

    ELSIF TG_OP = 'DELETE' THEN
        IF OLD.workspace_id IS NULL THEN
            RETURN OLD;
        END IF;
        v_target_ws_id := OLD.workspace_id;

    ELSIF TG_OP = 'UPDATE' THEN
        IF OLD.workspace_id IS NOT DISTINCT FROM NEW.workspace_id THEN
            IF NEW.workspace_id IS NULL THEN
                RAISE EXCEPTION 'Foreign Key Error: workspace_id cannot be null';
            END IF;
            v_target_ws_id := NEW.workspace_id;
        ELSE
            -- Cross-workspace row movement (explicitly touches two workspaces for one row)
            IF OLD.workspace_id IS NULL OR NEW.workspace_id IS NULL THEN
                RAISE EXCEPTION 'Foreign Key Error: workspace_id cannot be null';
            END IF;

            -- Check if another workspace mutation already occurred in this statement
            v_active_ws_str := pg_catalog.current_setting('public.statement_active_workspace_id', true);
            IF v_active_ws_str IS NOT NULL AND v_active_ws_str <> '' THEN
                RAISE EXCEPTION 'Security Policy Violation: Cross-workspace row movement cannot be combined with bulk membership mutations in the same statement.';
            END IF;

            -- Acquire locks in strictly deterministic UUID order to prevent deadlocks
            IF OLD.workspace_id < NEW.workspace_id THEN
                v_first_ws_id := OLD.workspace_id;
                v_second_ws_id := NEW.workspace_id;
            ELSE
                v_first_ws_id := NEW.workspace_id;
                v_second_ws_id := OLD.workspace_id;
            END IF;

            -- Lock first workspace in deterministic order
            PERFORM 1 FROM public.workspaces w WHERE w.id = v_first_ws_id FOR NO KEY UPDATE;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'Foreign Key Error: Workspace % does not exist', v_first_ws_id;
            END IF;

            -- Lock second workspace in deterministic order
            PERFORM 1 FROM public.workspaces w WHERE w.id = v_second_ws_id FOR NO KEY UPDATE;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'Foreign Key Error: Workspace % does not exist', v_second_ws_id;
            END IF;

            -- Mark cross-workspace movement active for this statement
            PERFORM pg_catalog.set_config('public.statement_active_workspace_id', 'cross_workspace_movement', true);
            RETURN NEW;
        END IF;
    END IF;

    -- 2. Universal Single-Workspace Scoping Enforcement (All Caller Roles)
    -- Crucial Deadlock Defense: Check statement workspace context BEFORE requesting a lock on v_target_ws_id.
    -- If a transaction attempts a cross-workspace bulk mutation (e.g. Tx1: wsA -> wsB; Tx2: wsB -> wsA),
    -- evaluating statement scope FIRST ensures that on row 2, each transaction immediately raises an exception
    -- and aborts WITHOUT requesting a lock on the other workspace, preventing cyclic wait states.
    -- In v14, this restriction applies UNIVERSALLY to all roles (authenticated, service_role, and superuser).
    --
    -- Operational Limitation Note:
    -- In PostgreSQL, row-level locks on target tuples (in ExecUpdate / ExecDelete) are acquired by the engine
    -- BEFORE BEFORE-ROW triggers fire. While authenticated users have direct DML completely revoked
    -- (routing exclusively through single-workspace RPCs), privileged callers (service_role, superuser)
    -- executing direct multi-row UPDATE/DELETE statements across multiple workspaces concurrently could
    -- still experience engine-level tuple lock wait cycles if statements touch rows in opposing orders.
    -- Universal single-workspace scoping guarantees that any statement attempting to span multiple workspaces
    -- is aborted on the second workspace row, but operational maintenance scripts should strictly scope DML
    -- to one workspace per statement or execute sequentially to avoid unconstrained engine tuple contention.
    v_active_ws_str := pg_catalog.current_setting('public.statement_active_workspace_id', true);

    IF v_active_ws_str IS NOT NULL AND v_active_ws_str <> '' THEN
        IF v_active_ws_str = 'cross_workspace_movement' THEN
            RAISE EXCEPTION 'Security Policy Violation: Cannot mutate additional membership rows in a statement moving a row across workspaces.';
        END IF;

        v_active_ws_id := public.safe_cast_uuid(v_active_ws_str);
        IF v_active_ws_id IS DISTINCT FROM v_target_ws_id THEN
            RAISE EXCEPTION 'Security Policy Violation: Cross-workspace bulk membership mutations in a single statement are prohibited. Statement locked workspace % but attempted mutation on workspace %', 
                v_active_ws_id, v_target_ws_id;
        END IF;
    END IF;

    -- 3. UNCONDITIONAL Database-Enforced Upfront Parent Workspace Lock
    -- Robust Strategy: NEVER rely on a custom GUC or client-controlled state as proof that
    -- a workspace lock has already been acquired.
    -- In PostgreSQL, row-level locks are strictly reentrant within the current transaction.
    -- Acquiring FOR NO KEY UPDATE on v_target_ws_id directly verifies the tuple lock in the
    -- database lock manager, preventing any GUC tampering, CTE spoofing, or skip-lock bypass.
    PERFORM 1
    FROM public.workspaces w
    WHERE w.id = v_target_ws_id
    FOR NO KEY UPDATE;

    IF NOT FOUND AND TG_OP <> 'DELETE' THEN
        RAISE EXCEPTION 'Foreign Key Error: Workspace % does not exist', v_target_ws_id;
    END IF;

    -- Record active workspace ID on first row of this statement
    IF v_active_ws_str IS NULL OR v_active_ws_str = '' THEN
        PERFORM pg_catalog.set_config('public.statement_active_workspace_id', v_target_ws_id::pg_catalog.text, true);
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    ELSE
        RETURN NEW;
    END IF;
END;
$$;

DROP TRIGGER IF EXISTS trg_init_workspace_member_mutation ON public.workspace_members;
CREATE TRIGGER trg_init_workspace_member_mutation
    BEFORE INSERT OR UPDATE OR DELETE ON public.workspace_members
    FOR EACH STATEMENT EXECUTE FUNCTION public.init_workspace_member_mutation_statement();

DROP TRIGGER IF EXISTS trg_cleanup_workspace_member_mutation ON public.workspace_members;
CREATE TRIGGER trg_cleanup_workspace_member_mutation
    AFTER INSERT OR UPDATE OR DELETE ON public.workspace_members
    FOR EACH STATEMENT EXECUTE FUNCTION public.cleanup_workspace_member_mutation_statement();

DROP TRIGGER IF EXISTS trg_lock_workspace_before_member_change ON public.workspace_members;
CREATE TRIGGER trg_lock_workspace_before_member_change
    BEFORE INSERT OR UPDATE OR DELETE ON public.workspace_members
    FOR EACH ROW EXECUTE FUNCTION public.lock_parent_workspace_before_member_change();

-- Auto-create profile on auth.user signup
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    INSERT INTO public.profiles (id, email, full_name, avatar_url)
    VALUES (
        NEW.id,
        NEW.email,
        COALESCE(NEW.raw_user_meta_data->>'full_name', split_part(NEW.email, '@', 1)),
        COALESCE(NEW.raw_user_meta_data->>'avatar_url', '')
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- -----------------------------------------------------------------------------
-- 5. ROW LEVEL SECURITY (RLS) POLICIES
-- -----------------------------------------------------------------------------

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.meetings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.processing_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.meeting_participants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.transcript_segments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.meeting_summaries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.decisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.meeting_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.assistant_conversations ENABLE ROW LEVEL SECURITY;

-- Clean existing policies for idempotency
DROP POLICY IF EXISTS "Profiles: viewable by self and workspace co-members" ON public.profiles;
DROP POLICY IF EXISTS "Profiles: update own profile" ON public.profiles;
DROP POLICY IF EXISTS "Profiles: insert own profile" ON public.profiles;

DROP POLICY IF EXISTS "Workspaces: viewable by active members" ON public.workspaces;
DROP POLICY IF EXISTS "Workspaces: insert by authenticated users" ON public.workspaces;
DROP POLICY IF EXISTS "Workspaces: update by owner or admin" ON public.workspaces;
DROP POLICY IF EXISTS "Workspaces: delete only by owner" ON public.workspaces;

DROP POLICY IF EXISTS "Members: viewable by members of same workspace" ON public.workspace_members;
DROP POLICY IF EXISTS "Members: insert by owner, admin, or self-creator" ON public.workspace_members;
DROP POLICY IF EXISTS "Members: update by owner or admin" ON public.workspace_members;
DROP POLICY IF EXISTS "Members: delete by owner/admin or self" ON public.workspace_members;

DROP POLICY IF EXISTS "Meetings: viewable by workspace members" ON public.meetings;
DROP POLICY IF EXISTS "Meetings: insert by workspace members" ON public.meetings;
DROP POLICY IF EXISTS "Meetings: update by creator or workspace admin" ON public.meetings;
DROP POLICY IF EXISTS "Meetings: delete by creator or workspace admin" ON public.meetings;

DROP POLICY IF EXISTS "Jobs: viewable by meeting workspace members" ON public.processing_jobs;
DROP POLICY IF EXISTS "Jobs: insert and update by meeting creator or admin" ON public.processing_jobs;

DROP POLICY IF EXISTS "Participants: viewable by workspace members" ON public.meeting_participants;
DROP POLICY IF EXISTS "Participants: insert/update/delete by meeting creator or admin" ON public.meeting_participants;

DROP POLICY IF EXISTS "Transcript: viewable by workspace members" ON public.transcript_segments;
DROP POLICY IF EXISTS "Transcript: insert/update/delete by authorized members" ON public.transcript_segments;

DROP POLICY IF EXISTS "Summaries: viewable by workspace members" ON public.meeting_summaries;
DROP POLICY IF EXISTS "Summaries: insert/update/delete by authorized members" ON public.meeting_summaries;

DROP POLICY IF EXISTS "Decisions: viewable by workspace members" ON public.decisions;
DROP POLICY IF EXISTS "Decisions: insert by workspace members" ON public.decisions;
DROP POLICY IF EXISTS "Decisions: update by workspace members" ON public.decisions;
DROP POLICY IF EXISTS "Decisions: delete by creator or admin" ON public.decisions;

DROP POLICY IF EXISTS "Tasks: viewable by workspace members" ON public.tasks;
DROP POLICY IF EXISTS "Tasks: insert by workspace members" ON public.tasks;
DROP POLICY IF EXISTS "Tasks: update by workspace members" ON public.tasks;
DROP POLICY IF EXISTS "Tasks: delete by creator or admin" ON public.tasks;

DROP POLICY IF EXISTS "MeetingLinks: viewable by workspace members" ON public.meeting_links;
DROP POLICY IF EXISTS "MeetingLinks: insert/update/delete by workspace members" ON public.meeting_links;

DROP POLICY IF EXISTS "Assistant: viewable only by conversation owner" ON public.assistant_conversations;
DROP POLICY IF EXISTS "Assistant: insert own queries" ON public.assistant_conversations;
DROP POLICY IF EXISTS "Assistant: delete own queries" ON public.assistant_conversations;

-- --- Table Policies Implementation ---

-- 1. PROFILES
CREATE POLICY "Profiles: viewable by self and workspace co-members"
    ON public.profiles FOR SELECT
    USING (
        id = auth.uid() OR
        EXISTS (
            SELECT 1 FROM public.workspace_members wm_self
            JOIN public.workspace_members wm_target ON wm_self.workspace_id = wm_target.workspace_id
            WHERE wm_self.user_id = auth.uid() AND wm_target.user_id = public.profiles.id
        )
    );

CREATE POLICY "Profiles: insert own profile"
    ON public.profiles FOR INSERT
    WITH CHECK (id = auth.uid());

CREATE POLICY "Profiles: update own profile"
    ON public.profiles FOR UPDATE
    USING (id = auth.uid())
    WITH CHECK (id = auth.uid());

-- 2. WORKSPACES
CREATE POLICY "Workspaces: viewable by active members"
    ON public.workspaces FOR SELECT
    USING (
        owner_id = auth.uid() OR
        public.is_workspace_member(id)
    );

CREATE POLICY "Workspaces: insert by authenticated users"
    ON public.workspaces FOR INSERT
    WITH CHECK (auth.uid() IS NOT NULL AND owner_id = auth.uid());

CREATE POLICY "Workspaces: update by owner or admin"
    ON public.workspaces FOR UPDATE
    USING (public.is_workspace_member(id, ARRAY['owner', 'admin']))
    WITH CHECK (public.is_workspace_member(id, ARRAY['owner', 'admin']));

CREATE POLICY "Workspaces: delete only by owner"
    ON public.workspaces FOR DELETE
    USING (owner_id = auth.uid());

-- 3. WORKSPACE MEMBERS
CREATE POLICY "Members: viewable by members of same workspace"
    ON public.workspace_members FOR SELECT
    USING (public.is_workspace_member(workspace_id));

CREATE POLICY "Members: insert by owner, admin, or self-creator"
    ON public.workspace_members FOR INSERT
    WITH CHECK (
        (
            -- 1. Legitimate creator inserting initial owner membership
            role = 'owner' AND
            user_id = auth.uid() AND
            public.is_workspace_owner(workspace_id)
        )
        OR
        (
            -- 2. Only the workspace owner can create or assign another admin
            role = 'admin' AND
            public.is_workspace_member(workspace_id, ARRAY['owner'])
        )
        OR
        (
            -- 3. Owners and admins can invite users with the member or guest role
            role IN ('member', 'guest') AND
            public.is_workspace_member(workspace_id, ARRAY['owner', 'admin'])
        )
    );

CREATE POLICY "Members: update by owner or admin"
    ON public.workspace_members FOR UPDATE
    USING (
        role <> 'owner' AND
        (
            public.is_workspace_member(workspace_id, ARRAY['owner']) OR
            (public.is_workspace_member(workspace_id, ARRAY['admin']) AND role IN ('member', 'guest'))
        )
    )
    WITH CHECK (
        role <> 'owner' AND
        (
            public.is_workspace_member(workspace_id, ARRAY['owner']) OR
            (public.is_workspace_member(workspace_id, ARRAY['admin']) AND role IN ('member', 'guest'))
        )
    );

CREATE POLICY "Members: delete by owner/admin or self"
    ON public.workspace_members FOR DELETE
    USING (
        role <> 'owner' AND
        (
            user_id = auth.uid() OR 
            public.is_workspace_member(workspace_id, ARRAY['owner']) OR
            (public.is_workspace_member(workspace_id, ARRAY['admin']) AND role IN ('member', 'guest'))
        )
    );

-- 4. MEETINGS
CREATE POLICY "Meetings: viewable by workspace members"
    ON public.meetings FOR SELECT
    USING (public.is_workspace_member(workspace_id));

CREATE POLICY "Meetings: insert by workspace members"
    ON public.meetings FOR INSERT
    WITH CHECK (
        public.is_workspace_member(workspace_id, ARRAY['owner', 'admin', 'member']) AND
        created_by = auth.uid()
    );

CREATE POLICY "Meetings: update by creator or workspace admin"
    ON public.meetings FOR UPDATE
    USING (
        created_by = auth.uid() OR 
        public.is_workspace_member(workspace_id, ARRAY['owner', 'admin'])
    )
    WITH CHECK (
        (created_by = auth.uid() OR public.is_workspace_member(workspace_id, ARRAY['owner', 'admin'])) AND
        public.is_workspace_member(workspace_id, ARRAY['owner', 'admin', 'member'])
    );

CREATE POLICY "Meetings: delete by creator or workspace admin"
    ON public.meetings FOR DELETE
    USING (
        created_by = auth.uid() OR 
        public.is_workspace_member(workspace_id, ARRAY['owner', 'admin'])
    );

-- 5. PROCESSING JOBS
CREATE POLICY "Jobs: viewable by meeting workspace members"
    ON public.processing_jobs FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = processing_jobs.meeting_id AND public.is_workspace_member(m.workspace_id)
    ));

CREATE POLICY "Jobs: insert and update by meeting creator or admin"
    ON public.processing_jobs FOR ALL
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = processing_jobs.meeting_id AND (
            m.created_by = auth.uid() OR 
            public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin'])
        )
    ));

-- 6. MEETING PARTICIPANTS
CREATE POLICY "Participants: viewable by workspace members"
    ON public.meeting_participants FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = meeting_participants.meeting_id AND public.is_workspace_member(m.workspace_id)
    ));

CREATE POLICY "Participants: insert/update/delete by meeting creator or admin"
    ON public.meeting_participants FOR ALL
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = meeting_participants.meeting_id AND (
            m.created_by = auth.uid() OR 
            public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin'])
        )
    ));

-- 7. TRANSCRIPT SEGMENTS
CREATE POLICY "Transcript: viewable by workspace members"
    ON public.transcript_segments FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = transcript_segments.meeting_id AND public.is_workspace_member(m.workspace_id)
    ));

CREATE POLICY "Transcript: insert/update/delete by authorized members"
    ON public.transcript_segments FOR ALL
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = transcript_segments.meeting_id AND (
            m.created_by = auth.uid() OR 
            public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin', 'member'])
        )
    ));

-- 8. SUMMARIES
CREATE POLICY "Summaries: viewable by workspace members"
    ON public.meeting_summaries FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = meeting_summaries.meeting_id AND public.is_workspace_member(m.workspace_id)
    ));

CREATE POLICY "Summaries: insert/update/delete by authorized members"
    ON public.meeting_summaries FOR ALL
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = meeting_summaries.meeting_id AND (
            m.created_by = auth.uid() OR 
            public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin', 'member'])
        )
    ));

-- 9. DECISIONS
CREATE POLICY "Decisions: viewable by workspace members"
    ON public.decisions FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = decisions.meeting_id AND public.is_workspace_member(m.workspace_id)
    ));

CREATE POLICY "Decisions: insert by workspace members"
    ON public.decisions FOR INSERT
    WITH CHECK (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = decisions.meeting_id AND public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin', 'member'])
    ));

CREATE POLICY "Decisions: update by workspace members"
    ON public.decisions FOR UPDATE
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = decisions.meeting_id AND public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin', 'member'])
    ))
    WITH CHECK (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = decisions.meeting_id AND public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin', 'member'])
    ));

CREATE POLICY "Decisions: delete by creator or admin"
    ON public.decisions FOR DELETE
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = decisions.meeting_id AND (
            m.created_by = auth.uid() OR 
            public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin'])
        )
    ));

-- 10. TASKS
CREATE POLICY "Tasks: viewable by workspace members"
    ON public.tasks FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = tasks.meeting_id AND public.is_workspace_member(m.workspace_id)
    ));

CREATE POLICY "Tasks: insert by workspace members"
    ON public.tasks FOR INSERT
    WITH CHECK (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = tasks.meeting_id AND public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin', 'member'])
    ));

CREATE POLICY "Tasks: update by workspace members"
    ON public.tasks FOR UPDATE
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = tasks.meeting_id AND public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin', 'member'])
    ))
    WITH CHECK (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = tasks.meeting_id AND public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin', 'member'])
    ));

CREATE POLICY "Tasks: delete by creator or admin"
    ON public.tasks FOR DELETE
    USING (EXISTS (
        SELECT 1 FROM public.meetings m 
        WHERE m.id = tasks.meeting_id AND (
            m.created_by = auth.uid() OR 
            public.is_workspace_member(m.workspace_id, ARRAY['owner', 'admin'])
        )
    ));

-- 11. MEETING LINKS (Cross-Meeting Decision Traceability)
CREATE POLICY "MeetingLinks: viewable by workspace members"
    ON public.meeting_links FOR SELECT
    USING (public.is_workspace_member(workspace_id));

CREATE POLICY "MeetingLinks: insert/update/delete by workspace members"
    ON public.meeting_links FOR ALL
    USING (public.is_workspace_member(workspace_id, ARRAY['owner', 'admin', 'member']));

-- 12. ASSISTANT CONVERSATIONS
CREATE POLICY "Assistant: viewable only by conversation owner"
    ON public.assistant_conversations FOR SELECT
    USING (user_id = auth.uid());

CREATE POLICY "Assistant: insert own queries"
    ON public.assistant_conversations FOR INSERT
    WITH CHECK (
        user_id = auth.uid() AND 
        public.is_workspace_member(workspace_id) AND
        (
            meeting_id IS NULL OR 
            EXISTS (
                SELECT 1 FROM public.meetings m 
                WHERE m.id = meeting_id AND m.workspace_id = assistant_conversations.workspace_id
            )
        )
    );

CREATE POLICY "Assistant: delete own queries"
    ON public.assistant_conversations FOR DELETE
    USING (user_id = auth.uid());

-- -----------------------------------------------------------------------------
-- 6. SUPABASE STORAGE SECURITY (Path-Based Workspace & Meeting Validation)
-- Storage Path Convention: {workspace_id}/{meeting_id}/{filename}
-- -----------------------------------------------------------------------------

INSERT INTO storage.buckets (id, name, public) 
VALUES ('meeting-recordings', 'meeting-recordings', false)
ON CONFLICT (id) DO NOTHING;

DROP POLICY IF EXISTS "Storage: read access validated by workspace membership" ON storage.objects;
DROP POLICY IF EXISTS "Storage: upload access validated by workspace membership" ON storage.objects;
DROP POLICY IF EXISTS "Storage: update access validated by workspace membership" ON storage.objects;
DROP POLICY IF EXISTS "Storage: delete access validated by workspace membership" ON storage.objects;

-- Read policy: validates user is an active member and meeting belongs to workspace
CREATE POLICY "Storage: read access validated by workspace membership" 
    ON storage.objects FOR SELECT TO authenticated 
    USING (
        bucket_id = 'meeting-recordings' AND
        public.safe_cast_uuid((storage.foldername(name))[1]) IS NOT NULL AND
        public.safe_cast_uuid((storage.foldername(name))[2]) IS NOT NULL AND
        public.is_workspace_member(public.safe_cast_uuid((storage.foldername(name))[1])) AND
        EXISTS (
            SELECT 1 FROM public.meetings m
            WHERE m.id = public.safe_cast_uuid((storage.foldername(name))[2])
              AND m.workspace_id = public.safe_cast_uuid((storage.foldername(name))[1])
        )
    );

-- Upload policy: validates user has write access and meeting belongs to workspace
CREATE POLICY "Storage: upload access validated by workspace membership" 
    ON storage.objects FOR INSERT TO authenticated 
    WITH CHECK (
        bucket_id = 'meeting-recordings' AND
        public.safe_cast_uuid((storage.foldername(name))[1]) IS NOT NULL AND
        public.safe_cast_uuid((storage.foldername(name))[2]) IS NOT NULL AND
        public.is_workspace_member(
            public.safe_cast_uuid((storage.foldername(name))[1]), 
            ARRAY['owner', 'admin', 'member']
        ) AND
        EXISTS (
            SELECT 1 FROM public.meetings m
            WHERE m.id = public.safe_cast_uuid((storage.foldername(name))[2])
              AND m.workspace_id = public.safe_cast_uuid((storage.foldername(name))[1])
        )
    );

-- Update policy: enables Supabase upsert functionality
CREATE POLICY "Storage: update access validated by workspace membership" 
    ON storage.objects FOR UPDATE TO authenticated 
    USING (
        bucket_id = 'meeting-recordings' AND
        public.safe_cast_uuid((storage.foldername(name))[1]) IS NOT NULL AND
        public.safe_cast_uuid((storage.foldername(name))[2]) IS NOT NULL AND
        public.is_workspace_member(
            public.safe_cast_uuid((storage.foldername(name))[1]), 
            ARRAY['owner', 'admin', 'member']
        ) AND
        EXISTS (
            SELECT 1 FROM public.meetings m
            WHERE m.id = public.safe_cast_uuid((storage.foldername(name))[2])
              AND m.workspace_id = public.safe_cast_uuid((storage.foldername(name))[1])
        )
    )
    WITH CHECK (
        bucket_id = 'meeting-recordings' AND
        public.safe_cast_uuid((storage.foldername(name))[1]) IS NOT NULL AND
        public.safe_cast_uuid((storage.foldername(name))[2]) IS NOT NULL AND
        public.is_workspace_member(
            public.safe_cast_uuid((storage.foldername(name))[1]), 
            ARRAY['owner', 'admin', 'member']
        ) AND
        EXISTS (
            SELECT 1 FROM public.meetings m
            WHERE m.id = public.safe_cast_uuid((storage.foldername(name))[2])
              AND m.workspace_id = public.safe_cast_uuid((storage.foldername(name))[1])
        )
    );

-- Delete policy: validates user is workspace owner or admin and meeting belongs to workspace
CREATE POLICY "Storage: delete access validated by workspace membership" 
    ON storage.objects FOR DELETE TO authenticated 
    USING (
        bucket_id = 'meeting-recordings' AND
        public.safe_cast_uuid((storage.foldername(name))[1]) IS NOT NULL AND
        public.safe_cast_uuid((storage.foldername(name))[2]) IS NOT NULL AND
        public.is_workspace_member(
            public.safe_cast_uuid((storage.foldername(name))[1]), 
            ARRAY['owner', 'admin']
        ) AND
        EXISTS (
            SELECT 1 FROM public.meetings m
            WHERE m.id = public.safe_cast_uuid((storage.foldername(name))[2])
              AND m.workspace_id = public.safe_cast_uuid((storage.foldername(name))[1])
        )
    );

-- -----------------------------------------------------------------------------
-- 7. SCOPED PERMISSION HARDENING & LEAST PRIVILEGE
-- -----------------------------------------------------------------------------

-- Controlled Schema Usage
GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;

-- Revoke default public access explicitly from the 12 application tables
REVOKE ALL ON TABLE 
    public.profiles, public.workspaces, public.workspace_members,
    public.meetings, public.processing_jobs, public.meeting_participants,
    public.transcript_segments, public.meeting_summaries, public.decisions,
    public.tasks, public.meeting_links, public.assistant_conversations
FROM PUBLIC, anon;

-- Grant authenticated table DML (strictly filtered by RLS)
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE 
    public.profiles, public.workspaces, public.workspace_members,
    public.meetings, public.processing_jobs, public.meeting_participants,
    public.transcript_segments, public.meeting_summaries, public.decisions,
    public.tasks, public.meeting_links, public.assistant_conversations
TO authenticated;

-- Full administrative access for backend background workers on application tables
GRANT ALL ON TABLE 
    public.profiles, public.workspaces, public.workspace_members,
    public.meetings, public.processing_jobs, public.meeting_participants,
    public.transcript_segments, public.meeting_summaries, public.decisions,
    public.tasks, public.meeting_links, public.assistant_conversations
TO service_role;

-- Restrict Column-Level Update Privileges on Sensitive Entities
REVOKE UPDATE ON public.workspaces FROM authenticated, anon, PUBLIC;
GRANT SELECT, INSERT, DELETE ON public.workspaces TO authenticated;
GRANT UPDATE (name, slug, updated_at) ON public.workspaces TO authenticated;

REVOKE UPDATE ON public.meetings FROM authenticated, anon, PUBLIC;
GRANT SELECT, INSERT, DELETE ON public.meetings TO authenticated;
GRANT UPDATE (
    title, description, meeting_date, duration_seconds, 
    media_storage_path, media_filename, media_file_size, 
    media_mime_type, status, updated_at
) ON public.meetings TO authenticated;

REVOKE INSERT, UPDATE, DELETE ON public.workspace_members FROM authenticated, anon, PUBLIC;
GRANT SELECT ON public.workspace_members TO authenticated;

-- Function Execution Rights Configured Individually
REVOKE ALL ON FUNCTION public.safe_cast_uuid(pg_catalog.text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.safe_cast_uuid(pg_catalog.text) TO authenticated;

REVOKE ALL ON FUNCTION public.is_workspace_member(pg_catalog.uuid, pg_catalog.text[]) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.is_workspace_member(pg_catalog.uuid, pg_catalog.text[]) TO authenticated;

REVOKE ALL ON FUNCTION public.is_workspace_owner(pg_catalog.uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.is_workspace_owner(pg_catalog.uuid) TO authenticated;

REVOKE ALL ON FUNCTION public.create_workspace_with_owner(pg_catalog.text, pg_catalog.text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_workspace_with_owner(pg_catalog.text, pg_catalog.text) TO authenticated;

REVOKE ALL ON FUNCTION public.transfer_workspace_ownership(pg_catalog.uuid, pg_catalog.uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.transfer_workspace_ownership(pg_catalog.uuid, pg_catalog.uuid) TO authenticated;

REVOKE ALL ON FUNCTION public.add_workspace_member(pg_catalog.uuid, pg_catalog.uuid, pg_catalog.text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.add_workspace_member(pg_catalog.uuid, pg_catalog.uuid, pg_catalog.text) TO authenticated;

REVOKE ALL ON FUNCTION public.update_workspace_member_role(pg_catalog.uuid, pg_catalog.uuid, pg_catalog.text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.update_workspace_member_role(pg_catalog.uuid, pg_catalog.uuid, pg_catalog.text) TO authenticated;

REVOKE ALL ON FUNCTION public.remove_workspace_member(pg_catalog.uuid, pg_catalog.uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.remove_workspace_member(pg_catalog.uuid, pg_catalog.uuid) TO authenticated;

-- PostgREST RPC Lockout on Internal Trigger & Consistency Routines
REVOKE ALL ON FUNCTION public.handle_new_user() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.check_single_workspace_owner(pg_catalog.uuid) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.verify_workspace_owner_consistency() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.init_workspace_member_mutation_statement() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.cleanup_workspace_member_mutation_statement() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.lock_parent_workspace_before_member_change() FROM PUBLIC, anon, authenticated;

-- Portable Secure-by-Default Configuration (Binds to Current Migration Role)
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON ROUTINES FROM PUBLIC, anon;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON ROUTINES TO service_role;
