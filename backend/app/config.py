# Gene - Dec 12, 2026: Portable path and environment configuration for myFLO Help Center
from functools import lru_cache
from pathlib import Path
import json
import os
import secrets
# Gene - Dec, 16, 2026: Add PrivateAttr so ephemeral JWT flag stays internal and read version.json safely
# from pydantic import model_validator
from pydantic import PrivateAttr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def resolve_base_dir() -> Path:
    """Resolve the portable application root directory without hardcoded paths."""
    env_home = os.environ.get("MYFLO_HELP_HOME")
    if env_home:
        return Path(env_home).resolve()
    return Path(__file__).resolve().parents[2]


BASE_DIR: Path = resolve_base_dir()
# Gene - Dec 18, 2026: Integration credentials stored strictly in .env (never in SQLite app_settings)
# Gene - Dec 22, 2026: Removed gemini_api_key from env-only integration credentials
ENV_ONLY_SECRET_KEYS: tuple[str, ...] = ("resend_api_key", "smtp_username", "smtp_password")


# Gene - Dec, 16, 2026: Load release version and timestamp from version.json at repo root
def load_release_info() -> dict[str, str | int]:
    """Read version metadata from version.json or return safe defaults."""
    fallback: dict[str, str | int] = {
        "version": "1.0.0",
        "build_number": 0,
        "released_at": "",
        "commit_sha": "",
    }
    version_file = BASE_DIR / "version.json"
    if not version_file.is_file():
        return fallback
    try:
        raw = json.loads(version_file.read_text(encoding="utf-8"))
        return {
            "version": str(raw.get("version") or "1.0.0"),
            "build_number": int(raw.get("build_number") or 0),
            "released_at": str(raw.get("released_at") or ""),
            "commit_sha": str(raw.get("commit_sha") or ""),
        }
    except Exception:
        return fallback


