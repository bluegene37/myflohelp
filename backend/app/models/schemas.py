# Gene - Dec 12, 2026: Pydantic v2 request/response models for myFLO Help Center API
from typing import Literal
from pydantic import BaseModel, Field

RoleType = Literal["admin", "editor", "developer", "support"]
AudienceType = Literal["public", "internal", "developer"]
DocType = Literal["user_guide", "release_note", "how_to", "dev_doc", "internal_sop"]
StatusType = Literal["triage", "draft", "in_review", "published", "archived"]
# Gene - Dec 17, 2026: Supported DB-driven email delivery provider modes
# EmailProviderType = Literal["mandrill", "mailchannels", "smtp"]
# Gene - Dec, 17, 2026: Include Resend REST API as a supported email provider
# Gene - Dec 18, 2026: Include gmail alongside Resend, Mandrill, MailChannels, and generic SMTP
EmailProviderType = Literal["gmail", "resend", "mandrill", "mailchannels", "smtp"]
# Gene - Dec, 17, 2026: Raise minimum staff password length to 8 characters
MIN_PASSWORD_LENGTH = 8
# Gene - Dec, 25, 2026: Cap password byte length at bcrypt's 72-byte limit so bytes are not silently dropped
MAX_PASSWORD_BYTES = 72


class LoginRequest(BaseModel):
    email: str
    password: str


# Gene - Dec, 16, 2026: Support assigning customizable access levels on staff create/update
class UserCreateRequest(BaseModel):
    email: str
    full_name: str
    # password: str = Field(min_length=6)
    # Gene - Dec, 17, 2026: Require 8+ char passwords and allow optional invite email without temp password
    # password: str | None = Field(default=None, min_length=MIN_PASSWORD_LENGTH, max_length=128)
    # Gene - Dec, 25, 2026: enforce 72-char ceiling to align with bcrypt's 72-byte limit
    password: str | None = Field(default=None, min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_BYTES)
    send_invite: bool = False
    role: RoleType = "editor"
    access_level_id: int | None = None


class UserUpdateRequest(BaseModel):
    full_name: str | None = None
    role: RoleType | None = None
    access_level_id: int | None = None
    is_active: bool | None = None
    # password: str | None = Field(default=None, min_length=6)
    # password: str | None = Field(default=None, min_length=MIN_PASSWORD_LENGTH, max_length=128)
    # Gene - Dec, 25, 2026: enforce 72-char ceiling to align with bcrypt's 72-byte limit
    password: str | None = Field(default=None, min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_BYTES)


class CategoryCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = None
    icon: str = "BookOpen"
    description: str = ""
    sort_order: int = 100
    default_audience: AudienceType = "public"
    parent_id: int | None = None


class CategoryUpdateRequest(BaseModel):
    name: str | None = None
    slug: str | None = None
    icon: str | None = None
    description: str | None = None
    sort_order: int | None = None
    default_audience: AudienceType | None = None
    parent_id: int | None = None


class ScreenKeyItem(BaseModel):
    screen_key: str
    legacy_doc_id: str = ""
    is_primary: bool = False


class ArticleCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=250)
    slug: str | None = None
    summary: str = ""
    category_id: int | None = None
    audience: AudienceType = "public"
    doc_type: DocType = "user_guide"
    status: StatusType = "draft"
    # Gene - Dec, 17, 2026: Support marking articles for the dedicated Workflows menu
    is_workflow: bool = False
    content_md: str = ""
    tags: list[str] = Field(default_factory=list)
    version_label: str = "1.0"
    source_year: int | None = None
    companion_article_id: int | None = None
    superseded_by_id: int | None = None
    screen_keys: list[ScreenKeyItem] = Field(default_factory=list)
    # Gene - Dec, 25, 2026: support optional review due date and scheduled publish timestamp
    review_due_at: str | None = None
    scheduled_publish_at: str | None = None
    change_note: str = "Created article"


