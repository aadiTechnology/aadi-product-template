"""Settings from environment variables (see .env.example). A production start refuses weak or missing values."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    product_key: str  # the key registered in Identity (kind=product); the access token's audience
    issuer: str  # https://id.<your domain>
    client_id: str  # the OAuth client registered in Identity for this product
    client_secret: str  # confidential client secret, or empty for a public (PKCE only) client
    base_url: str  # this product's public address, no trailing slash
    session_secret: str  # signs the session and the sign-in transaction; 32+ random characters
    webhook_secret: str = ""  # the product's secret in Identity: verifies change events
    product_secret: str = ""  # the older shared secret for calling Identity (fallback while moving to a service client)
    service_client_id: str = ""  # an Identity service client for audience identity (enrol, remove, seats, snapshot, entitlements)
    service_client_secret: str = ""
    allowed_emails: tuple[str, ...] = ()  # DEMO ONLY: who this template knows. Replace the store with your database.
    admin_emails: tuple[str, ...] = ()  # DEMO ONLY: who may change the company look (role "admin"). A real product uses roles from the org kit.
    database_url: str = "sqlite://"  # postgresql+psycopg://<product login>:<password>@<host>:5432/<database>; sqlite only for tests
    session_minutes: int = 60  # shorter than a local session so removals bite sooner

    @classmethod
    def from_env(cls, env=None) -> "Settings":
        e = os.environ if env is None else env
        s = cls(product_key=e.get("PRODUCT_KEY", "template-demo"), issuer=e.get("IDENTITY_ISSUER", "").rstrip("/"), client_id=e.get("IDENTITY_CLIENT_ID", ""),
                client_secret=e.get("IDENTITY_CLIENT_SECRET", ""), base_url=e.get("APP_BASE_URL", "").rstrip("/"), session_secret=e.get("SESSION_SECRET", ""),
                webhook_secret=e.get("IDENTITY_WEBHOOK_SECRET", ""), product_secret=e.get("IDENTITY_PRODUCT_SECRET", ""),
                service_client_id=e.get("IDENTITY_SERVICE_CLIENT_ID", ""), service_client_secret=e.get("IDENTITY_SERVICE_CLIENT_SECRET", ""),
                allowed_emails=tuple(x.strip().lower() for x in e.get("ALLOWED_EMAILS", "").split(",") if x.strip()),
                admin_emails=tuple(x.strip().lower() for x in e.get("ADMIN_EMAILS", "").split(",") if x.strip()),
                database_url=e.get("DATABASE_URL", "sqlite://"),
                session_minutes=int(e.get("SESSION_MINUTES", "60")))
        problems = []
        if not (s.issuer and s.client_id and s.base_url):
            problems.append("IDENTITY_ISSUER, IDENTITY_CLIENT_ID and APP_BASE_URL are required")
        if len(s.session_secret) < 32:
            problems.append("SESSION_SECRET must be at least 32 characters")
        if e.get("APP_ENV", "production") == "production" and not s.issuer.startswith("https://"):
            problems.append("IDENTITY_ISSUER must be https in production")
        if e.get("APP_ENV", "production") == "production" and not s.database_url.startswith("postgresql"):
            problems.append("DATABASE_URL must be a PostgreSQL address in production")
        if problems:
            raise RuntimeError("Unsafe or incomplete configuration: " + "; ".join(problems))
        return s
