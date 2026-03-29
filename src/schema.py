from typing import TypedDict, List, Optional, Dict, Any
from pydantic import BaseModel, Field

class AgentState(TypedDict):
    task: str
    plan: Optional[str]
    functional_requirements: List[str] # Curated by PM
    non_functional_requirements: List[str] # Curated by Architect
    task_roadmap: List[Dict[str, Any]] # Managed by Manager
    design_doc: Optional[str] # Markdown content
    adr_list: List[str] # List of ADRs
    sre_report: Optional[str]
    qa_feedback: Optional[str]
    max_qa_retries: int
    mandatory_review: bool
    code_files: List[str] # List of relative file paths generated
    workspace_path: str
    test_results: str
    security_results: str
    review_status: str # "PENDING", "APPROVED", "REJECTED"
    review_feedback: str
    review_target: Optional[str] # "architect", "developer"
    iteration_count: int
    current_agent: str
    logs: List[str] # Detailed activity history
    config: Dict[str, Any] # Tool/Model settings

class FileContent(BaseModel):
    path: str
    content: str

class SwarmPlan(BaseModel):
    architecture_overview: str
    files_to_create: List[str]
    tech_stack: str