class ArticleUpdateRequest(BaseModel):
    title: str | None = None
    slug: str | None = None
    summary: str | None = None
    category_id: int | None = None
    audience: AudienceType | None = None
    doc_type: DocType | None = None
    status: StatusType | None = None
    # Gene - Dec, 17, 2026: Allow toggling workflow menu membership on article update
    is_workflow: bool | None = None
    content_md: str | None = None
    tags: list[str] | None = None
    version_label: str | None = None
    source_year: int | None = None
    companion_article_id: int | None = None
    superseded_by_id: int | None = None
    screen_keys: list[ScreenKeyItem] | None = None
    # Gene - Dec, 25, 2026: optimistic edit lock version, review due date, and scheduled publish timestamp
    expected_version: int | None = None
    review_due_at: str | None = None
    scheduled_publish_at: str | None = None
    change_note: str = "Updated article"
    change_source: Literal["import", "manual", "rollback"] = "manual"


# Gene - Dec, 25, 2026: live editor pre-publish health check payload
class ArticleHealthCheckRequest(BaseModel):
    article_id: int | None = None
    title: str = ""
    summary: str = ""
    content_md: str = ""
    review_due_at: str | None = None


# Gene - Dec 30, 2026: Optional JSON body for POST /articles/{id}/mark-reviewed alongside query parameter
class MarkArticleReviewedRequest(BaseModel):
    next_review_days: int | None = Field(default=None, ge=0, le=1825)


class ArticleStatusRequest(BaseModel):
    status: StatusType
    superseded_by_id: int | None = None
    change_note: str = ""


class ScanFolderRequest(BaseModel):
    folder_path: str
    batch_name: str | None = None
    limit: int = Field(default=100, ge=1, le=1000)
    include_subfolders: bool = True


class TriageBulkActionRequest(BaseModel):
    article_ids: list[int] = Field(min_length=1)
    action: Literal["approve_draft", "publish", "archive", "supersede", "set_metadata", "delete"]
    superseded_by_id: int | None = None
    audience: AudienceType | None = None
    category_id: int | None = None
    doc_type: DocType | None = None


class FeedbackCreateRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    helpful: bool = True
    comment: str = Field(default="", max_length=2000)
    screen_key: str = Field(default="", max_length=120)


class SettingsUpdateRequest(BaseModel):
    site_name: str | None = None
    support_email: str | None = None
    support_phone: str | None = None
    # Gene - Dec, 17, 2026: Add SMTP and public base URL fields to settings update schema
    public_base_url: str | None = None
    smtp_host: str | None = None
    smtp_port: int | None = None
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool | None = None
    smtp_use_ssl: bool | None = None
    smtp_from_email: str | None = None
    smtp_from_name: str | None = None
    # Gene - Dec 17, 2026: DB-driven email toggle, provider preset, key reset, and Mandrill metadata fields
    email_enabled: bool | None = None
    email_provider: EmailProviderType | None = None
    clear_smtp_password: bool | None = None
    # Gene - Dec, 17, 2026: Allow saving or clearing a dedicated Resend API key
    resend_api_key: str | None = None
    clear_resend_api_key: bool | None = None
    mandrill_tags: str | None = Field(default=None, max_length=200)
    mandrill_subaccount: str | None = Field(default=None, max_length=100)
    mandrill_track_opens: bool | None = None
    mandrill_track_clicks: bool | None = None


# Gene - Dec, 17, 2026: Schemas for user password reset emails, document sharing, and test emails
class SendUserResetEmailRequest(BaseModel):
    recipient_email: str | None = None


# Gene - Dec, 17, 2026: Public forgot-password email lookup request
class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=1, max_length=254)


class PasswordResetVerifyRequest(BaseModel):
    token: str = ""


class PasswordResetConfirmRequest(BaseModel):
    token: str = ""
    password: str = ""


class EmailArticleRequest(BaseModel):
    recipients: str = ""
    subject: str | None = None
    message: str | None = None
    # Gene - Dec 17, 2026: Allow selecting a custom document-share email template
    template_key: str | None = None


class TestEmailRequest(BaseModel):
    to_email: str = ""


# Gene - Dec, 16, 2026: Schemas for article/snippet templates, media metadata, and article bulk actions
TemplateKindType = Literal["article", "snippet"]


class TemplateCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = None
    description: str = ""
    template_kind: TemplateKindType = "article"
    doc_type: DocType = "user_guide"
    audience: AudienceType = "public"
    category_slug: str = ""
    icon: str = "FileText"
    tags: list[str] = Field(default_factory=list)
    content_md: str = ""