class Settings(BaseSettings):
    """Application settings loaded from .env or environment variables."""

    # Gene - Dec 12, 2026: Server & portable storage settings
    myflo_help_port: int = 8088
    myflo_help_host: str = "0.0.0.0"
    myflo_help_data_dir: str = "./data"
    myflo_jwt_secret: str = ""
    myflo_jwt_algorithm: str = "HS256"
    myflo_jwt_expire_hours: int = 24 * 7
    myflo_cookie_name: str = "myflo_help_token"
    # Gene - Dec, 25, 2026: cookie name for double-submit CSRF token
    myflo_csrf_cookie_name: str = "myflo_help_csrf"
    myflo_default_admin_email: str = ""
    myflo_default_admin_password: str = ""
    myflo_allowed_origins: str = "*"
    # Gene - Dec 14, 2026: Vercel staging and banner configuration flags
    # Gene - Dec, 22, 2026: environment and staging banner flags
    myflo_app_env: str = ""
    myflo_staging_banner: str = ""
    myflo_staging_banner_text: str = ""
    myflo_seed_demo_data: str = ""
    # Gene - Dec 15, 2026: Optional restricted folder root for production server scans
    myflo_import_scan_root: str = ""
    # Gene - Dec, 17, 2026: Optional SMTP and public base URL defaults for outgoing emails
    myflo_public_base_url: str = ""
    myflo_smtp_host: str = ""
    myflo_smtp_port: int = 587
    myflo_smtp_username: str = ""
    myflo_smtp_password: str = ""
    myflo_smtp_use_tls: bool = True
    myflo_smtp_use_ssl: bool = False
    myflo_smtp_from_email: str = ""
    myflo_smtp_from_name: str = ""
    myflo_reset_token_expire_hours: int = 24
    # Gene - Dec 17, 2026: Optional DB-backed email toggle and Mandrill provider defaults
    myflo_email_enabled: bool = True
    myflo_email_provider: str = ""
    # Gene - Dec, 17, 2026: Optional Resend REST API key fallback from environment
    resend_api_key: str = ""
    myflo_mandrill_tags: str = "myflohelp"
    myflo_mandrill_subaccount: str = ""
    myflo_mandrill_track_opens: bool = False
    myflo_mandrill_track_clicks: bool = False
    # Gene - Dec, 17, 2026: Optional Resend webhook signing secret and proxy header trust flag
    myflo_resend_webhook_secret: str = ""
    myflo_trust_proxy_headers: bool = True
    # Gene - Dec 19, 2026: Optional defaults for the uniPaaS Rust scanner and SQL Server metadata sync
    myflo_unipaas_source_dir: str = ""
    myflo_schema_scan_root: str = ""
    myflo_schema_scanner_bin: str = ""
    myflo_schema_sql_server: str = "localhost"
    myflo_schema_sql_database: str = "myFLODemo"
    # Gene - Dec, 25, 2026: configurable Rust scanner thread cap (0 = auto) and sqlcmd timeout
    myflo_schema_scanner_jobs: int = 0
    myflo_schema_sql_timeout_sec: int = 90
    # Gene - Dec 26, 2026: Upstream WebBrokerMonitorV2 proxy URL, timeout, and short snapshot cache TTL
    myflo_broker_monitor_url: str = "http://192.168.100.70:58801"
    myflo_broker_monitor_timeout_sec: int = 8
    myflo_broker_monitor_cache_ttl_sec: int = 5
    # Gene - Dec 29, 2026: Optional default C# MyfloAPI source directory for live API Reference scans
    myflo_api_source_dir: str = ""
    # Gene - Dec 30, 2026: Optional default Chips web and Offline Mobile App source directories for API Where Used scans
    myflo_chips_source_dir: str = ""
    myflo_offline_app_source_dir: str = ""
    # Gene - Dec 30, 2026: Optional origin-locked API Reference Try-It runner settings
    myflo_api_try_it_enabled: bool = False
    myflo_api_try_it_base_url: str = ""

    _jwt_secret_is_ephemeral: bool = PrivateAttr(default=False)

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def _ensure_jwt_secret(self) -> "Settings":
        """Generate an ephemeral random JWT signing key if none is configured."""
        if not self.myflo_jwt_secret.strip():
            # Gene - Dec 14, 2026: Avoid hardcoded fallback secrets in version control
            self.myflo_jwt_secret = secrets.token_hex(32)
            # Gene - Dec, 16, 2026: Track when signing falls back to an ephemeral key
            self._jwt_secret_is_ephemeral = True
        return self

    @property
    def jwt_secret_is_ephemeral(self) -> bool:
        return self._jwt_secret_is_ephemeral

    @property
    def release_info(self) -> dict[str, str | int]:
        return load_release_info()

    # @property
    # def is_vercel(self) -> bool:
    #     """Detect whether the application is running inside Vercel's serverless runtime."""
    #     return bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))

    # @property
    # def resolved_app_env(self) -> str:
    #     """Resolve effective deployment environment name (preview, staging, development, production)."""
    #     explicit = self.myflo_app_env.strip().lower()
    #     if explicit:
    #         return explicit
    #     vercel_env = (os.environ.get("VERCEL_ENV") or "").strip().lower()
    #     if vercel_env == "preview":
    #         return "preview"
    #     if self.is_vercel:
    #         return "staging"
    #     return "development"
    # Gene - Dec, 22, 2026: web20 only, no Vercel env detection
    @property
    def resolved_app_env(self) -> str:
        """Resolve effective deployment environment name (preview, staging, development, production)."""
        return self.myflo_app_env.strip().lower() or "development"

    @property
    def staging_banner_enabled(self) -> bool:
        """Determine whether the global staging banner should be shown."""
        raw = self.myflo_staging_banner.strip().lower()
        if raw in ("1", "true", "yes", "on"):
            return True
        if raw in ("0", "false", "no", "off"):
            return False
        return self.resolved_app_env != "production"

    @property
    def staging_banner_message(self) -> str:
        """Return banner notice text for staging or test environments."""
        custom = self.myflo_staging_banner_text.strip()
        if custom:
            return custom
        # if self.is_vercel:
        #     return "Vercel Testing Deployment — serverless /tmp storage is ephemeral and may reset between cold starts or redeploys."
        # Gene - Dec, 22, 2026: drop Vercel-specific banner text
        return "Staging / Testing Environment — preview build for internal testing and verification."

    @property
    def seed_demo_data_enabled(self) -> bool:
        """Determine whether extra starter sample guides should be seeded on empty databases."""
        raw = self.myflo_seed_demo_data.strip().lower()
        if raw in ("1", "true", "yes", "on"):
            return True
        if raw in ("0", "false", "no", "off"):
            return False
        # return self.is_vercel
        # Gene - Dec, 22, 2026: do not auto-seed demo data without MYFLO_SEED_DEMO_DATA=true
        return False

    @property
    def is_production(self) -> bool:
        """Return True when running in production mode."""
        return self.resolved_app_env == "production"

    @property
    def folder_scan_enabled(self) -> bool:
        """Disable arbitrary server folder scanning in unconfigured production."""
        # if self.is_vercel:
        #     return False
        if self.is_production:
            return bool(self.myflo_import_scan_root.strip())
        return True

    # Gene - Dec 19, 2026: Dedicated server scan policy for Database Map XML folders
    @property
    def schema_scan_allowed_root(self) -> str:
        return (
            self.myflo_schema_scan_root.strip()
            or self.myflo_unipaas_source_dir.strip()
            or self.myflo_import_scan_root.strip()
        )

    @property
    def schema_scan_enabled(self) -> bool:
        # if self.is_vercel:
        #     return False
        if self.is_production:
            return bool(self.schema_scan_allowed_root)
        return True

    # @property
    # def git_branch(self) -> str:
    #     """Return Vercel Git branch name when available."""
    #     return (os.environ.get("VERCEL_GIT_COMMIT_REF") or "").strip()
    #
    # @property
    # def git_sha(self) -> str:
    #     """Return short Vercel Git commit SHA when available."""
    #     return (os.environ.get("VERCEL_GIT_COMMIT_SHA") or "").strip()[:7]

    @property
    def data_dir(self) -> Path:
        """Resolve data directory relative to BASE_DIR."""
        # if self.is_vercel and (self.myflo_help_data_dir or "").strip() in ("", "./data", "data"):
        #     # Gene - Dec 14, 2026: Vercel function root is read-only; persist ephemeral SQLite + media in /tmp
        #     return Path("/tmp/myflo-help-data")
        p = Path(self.myflo_help_data_dir)
        if not p.is_absolute():
            p = (BASE_DIR / p).resolve()
        return p

    @property
    def db_path(self) -> Path:
        return self.data_dir / "myflo_help.db"

    @property
    def media_dir(self) -> Path:
        return self.data_dir / "media"

    @property
    def originals_dir(self) -> Path:
        return self.data_dir / "originals"

    @property
    def backups_dir(self) -> Path:
        # if self.is_vercel:
        #     return Path("/tmp/myflo-help-backups")
        return BASE_DIR / "backups"

    @property
    def assets_dir(self) -> Path:
        return BASE_DIR / "backend" / "assets"

    @property
    def frontend_dist_dir(self) -> Path:
        return BASE_DIR / "frontend" / "dist"

    # Gene - Dec 19, 2026: Resolve path to the compiled native Rust uniPaaS XML scanner binary
    @property
    def schema_scanner_path(self) -> Path:
        explicit = self.myflo_schema_scanner_bin.strip()
        if explicit:
            p = Path(explicit)
            return p if p.is_absolute() else (BASE_DIR / p).resolve()
        exe_name = "unipaas-scanner.exe" if os.name == "nt" else "unipaas-scanner"
        return BASE_DIR / "tools" / "unipaas-scanner" / "target" / "release" / exe_name

    @property
    def allowed_origins_list(self) -> list[str]:
        raw = self.myflo_allowed_origins.strip()
        if not raw or raw == "*":
            return ["*"]
        return [o.strip() for o in raw.split(",") if o.strip()]

    def ensure_directories(self) -> None:
        """Ensure runtime storage directories exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.media_dir.mkdir(parents=True, exist_ok=True)
        self.originals_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance and ensure data folders exist."""
    settings = Settings()
    settings.ensure_directories()
    return settings
