"""Interactive session browser with filtering and management.

Provides a curses-based UI for listing, filtering, selecting, and renaming
chat sessions — similar to the /skills command experience.
"""

import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sentinel_constants import display_sentinel_home

logger = logging.getLogger(__name__)


def load_sessions_for_browser(
    session_db: Any,
    source: str = "cli",
    limit: int = 50,
    search_query: str = None,
) -> List[Dict[str, Any]]:
    """Load sessions from database for filtering and display.
    
    Returns a list of session dictionaries with: id, title, preview, 
    last_active, created_at, source, message_count.
    """
    try:
        rows = session_db.list_sessions_rich(
            source=source,
            limit=limit,
            search_query=search_query,
            order_by_last_active=True,
        )
        return rows if rows else []
    except Exception as e:
        logger.warning("Failed to load sessions: %s", e)
        return []


def format_session_for_display(session: Dict[str, Any]) -> Tuple[str, str]:
    """Format a session row for UI display.
    
    Returns (title_text, subtitle_text) for list rendering.
    """
    title = session.get("title") or "[Untitled]"
    preview = (session.get("preview") or "")[:50]
    
    # Format subtitle with metadata
    parts = []
    if preview:
        parts.append(f"Preview: {preview}")
    
    # Add time info if available
    created_at = session.get("created_at")
    if created_at:
        try:
            from cli import _relative_time
            time_str = _relative_time(created_at)
            parts.append(f"Created: {time_str}")
        except Exception:
            pass
    
    subtitle = " | ".join(parts) if parts else "No preview available"
    return title, subtitle


def rename_session(session_db: Any, session_id: str, new_title: str) -> Tuple[bool, str]:
    """Rename a session with validation.
    
    Returns (success, message).
    """
    if not new_title or not new_title.strip():
        return False, "Session title cannot be empty"
    
    try:
        new_title = new_title.strip()
        if len(new_title) > 255:
            return False, "Session title is too long (max 255 characters)"
        
        session_db.set_session_title(session_id, new_title)
        return True, f"Session renamed to: {new_title}"
    except Exception as e:
        logger.warning("Failed to rename session: %s", e)
        return False, f"Error renaming session: {str(e)}"


def get_session_id_from_row(row: Dict[str, Any]) -> Optional[str]:
    """Extract session ID from a database row."""
    return row.get("id") or row.get("session_id")


def get_session_title_from_row(row: Dict[str, Any]) -> str:
    """Extract session title from a database row."""
    return row.get("title") or "[Untitled]"


def format_session_browser_help() -> str:
    """Return help text for the session browser."""
    return """
Session Browser Help:
  ↑/↓           Navigate sessions
  Enter         Load selected session
  /             Filter sessions by title
  R             Rename selected session
  Esc/Q         Close browser
  
Filter Examples:
  /project      Find sessions with "project" in title
  /2024-        Find sessions from 2024
"""


def normalize_session_list(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Ensure session list has all required fields for display."""
    normalized = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        
        session_id = get_session_id_from_row(row)
        if not session_id:
            continue
        
        normalized.append({
            "id": session_id,
            "session_id": session_id,
            "title": get_session_title_from_row(row),
            "preview": row.get("preview") or "",
            "created_at": row.get("created_at"),
            "last_active": row.get("last_active"),
            "source": row.get("source") or "unknown",
            "message_count": row.get("message_count") or 0,
        })
    
    return normalized


def build_session_browser_cache(session_db: Any) -> Dict[str, Any]:
    """Build a cache of session browser state.
    
    Returns a dict with: sessions, filtered, current_index, filter_text.
    """
    sessions = load_sessions_for_browser(session_db)
    normalized = normalize_session_list(sessions)
    
    return {
        "all_sessions": normalized,
        "filtered_sessions": normalized,
        "current_index": 0,
        "filter_text": "",
        "selecting_for_action": None,  # "rename", etc.
    }


def apply_session_filter(
    all_sessions: List[Dict[str, Any]],
    filter_text: str,
) -> List[Dict[str, Any]]:
    """Filter sessions by title/preview search.
    
    Returns filtered list preserving order.
    """
    if not filter_text or not filter_text.strip():
        return all_sessions
    
    query = filter_text.strip().lower()
    filtered = []
    
    for session in all_sessions:
        title = (session.get("title") or "").lower()
        preview = (session.get("preview") or "").lower()
        session_id = (session.get("id") or "").lower()
        
        # Match if query appears in title, preview, or session ID
        if (query in title or 
            query in preview or 
            query in session_id):
            filtered.append(session)
    
    return filtered