class TemplateUpdateRequest(BaseModel):
    name: str | None = None
    slug: str | None = None
    description: str | None = None
    template_kind: TemplateKindType | None = None
    doc_type: DocType | None = None
    audience: AudienceType | None = None
    category_slug: str | None = None
    icon: str | None = None
    tags: list[str] | None = None
    content_md: str | None = None


class ArticleBulkActionRequest(BaseModel):
    article_ids: list[int] = Field(min_length=1, max_length=200)
    action: Literal["publish", "draft", "archive", "delete"]


class MediaUpdateRequest(BaseModel):
    alt_text: str | None = None
    filename: str | None = None
    # Gene - Dec, 19, 2026: allow setting or clearing the image category
    category_id: int | None = None


# Gene - Dec, 16, 2026: Access level CRUD schemas for Super Admin RBAC configuration
class AccessLevelCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    slug: str | None = None
    description: str = Field(default="", max_length=300)
    base_role: RoleType = "support"
    menus: dict[str, bool] = Field(default_factory=dict)
    permissions: dict[str, bool] = Field(default_factory=dict)
    audiences: list[AudienceType] = Field(default_factory=lambda: ["public", "internal"])


class AccessLevelUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=300)
    base_role: RoleType | None = None
    menus: dict[str, bool] | None = None
    permissions: dict[str, bool] | None = None
    audiences: list[AudienceType] | None = None


# Gene - Dec 17, 2026: Schemas for editable email templates, live previews, and audit log pruning
EmailTemplateCategoryType = Literal["user_reset", "document_share", "test_email"]


class EmailTemplateCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    template_key: str | None = None
    description: str = Field(default="", max_length=300)
    category: EmailTemplateCategoryType = "document_share"
    subject_template: str = Field(min_length=1, max_length=200)
    heading_template: str = Field(default="", max_length=200)
    body_text: str = Field(min_length=1, max_length=5000)
    cta_label: str = Field(default="", max_length=80)
    accent_color: str = "#0A8F5C"
    footer_text: str = Field(default="", max_length=300)
    is_active: bool = True
    is_default: bool = False


class EmailTemplateUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=300)
    subject_template: str | None = Field(default=None, min_length=1, max_length=200)
    heading_template: str | None = Field(default=None, max_length=200)
    body_text: str | None = Field(default=None, min_length=1, max_length=5000)
    cta_label: str | None = Field(default=None, max_length=80)
    accent_color: str | None = None
    footer_text: str | None = Field(default=None, max_length=300)
    is_active: bool | None = None
    is_default: bool | None = None


class EmailTemplatePreviewRequest(BaseModel):
    category: EmailTemplateCategoryType = "document_share"
    subject_template: str = ""
    heading_template: str = ""
    body_text: str = ""
    cta_label: str = ""
    accent_color: str = "#0A8F5C"
    footer_text: str = ""


class AuditPruneRequest(BaseModel):
    older_than_days: int = Field(default=90, ge=7, le=3650)


# Gene - Dec 22, 2026: Schemas for developer/admin internal release notes and changelog entries
ReleaseChangeTagType = Literal["feature", "performance", "ux", "fix", "security", "infra"]
ReleaseEntryType = Literal["release", "hotfix", "improvement", "security", "infra", "note"]


class ReleaseChangeItem(BaseModel):
    tag: ReleaseChangeTagType = "feature"
    text: str = Field(min_length=1, max_length=500)


class ReleaseNoteCreateRequest(BaseModel):
    version: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=160)
    release_date: str = Field(default="", max_length=40)
    commit_sha: str = Field(default="", max_length=40)
    entry_type: ReleaseEntryType = "release"
    summary: str = Field(default="", max_length=1000)
    changes: list[ReleaseChangeItem] = Field(default_factory=list)
    deploy_notes: str = Field(default="", max_length=1500)
    is_pinned: bool = False


