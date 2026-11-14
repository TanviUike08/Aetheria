import sys
import os
import json
import io

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.main import app
from app.api.v1.health import check_health
from app.api.v1 import demo
from app.schemas.task import TaskUpdate
from app.schemas.assistant import AssistantQueryRequest

def run_tests():
    print("=== PHASE 2 BACKEND & API VERIFICATION SUITE ===")
    
    # 1. Health Diagnostic
    health = check_health()
    assert health["status"] == "healthy", f"Health status failed: {health}"
    print("[PASS] 1. /api/v1/health status is healthy")
    
    # 2. Workspaces
    ws_res = demo.get_demo_workspaces({})
    assert ws_res.success and len(ws_res.data) >= 2, f"Workspaces failed: {ws_res}"
    print(f"[PASS] 2. /api/v1/demo/workspaces returned {len(ws_res.data)} workspaces")
    
    # 3. Meetings List
    meet_res = demo.get_demo_meetings("00000000-0000-0000-0000-000000000010", {})
    assert meet_res.success and len(meet_res.data) >= 2, f"Meetings failed: {meet_res}"
    print(f"[PASS] 3. /api/v1/demo/meetings returned {len(meet_res.data)} meetings")
    
    # 4. Meeting Detail & Transcript
    m_id = "22222222-2222-2222-2222-222222222222"
    detail_res = demo.get_demo_meeting_detail(m_id, {})
    assert detail_res.success
    detail = detail_res.data
    assert "transcript" in detail and len(detail["transcript"]) >= 4, "Missing transcript segments"
    assert "summary" in detail and detail["summary"]["executive_summary"], "Missing executive summary"
    assert "decisions" in detail and len(detail["decisions"]) >= 1, "Missing decisions"
    assert "tasks" in detail and len(detail["tasks"]) >= 1, "Missing tasks"
    print(f"[PASS] 4. /api/v1/demo/meetings/{m_id} returned full detail with {len(detail['transcript'])} transcript segments")
    
    # 5. Tasks List & Status Updates
    task_res = demo.get_demo_tasks(None, {})
    assert task_res.success and len(task_res.data) >= 2
    task_to_update = task_res.data[0]["id"]
    
    # Test Kanban drag to 'completed' & verification toggle
    update_res = demo.update_demo_task(
        task_id=task_to_update,
        update=TaskUpdate(status="completed", is_confirmed=True),
        current_user={}
    )
    assert update_res.success and update_res.data["status"] == "completed" and update_res.data["is_confirmed"] == True
    print(f"[PASS] 5. /api/v1/demo/tasks/{task_to_update} PATCH status='completed' & is_confirmed=True verified")
    
    # 6. Decision Traceability Timeline
    timeline_res = demo.get_demo_decision_timeline("00000000-0000-0000-0000-000000000010", {})
    assert timeline_res.success
    assert len(timeline_res.data["links"]) >= 1, "Missing cross-meeting decision links"
    link = timeline_res.data["links"][0]
    assert link["relation_type"] == "amended", f"Unexpected relation: {link['relation_type']}"
    assert link["confidence"] > 0.9, f"Unexpected confidence: {link['confidence']}"
    print(f"[PASS] 6. /api/v1/demo/decisions/timeline returned {len(timeline_res.data['links'])} decision link(s) (Relation: {link['relation_type']})")
    
    # 7. AI Assistant RAG Query with Grounded Citations
    assistant_res = demo.query_demo_assistant(
        request=AssistantQueryRequest(
            workspace_id="00000000-0000-0000-0000-000000000010",
            question="What decisions were made about authentication?"
        ),
        current_user={}
    )
    assert assistant_res.success
    assert assistant_res.data.has_evidence, "Assistant answer flagged without evidence"
    assert len(assistant_res.data.citations) >= 2, "Expected citations for auth decisions"
    cite = assistant_res.data.citations[0]
    assert cite.meeting_id and cite.timestamp is not None and cite.quote, "Malformed citation"
    print(f"[PASS] 7. /api/v1/demo/assistant/query returned grounded answer with {len(assistant_res.data.citations)} timestamped citations")
    
    # 8. Meeting Analytics Dashboard
    analytics_res = demo.get_demo_analytics("00000000-0000-0000-0000-000000000010", {})
    assert analytics_res.success
    analytics = analytics_res.data
    assert analytics["total_meetings"] >= 2
    assert "meeting_durations" in analytics and len(analytics["meeting_durations"]) >= 2
    print(f"[PASS] 8. /api/v1/demo/analytics/dashboard returned complete metrics for Recharts")
    
    print("\nALL 8 PHASE 2 API ENDPOINT TESTS PASSED WITH 100% SUCCESS!")

if __name__ == "__main__":
    run_tests()
