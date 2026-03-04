from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "fin-api"
    app_env: str = "development"
    api_port: int = 8000
    database_url: str = "postgresql+psycopg://fin:fin@localhost:5432/fin"
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_exp_minutes: int = 30
    admin_bootstrap_email: str = "admin@finapp.com"
    admin_bootstrap_password: str = "Admin123456"
    admin_bootstrap_name: str = "Fin Admin"
    admin_bootstrap_tenant: str = "Fin Ops"
    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_session_token: str = ""
    aws_endpoint_url: str = ""
    s3_bucket: str = ""
    sqs_queue_url: str = ""
    s3_presign_expiration_seconds: int = 900
    mercado_pago_access_token: str = ""
    mercado_pago_webhook_secret: str = ""
    mercado_pago_base_url: str = "https://api.mercadopago.com"
    mercado_pago_checkout_back_url: str = "http://localhost:3000/billing"
    billing_grace_days: int = 30

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