class ReleaseNoteUpdateRequest(BaseModel):
    version: str | None = Field(default=None, min_length=1, max_length=40)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    release_date: str | None = Field(default=None, max_length=40)
    commit_sha: str | None = Field(default=None, max_length=40)
    entry_type: ReleaseEntryType | None = None
    summary: str | None = Field(default=None, max_length=1000)
    changes: list[ReleaseChangeItem] | None = None
    deploy_notes: str | None = Field(default=None, max_length=1500)
    is_pinned: bool | None = None


# Gene - Dec, 23, 2026: Schemas for developer playbook gems, flow diagrams, and checklist sub-tasks
DevPlaybookSectionType = Literal[
    "standards",
    "flows",
    "sql",
    "snippets",
    "reusable",
    "testing",
    "lessons",
    "tools",
]
DevPlaybookDiagramKindType = Literal["", "workflow", "mermaid"]


class DevPlaybookSubtaskInput(BaseModel):
    id: int | None = None
    title: str = Field(min_length=1, max_length=240)
    details: str = Field(default="", max_length=1500)
    command_hint: str = Field(default="", max_length=1500)
    is_done: bool = False
    sort_order: int | None = None


class DevPlaybookCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=140)
    section: DevPlaybookSectionType = "snippets"
    subcategory: str = Field(default="", max_length=80)
    summary: str = Field(default="", max_length=500)
    content_md: str = Field(default="", max_length=20000)
    code_snippet: str = Field(default="", max_length=30000)
    code_language: str = Field(default="", max_length=40)
    diagram_kind: DevPlaybookDiagramKindType = ""
    diagram_code: str = Field(default="", max_length=30000)
    tags: list[str] = Field(default_factory=list)
    is_pinned: bool = False
    sort_order: int = 100
    subtasks: list[DevPlaybookSubtaskInput] = Field(default_factory=list)


class DevPlaybookUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=140)
    section: DevPlaybookSectionType | None = None
    subcategory: str | None = Field(default=None, max_length=80)
    summary: str | None = Field(default=None, max_length=500)
    content_md: str | None = Field(default=None, max_length=20000)
    code_snippet: str | None = Field(default=None, max_length=30000)
    code_language: str | None = Field(default=None, max_length=40)
    diagram_kind: DevPlaybookDiagramKindType | None = None
    diagram_code: str | None = Field(default=None, max_length=30000)
    tags: list[str] | None = None
    is_pinned: bool | None = None
    sort_order: int | None = None
    subtasks: list[DevPlaybookSubtaskInput] | None = None
    # Gene - Dec, 25, 2026: optimistic lock version on Dev Playbook updates
    expected_version: int | None = None


class DevPlaybookSubtaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    details: str = Field(default="", max_length=1500)
    command_hint: str = Field(default="", max_length=1500)
    is_done: bool = False
    sort_order: int | None = None


class DevPlaybookSubtaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    details: str | None = Field(default=None, max_length=1500)
    command_hint: str | None = Field(default=None, max_length=1500)
    is_done: bool | None = None
    sort_order: int | None = None


# Gene - Dec 29, 2026: Schemas for developer API Reference endpoints, parameters, and C# controller scans
ApiHttpMethodType = Literal["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "SIGNALR"]
ApiGroupType = Literal["v1", "v2", "v2-offline", "v2-scheduler", "signalr", "custom"]
ApiAuthModeType = Literal["jwt", "custom_auth", "anonymous"]
ApiParamInType = Literal["header", "route", "query", "body", "form", "hub_arg"]
# Gene - Dec 30, 2026: Source surface categories for API Reference Where Used entries
ApiUsageSourceType = Literal["unipaas", "chips_html", "chips_js", "offline_app", "mobile_app", "external"]


class ApiUsageInput(BaseModel):
    source_type: ApiUsageSourceType = "external"
    area: str = Field(default="", max_length=200)
    target: str = Field(min_length=1, max_length=220)
    file: str = Field(default="", max_length=300)
    symbol: str = Field(default="", max_length=160)
    line: int | None = None
    program_id: int | None = None
    program_public: str = Field(default="", max_length=120)
    program_folder: str = Field(default="", max_length=160)
    relation: str = Field(default="", max_length=300)
    via: str = Field(default="", max_length=240)
    snippet: str = Field(default="", max_length=260)
    inferred: bool = False


class ApiParamInput(BaseModel):
    name: str = Field(min_length=1, max_length=140)
    param_in: ApiParamInType = Field(default="query", alias="in")
    type: str = Field(default="string", max_length=120)
    required: bool = False
    default: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=1000)

    model_config = {"populate_by_name": True}


