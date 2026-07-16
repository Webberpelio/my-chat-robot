from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Any
from datetime import datetime
from app.models.db import DocumentStatus


# ===== Auth =====
class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(..., min_length=6)


class UserLogin(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ===== Permission & Role =====
class PermissionOut(BaseModel):
    id: int
    code: str
    name: str
    type: str

    model_config = {"from_attributes": True}


class RoleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    description: Optional[str] = None


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=64)
    description: Optional[str] = None


class RoleOut(BaseModel):
    id: int
    name: str
    description: Optional[str]
    is_admin: bool
    permissions: List[PermissionOut]
    created_at: datetime

    model_config = {"from_attributes": True}


class RoleAssignReq(BaseModel):
    role_id: int


class RoleWithKbIds(RoleOut):
    kb_permission_ids: List[int] = []   # 知识库权限关联的 kb_id 列表


# ===== User Management =====
class UserWithRoles(BaseModel):
    id: int
    username: str
    email: str
    is_active: bool
    created_at: datetime
    roles: List[RoleOut] = []

    model_config = {"from_attributes": True}


class UserAssignRoleReq(BaseModel):
    role_ids: List[int]


# ===== KnowledgeBase =====
class KBCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    description: Optional[str] = None


class KBUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=128)
    description: Optional[str] = None


class KBOut(BaseModel):
    id: int
    name: str
    description: Optional[str]
    owner_id: int
    is_public: bool
    doc_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ===== Document =====
class DocumentOut(BaseModel):
    id: int
    kb_id: int
    filename: str
    file_type: str
    file_size: int
    status: DocumentStatus
    error_msg: Optional[str]
    chunk_count: int
    tags: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ===== Chat =====
class ChatSessionCreate(BaseModel):
    kb_id: Optional[int] = None
    title: Optional[str] = None
    llm_provider: str = "openai"
    llm_model: Optional[str] = None


class ChatSessionOut(BaseModel):
    id: int
    kb_id: Optional[int]
    title: Optional[str]
    llm_provider: str
    llm_model: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatRequest(BaseModel):
    session_id: int
    message: str
    stream: bool = True


class ChatMessageOut(BaseModel):
    id: int
    session_id: int
    role: str
    content: str
    sources: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ===== Search =====
class SearchRequest(BaseModel):
    kb_id: int
    query: str
    top_k: int = Field(5, ge=1, le=20)
    score_threshold: float = Field(0.3, ge=0.0, le=1.0)
    file_type: Optional[str] = None
    tags: Optional[str] = None


class SearchResult(BaseModel):
    doc_id: int
    filename: str
    file_type: str
    chunk_index: int
    page_num: Optional[int]
    content: str
    score: float
    tags: Optional[str]


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    total: int


# ===== ModelConfig =====
class ModelConfigUpdate(BaseModel):
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    base_url: Optional[str] = None
    model_name: Optional[str] = None
    is_enabled: Optional[bool] = None


class ModelConfigOut(BaseModel):
    id: Optional[int] = None
    provider: str
    api_key: Optional[str] = None      # 脱敏后返回
    api_secret: Optional[str] = None   # 脱敏后返回
    base_url: Optional[str] = None
    model_name: Optional[str] = None
    is_enabled: bool = True
    is_configured: bool = False         # 是否已填写必要凭证
    is_available: bool = False          # 是否通过连通性测试

    model_config = {"from_attributes": True}


# ===== VoiceConfig =====
class VoiceConfigUpdate(BaseModel):
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    extra_params: Optional[str] = None    # JSON 字符串，存储 provider 专属参数
    is_enabled: Optional[bool] = None
    is_default: Optional[bool] = None


class VoiceConfigOut(BaseModel):
    id: Optional[int] = None
    provider: str
    api_key: Optional[str] = None      # 脱敏后返回
    api_secret: Optional[str] = None   # 脱敏后返回
    extra_params: Optional[str] = None
    is_enabled: bool = True
    is_default: bool = False
    is_configured: bool = False

    model_config = {"from_attributes": True}


# ===== 通用响应 =====
class Resp(BaseModel):
    code: int = 200
    message: str = "success"
    data: Optional[Any] = None


class PageResp(BaseModel):
    code: int = 200
    message: str = "success"
    data: Optional[Any] = None
    total: int = 0
    page: int = 1
    page_size: int = 20