class ApiBodyFieldInput(BaseModel):
    name: str = Field(min_length=1, max_length=140)
    cs_name: str = Field(default="", max_length=140)
    type: str = Field(default="string", max_length=120)
    required: bool = False
    nullable: bool = False
    default: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=1000)
    fields: list[dict] = Field(default_factory=list)


class ApiCatalogCreateRequest(BaseModel):
    http_method: ApiHttpMethodType = "GET"
    route: str = Field(min_length=1, max_length=300)
    title: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=140)
    category: str = Field(default="system-diagnostics", max_length=80)
    api_group: ApiGroupType = "v2"
    controller_name: str = Field(default="", max_length=120)
    action_name: str = Field(default="", max_length=120)
    source_file: str = Field(default="", max_length=260)
    auth_mode: ApiAuthModeType = "jwt"
    summary: str = Field(default="", max_length=1000)
    usage_notes: str = Field(default="", max_length=4000)
    params: list[ApiParamInput] = Field(default_factory=list)
    body_schema_name: str = Field(default="", max_length=140)
    body_fields: list[ApiBodyFieldInput] = Field(default_factory=list)
    sample_request: str = Field(default="", max_length=30000)
    response_shape: str = Field(default="JSON response", max_length=300)
    status_codes: list[int] = Field(default_factory=lambda: [200])
    curl_example: str = Field(default="", max_length=12000)
    tags: list[str] = Field(default_factory=list)
    usage_areas: list[str] = Field(default_factory=list)
    usages: list[ApiUsageInput] = Field(default_factory=list)
    is_deprecated: bool = False


class ApiCatalogUpdateRequest(BaseModel):
    http_method: ApiHttpMethodType | None = None
    route: str | None = Field(default=None, min_length=1, max_length=300)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=140)
    category: str | None = Field(default=None, max_length=80)
    api_group: ApiGroupType | None = None
    controller_name: str | None = Field(default=None, max_length=120)
    action_name: str | None = Field(default=None, max_length=120)
    source_file: str | None = Field(default=None, max_length=260)
    auth_mode: ApiAuthModeType | None = None
    summary: str | None = Field(default=None, max_length=1000)
    usage_notes: str | None = Field(default=None, max_length=4000)
    params: list[ApiParamInput] | None = None
    body_schema_name: str | None = Field(default=None, max_length=140)
    body_fields: list[ApiBodyFieldInput] | None = None
    sample_request: str | None = Field(default=None, max_length=30000)
    response_shape: str | None = Field(default=None, max_length=300)
    status_codes: list[int] | None = None
    curl_example: str | None = Field(default=None, max_length=12000)
    tags: list[str] | None = None
    usage_areas: list[str] | None = None
    usages: list[ApiUsageInput] | None = None
    is_deprecated: bool | None = None
    expected_version: int | None = None


class ApiCatalogScanRequest(BaseModel):
    source_dir: str = Field(min_length=1, max_length=500)
    overwrite_custom_edits: bool = False
    # Gene - Dec 30, 2026: Optional source folders to cross-reference Where Used during API scans
    chips_dir: str = Field(default="", max_length=500)
    unipaas_dir: str = Field(default="", max_length=500)
    offline_app_dir: str = Field(default="", max_length=500)


class ApiCatalogUsageScanRequest(BaseModel):
    chips_dir: str = Field(default="", max_length=500)
    unipaas_dir: str = Field(default="", max_length=500)
    offline_app_dir: str = Field(default="", max_length=500)
    overwrite_custom_usages: bool = False


# Gene - Dec 30, 2026: Payload for origin-locked server-side API Reference Try-It requests
class ApiCatalogTryItRequest(BaseModel):
    path_params: dict[str, str] = Field(default_factory=dict)
    query_params: dict[str, str] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)
    bearer_token: str = Field(default="", max_length=8000)
    body_text: str = Field(default="", max_length=100000)
